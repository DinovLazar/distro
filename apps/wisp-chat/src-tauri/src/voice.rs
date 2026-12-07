//! Voice messages (D-3.01-2): record from the microphone, then turn the
//! recording into text ON THIS PC with Will's own local speech-to-text
//! (Hermes's faster-whisper backend). Nothing is sent to an online service.
//!
//! Recording uses PipeWire's `pw-record` (Fedora's sound system), falling
//! back to ALSA's `arecord`. The text goes into the composer, where the user
//! can read and fix it before sending.
//!
//! The microphone is on only while the composer shows "Listening…": the
//! recorder stops when the app closes or crashes (CHB-02), and a
//! transcription can be cancelled and gives up after ten minutes (CHB-19).

use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::{Mutex, OnceLock};
use std::time::Duration;

use serde_json::Value;
use tokio::process::{Child, Command};
use tokio::sync::Notify;

/// Asks Hermes to transcribe one file with its local engine only.
/// Prints one JSON line: {"success": bool, "transcript": str, "error": str}.
const TRANSCRIBE_PY: &str = r#"
import json, sys
try:
    from speech.transcription import transcriber as t
    cfg = t._load_stt_config()
    provider = t._get_provider(cfg)
    if provider not in ("local", "local_command"):
        print(json.dumps({"success": False, "error": "local-missing"}))
        sys.exit(0)
    r = t.transcribe_audio(sys.argv[1], source="wisp-chat")
    print(json.dumps({"success": bool(r.get("success")), "transcript": r.get("transcript", ""), "error": r.get("error", "")}))
except Exception as e:
    print(json.dumps({"success": False, "error": str(e)}))
"#;

struct Recording {
    child: Child,
    path: PathBuf,
}

static RECORDING: Mutex<Option<Recording>> = Mutex::new(None);

/// Wakes a transcription that is running, to throw it away (CHB-19).
static CANCEL: OnceLock<Notify> = OnceLock::new();

/// What `voice_stop` answers when the transcription was cancelled. The
/// composer knows it and says nothing.
const CANCELLED: &str = "cancelled";

/// The first transcription downloads the speech model, so allow plenty.
const TRANSCRIBE_LIMIT: Duration = Duration::from_secs(600);

fn cancel() -> &'static Notify {
    CANCEL.get_or_init(Notify::new)
}

fn take_recording() -> Option<Recording> {
    RECORDING.lock().ok().and_then(|mut r| r.take())
}

/// A folder only this user can open (CHB-19): made 0700 if new; a link, or
/// a folder someone else owns, is refused, so no other user can read a
/// voice message or swap the folder under it.
fn private_dir(dir: &Path, uid: u32) -> Result<(), String> {
    use std::os::unix::fs::{DirBuilderExt, MetadataExt, PermissionsExt};
    let refused = || "Couldn’t make a private folder for the recording.".to_string();
    match std::fs::DirBuilder::new().mode(0o700).create(dir) {
        Ok(()) => {}
        Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {}
        Err(_) => return Err(refused()),
    }
    let meta = std::fs::symlink_metadata(dir).map_err(|_| refused())?;
    if meta.file_type().is_symlink() || !meta.is_dir() || meta.uid() != uid {
        return Err(refused());
    }
    if meta.mode() & 0o777 != 0o700 {
        std::fs::set_permissions(dir, std::fs::Permissions::from_mode(0o700)).map_err(|_| refused())?;
    }
    Ok(())
}

/// The session's runtime folder, else the temp folder with the user's id
/// in the name (the temp folder is shared by every user).
fn recording_path() -> Result<PathBuf, String> {
    let uid = unsafe { libc::getuid() };
    let dir = match std::env::var_os("XDG_RUNTIME_DIR").map(PathBuf::from).filter(|p| p.is_absolute() && p.is_dir()) {
        Some(run) => run.join("wisp-chat"),
        None => std::env::temp_dir().join(format!("wisp-chat-{uid}")),
    };
    private_dir(&dir, uid)?;
    let stamp = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_millis())
        .unwrap_or(0);
    Ok(dir.join(format!("voice-{stamp}.wav")))
}

/// Start recording. Fails if no recorder is installed.
#[tauri::command]
pub async fn voice_start() -> Result<(), String> {
    if let Some(mut old) = take_recording() {
        let _ = old.child.start_kill();
        let _ = std::fs::remove_file(&old.path);
    }
    let path = recording_path()?;
    let attempts: [(&str, Vec<String>); 2] = [
        (
            "pw-record",
            vec!["--rate".into(), "16000".into(), "--channels".into(), "1".into(), path.display().to_string()],
        ),
        (
            "arecord",
            vec!["-q".into(), "-f".into(), "S16_LE".into(), "-r".into(), "16000".into(), "-c".into(), "1".into(), path.display().to_string()],
        ),
    ];
    // The child lives in a static, which Rust never drops, and the app ends
    // without unwinding, so kill_on_drop alone can't stop it (CHB-02). The
    // kernel stops it when the app goes, even if the app is killed;
    // SIGINT lets it finish the file.
    let parent = unsafe { libc::getpid() };
    for (program, args) in attempts {
        let mut cmd = Command::new(program);
        cmd.args(&args)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .kill_on_drop(true);
        unsafe {
            cmd.pre_exec(move || {
                libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGINT);
                // The app may have gone before the line above took hold.
                if libc::getppid() != parent {
                    libc::raise(libc::SIGINT);
                }
                Ok(())
            });
        }
        if let Ok(child) = cmd.spawn() {
            *RECORDING.lock().map_err(|e| e.to_string())? = Some(Recording { child, path });
            return Ok(());
        }
    }
    Err("No microphone recorder found (pw-record or arecord).".into())
}

/// Stop a recording at once and throw it away, as the app quits (CHB-02).
/// Synchronous: the process ends right after this.
pub fn stop_now() {
    if let Some(rec) = take_recording() {
        if let Some(pid) = rec.child.id() {
            unsafe {
                libc::kill(pid as i32, libc::SIGINT);
            }
        }
        let _ = std::fs::remove_file(&rec.path);
        // Dropping the child (kill_on_drop) makes sure it is gone.
    }
}

async fn stop_child(rec: &mut Recording) {
    if let Some(pid) = rec.child.id() {
        // SIGINT lets the recorder finish the WAV header properly.
        unsafe {
            libc::kill(pid as i32, libc::SIGINT);
        }
    }
    if tokio::time::timeout(Duration::from_secs(3), rec.child.wait()).await.is_err() {
        let _ = rec.child.kill().await;
    }
}

/// Throw the recording away. With nothing recording, throw away the
/// transcription that is running instead, if any (CHB-19).
#[tauri::command]
pub async fn voice_cancel() -> Result<(), String> {
    match take_recording() {
        Some(mut rec) => {
            stop_child(&mut rec).await;
            let _ = std::fs::remove_file(&rec.path);
        }
        None => cancel().notify_waiters(),
    }
    Ok(())
}

/// Where the image installs Hermes (D-7.01-13). Its `hermes` command is a shell
/// launcher, so the Python is found here instead of in its first line.
pub(crate) const IMAGE_HERMES: &str = "/usr/lib/wisp/hermes";

/// Which Python runs Hermes: $WISP_HERMES_PYTHON (development builds only,
/// SEC-06), else the image's Hermes, else the interpreter named in the
/// `hermes` command's first line, else python3.
pub(crate) fn hermes_python() -> PathBuf {
    if let Some(p) = std::env::var_os("WISP_HERMES_PYTHON").filter(|_| cfg!(debug_assertions)) {
        return PathBuf::from(p);
    }
    let image_python = PathBuf::from(IMAGE_HERMES).join(".venv/bin/python");
    if image_python.exists() {
        return image_python;
    }
    let path = std::env::var_os("PATH").unwrap_or_default();
    for dir in std::env::split_paths(&path) {
        let candidate = dir.join("hermes");
        if let Ok(text) = std::fs::read(&candidate) {
            let first = text.split(|b| *b == b'\n').next().unwrap_or_default();
            let first = String::from_utf8_lossy(first);
            if let Some(interp) = first.strip_prefix("#!") {
                let interp = interp.trim();
                // "#!/usr/bin/env python3" style lines name no venv
                if !interp.contains(' ') && interp.contains("python") {
                    return PathBuf::from(interp);
                }
            }
        }
    }
    PathBuf::from("python3")
}

/// Stop recording and return what was said, as text.
#[tauri::command]
pub async fn voice_stop() -> Result<String, String> {
    let mut rec = take_recording().ok_or("Nothing is being recorded.")?;
    // The recording has left its slot, so from here on Cancel means "throw
    // the transcription away". Listening starts now, so a Cancel pressed
    // while the recorder finishes still counts.
    let cancelled = cancel().notified();
    tokio::pin!(cancelled);
    stop_child(&mut rec).await;
    let size = std::fs::metadata(&rec.path).map(|m| m.len()).unwrap_or(0);
    if size <= 44 {
        let _ = std::fs::remove_file(&rec.path);
        return Err("The recording was empty. Check that a microphone is connected.".into());
    }
    let python = hermes_python();
    let mut command = Command::new(&python);
    // The image's Hermes keeps its own code beside its Python environment,
    // not inside it, so point Python at it.
    if python.starts_with(IMAGE_HERMES) {
        command.env("PYTHONPATH", IMAGE_HERMES);
    }
    command
        .arg("-c")
        .arg(TRANSCRIBE_PY)
        .arg(&rec.path)
        .env("HERMES_HOME", crate::engine::hermes_home())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        // A timeout or Cancel drops the wait, and with it the transcriber.
        .kill_on_drop(true);
    let output = match command.spawn() {
        Err(e) => Err(format!("Couldn’t start Will’s speech-to-text ({e}).")),
        Ok(child) => tokio::select! {
            done = tokio::time::timeout(TRANSCRIBE_LIMIT, child.wait_with_output()) => match done {
                Ok(Ok(output)) => Ok(output),
                Ok(Err(e)) => Err(format!("Couldn’t turn the recording into text ({e}).")),
                Err(_) => Err("Writing down your voice took too long. The first time, the speech model downloads; try again in a minute.".to_string()),
            },
            _ = &mut cancelled => Err(CANCELLED.to_string()),
        },
    };
    let _ = std::fs::remove_file(&rec.path);
    let output = output?;
    let stdout = String::from_utf8_lossy(&output.stdout);
    let result: Value = stdout
        .lines()
        .rev()
        .find_map(|l| serde_json::from_str(l).ok())
        .ok_or("Will’s speech-to-text gave no answer.")?;
    if result.get("success").and_then(Value::as_bool) == Some(true) {
        return Ok(result.get("transcript").and_then(Value::as_str).unwrap_or("").trim().to_string());
    }
    let error = result.get("error").and_then(Value::as_str).unwrap_or("");
    if error == "local-missing" {
        return Err("Speech-to-text on this PC isn’t installed yet.".into());
    }
    Err(format!("Couldn’t turn the recording into text. {error}"))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::PermissionsExt;

    fn scratch(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("wisp-voice-test-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn the_recording_folder_is_private() {
        let base = scratch("private");
        let uid = unsafe { libc::getuid() };
        let dir = base.join("wisp-chat");
        private_dir(&dir, uid).unwrap();
        let mode = std::fs::metadata(&dir).unwrap().permissions().mode();
        assert_eq!(mode & 0o777, 0o700);
        // An old folder open to others is closed again.
        std::fs::set_permissions(&dir, std::fs::Permissions::from_mode(0o755)).unwrap();
        private_dir(&dir, uid).unwrap();
        assert_eq!(std::fs::metadata(&dir).unwrap().permissions().mode() & 0o777, 0o700);
        // A link, or a folder someone else owns, is refused.
        let link = base.join("link");
        std::os::unix::fs::symlink(&dir, &link).unwrap();
        assert!(private_dir(&link, uid).is_err());
        assert!(private_dir(&dir, uid.wrapping_add(1)).is_err());
        let _ = std::fs::remove_dir_all(&base);
    }
}
