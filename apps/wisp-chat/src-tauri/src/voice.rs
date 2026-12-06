//! Voice messages (D-3.01-2): record from the microphone, then turn the
//! recording into text ON THIS PC with Will's own local speech-to-text
//! (Hermes's faster-whisper backend). Nothing is sent to an online service.
//!
//! Recording uses PipeWire's `pw-record` (Fedora's sound system), falling
//! back to ALSA's `arecord`. The text goes into the composer, where the user
//! can read and fix it before sending.

use std::path::PathBuf;
use std::process::Stdio;
use std::sync::Mutex;
use std::time::Duration;

use serde_json::Value;
use tokio::process::{Child, Command};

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

fn take_recording() -> Option<Recording> {
    RECORDING.lock().ok().and_then(|mut r| r.take())
}

fn recording_path() -> PathBuf {
    let dir = std::env::var_os("XDG_RUNTIME_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(std::env::temp_dir)
        .join("wisp-chat");
    let _ = std::fs::create_dir_all(&dir);
    let stamp = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_millis())
        .unwrap_or(0);
    dir.join(format!("voice-{stamp}.wav"))
}

/// Start recording. Fails if no recorder is installed.
#[tauri::command]
pub async fn voice_start() -> Result<(), String> {
    if let Some(mut old) = take_recording() {
        let _ = old.child.start_kill();
        let _ = std::fs::remove_file(&old.path);
    }
    let path = recording_path();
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
    for (program, args) in attempts {
        let spawned = Command::new(program)
            .args(&args)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .kill_on_drop(true)
            .spawn();
        if let Ok(child) = spawned {
            *RECORDING.lock().map_err(|e| e.to_string())? = Some(Recording { child, path });
            return Ok(());
        }
    }
    Err("No microphone recorder found (pw-record or arecord).".into())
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

/// Throw the recording away.
#[tauri::command]
pub async fn voice_cancel() -> Result<(), String> {
    if let Some(mut rec) = take_recording() {
        stop_child(&mut rec).await;
        let _ = std::fs::remove_file(&rec.path);
    }
    Ok(())
}

/// Where the image installs Hermes (D-7.01-13). Its `hermes` command is a shell
/// launcher, so the Python is found here instead of in its first line.
pub(crate) const IMAGE_HERMES: &str = "/usr/lib/wisp/hermes";

/// Which Python runs Hermes: $WISP_HERMES_PYTHON, else the image's Hermes,
/// else the interpreter named in the `hermes` command's first line, else python3.
pub(crate) fn hermes_python() -> PathBuf {
    if let Some(p) = std::env::var_os("WISP_HERMES_PYTHON") {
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
    let output = command
        .arg("-c")
        .arg(TRANSCRIBE_PY)
        .arg(&rec.path)
        .env("HERMES_HOME", crate::engine::hermes_home())
        .stdin(Stdio::null())
        .output()
        .await;
    let _ = std::fs::remove_file(&rec.path);
    let output = output.map_err(|e| format!("Couldn't start Will's speech-to-text ({e})."))?;
    let stdout = String::from_utf8_lossy(&output.stdout);
    let result: Value = stdout
        .lines()
        .rev()
        .find_map(|l| serde_json::from_str(l).ok())
        .ok_or("Will's speech-to-text gave no answer.")?;
    if result.get("success").and_then(Value::as_bool) == Some(true) {
        return Ok(result.get("transcript").and_then(Value::as_str).unwrap_or("").trim().to_string());
    }
    let error = result.get("error").and_then(Value::as_str).unwrap_or("");
    if error == "local-missing" {
        return Err("Speech-to-text on this PC is not installed yet (Hermes's voice extra).".into());
    }
    Err(format!("Couldn't turn the recording into text. {error}"))
}
