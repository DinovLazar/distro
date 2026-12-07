//! Settings > Updates (D-1.02-4; GAP1-05, GAP1-12): which Wisp build this
//! is, and "Go back to the previous Wisp".
//!
//! The build comes from `/usr/lib/wisp/image-info.json`, written when the
//! image is built; a development build has none. Going back is
//! `/usr/libexec/wisp/wisp-go-back`: `info` (no password) says what the
//! previous Wisp is and what going back forgets, `apply` runs
//! `bootc rollback` through pkexec, so an administrator's password is asked
//! every time (polkit action `io.github.dinovlazar.wisp.go-back`). Going
//! back starts at the next restart; nothing goes back or restarts by itself.
//! After going back, `~/.local/state/wisp/went-back.json` tells
//! `wisp-update-check` the user chose it, so it doesn't warn about the older
//! engine that comes with it.

use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use tokio::process::Command;

use crate::engine::EngineError;

const IMAGE_INFO: &str = "/usr/lib/wisp/image-info.json";
const GO_BACK: &str = "/usr/libexec/wisp/wisp-go-back";
const PKEXEC: &str = "/usr/bin/pkexec";

/// The Wisp build that is running.
#[derive(Serialize, Default, Debug, PartialEq)]
pub struct WispBuild {
    build_date: Option<String>,
    /// The first 12 characters of the repo commit it was built from.
    commit: Option<String>,
    /// Hermes's version, shown as "Will's engine <version>".
    engine_version: Option<String>,
}

/// One Wisp build on this PC, as `wisp-go-back info` describes it.
#[derive(Serialize, Deserialize, Default, Debug, Clone, PartialEq)]
#[serde(default)]
pub struct BuildInfo {
    build_date: Option<String>,
    commit: Option<String>,
    version: Option<String>,
    /// Seconds since 1970, from rpm-ostree: older builds have no build date.
    timestamp: Option<i64>,
}

/// What "Go back to the previous Wisp" would do.
#[derive(Serialize, Deserialize, Default, Debug)]
#[serde(default)]
pub struct GoBackPreview {
    version: u64,
    can_go_back: bool,
    /// Going back is already set for the next restart.
    going_back: bool,
    current: Option<BuildInfo>,
    previous: Option<BuildInfo>,
    /// The previous one is newer: the user went back before.
    previous_is_newer: bool,
    /// An update waiting for a restart, which going back drops.
    staged_update: bool,
    /// Changes to system settings since this Wisp was made, which going
    /// back leaves behind (GAP1-12).
    forgets: Vec<String>,
    /// Apps the previous Wisp doesn't list, which it may remove (GAP1-07).
    apps_removed: Vec<String>,
    /// The same apps by name, in the same order (the id when the list
    /// gives no name), for the page.
    apps_removed_names: Vec<String>,
}

/// A value image-info.json actually knows: `just build` writes "unknown"
/// for what it wasn't given.
fn known(value: Option<&Value>) -> Option<String> {
    value
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|s| !s.is_empty() && !s.eq_ignore_ascii_case("unknown"))
        .map(str::to_string)
}

fn short_commit(commit: Option<String>) -> Option<String> {
    commit.map(|c| c.chars().take(12).collect())
}

fn build_in(path: &Path) -> WispBuild {
    let doc = std::fs::read_to_string(path)
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .unwrap_or(Value::Null);
    WispBuild {
        build_date: known(doc.get("build_date")),
        commit: short_commit(known(doc.get("commit"))),
        engine_version: known(doc.get("hermes_version")),
    }
}

/// The running build. No image-info.json (a development build) is all
/// nulls, not an error.
#[tauri::command]
pub async fn wisp_build() -> WispBuild {
    build_in(Path::new(IMAGE_INFO))
}

/// The last non-empty line a program printed, for an error message.
fn last_line(text: &str) -> String {
    text.lines().map(str::trim).rfind(|l| !l.is_empty()).unwrap_or_default().to_string()
}

fn parse_preview(ok: bool, stdout: &str, stderr: &str) -> Result<GoBackPreview, EngineError> {
    let value = serde_json::from_str::<Value>(stdout.trim()).ok();
    if let Some(e) = value.as_ref().and_then(|v| v.get("error")).and_then(Value::as_str) {
        return Err(EngineError::Failed(e.to_string()));
    }
    let Some(value) = value.filter(|v| ok && v.is_object()) else {
        let why = last_line(stderr);
        return Err(EngineError::Failed(
            format!("Wisp couldn’t look for the previous Wisp. {why}").trim().to_string(),
        ));
    };
    // A newer helper than this app knows how to show.
    if value.get("version").and_then(Value::as_u64).unwrap_or(1) > 1 {
        return Err(EngineError::Failed("Update Wisp to see this.".into()));
    }
    let mut preview: GoBackPreview = serde_json::from_value(value)
        .map_err(|_| EngineError::Failed("Wisp couldn’t read what going back would do.".into()))?;
    for build in [preview.current.as_mut(), preview.previous.as_mut()].into_iter().flatten() {
        build.commit = short_commit(build.commit.take());
    }
    Ok(preview)
}

/// What going back to the previous Wisp would do. Asks for no password.
#[tauri::command]
pub async fn go_back_preview() -> Result<GoBackPreview, EngineError> {
    let mut cmd = Command::new(GO_BACK);
    cmd.arg("info")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true);
    let out = tokio::time::timeout(Duration::from_secs(30), cmd.output())
        .await
        .map_err(|_| EngineError::Failed("Looking for the previous Wisp took too long.".into()))?
        .map_err(|e| EngineError::Failed(format!("Couldn’t look for the previous Wisp ({e}).")))?;
    parse_preview(
        out.status.success(),
        &String::from_utf8_lossy(&out.stdout),
        &String::from_utf8_lossy(&out.stderr),
    )
}

/// What `pkexec wisp-go-back apply` said: Ok(None) when the password
/// dialog was closed or the password refused (pkexec's 126 and 127, nothing
/// changed), Ok(Some(build gone back to)) when it worked.
fn applied(code: Option<i32>, stdout: &str, stderr: &str) -> Result<Option<Value>, EngineError> {
    if matches!(code, Some(126 | 127)) {
        return Ok(None);
    }
    let Some(mut value) = serde_json::from_str::<Value>(stdout.trim()).ok().filter(Value::is_object) else {
        return Err(EngineError::Failed(
            format!("Wisp couldn’t go back. {}", last_line(stderr)).trim().to_string(),
        ));
    };
    if code == Some(0) && value.get("ok").and_then(Value::as_bool) == Some(true) {
        return Ok(Some(value.get_mut("to").map(Value::take).unwrap_or(Value::Null)));
    }
    let message = value.get("message").and_then(Value::as_str).unwrap_or("Wisp couldn’t go back.");
    Err(EngineError::Failed(message.to_string()))
}

fn state_dir() -> PathBuf {
    std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default().join(".local/state/wisp")
}

/// `went-back.json`, written whole (a temp file, then a rename).
fn write_went_back(dir: &Path, to: Value, at: u64) -> std::io::Result<()> {
    std::fs::create_dir_all(dir)?;
    let doc = json!({"version": 1, "at": at, "to_build": to});
    let tmp = dir.join("went-back.json.tmp");
    std::fs::write(&tmp, serde_json::to_string_pretty(&doc).unwrap_or_default() + "\n")?;
    std::fs::rename(&tmp, dir.join("went-back.json"))
}

/// Go back to the previous Wisp at the next restart: `bootc rollback`
/// through pkexec, which shows the system's password dialog. Ok(true) when
/// it is set, Ok(false) when the dialog was closed (nothing changed).
#[tauri::command]
pub async fn go_back() -> Result<bool, EngineError> {
    // No kill_on_drop: once the password is given it runs as root, and
    // this app may not stop it halfway.
    let mut cmd = Command::new(PKEXEC);
    cmd.args([GO_BACK, "apply"]).stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped());
    // Long enough for the password dialog to wait for the user.
    let out = tokio::time::timeout(Duration::from_secs(600), cmd.output())
        .await
        .map_err(|_| EngineError::Failed("Going back took too long. Open this page again to see where it stands.".into()))?
        .map_err(|e| EngineError::Failed(format!("Couldn’t ask for the administrator password ({e}).")))?;
    let Some(to) = applied(
        out.status.code(),
        &String::from_utf8_lossy(&out.stdout),
        &String::from_utf8_lossy(&out.stderr),
    )?
    else {
        return Ok(false);
    };
    let at = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs();
    if let Err(e) = write_went_back(&state_dir(), to, at) {
        // Going back is set either way; only the after-update notice misses it.
        eprintln!("wisp: couldn't write went-back.json ({e})");
    }
    Ok(true)
}

/// Restart now, through GNOME's own dialog, which handles unsaved work.
/// Only without GNOME's session tool does it ask systemd directly.
#[tauri::command]
pub async fn restart_now() -> Result<(), EngineError> {
    let quit = Command::new("gnome-session-quit")
        .arg("--reboot")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn();
    match quit {
        // GNOME's dialog stays up while the user decides: don't wait for it.
        Ok(_) => Ok(()),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
            let out = Command::new("systemctl")
                .arg("reboot")
                .stdin(Stdio::null())
                .output()
                .await
                .map_err(|e| EngineError::Failed(format!("Couldn’t restart ({e}).")))?;
            if out.status.success() {
                Ok(())
            } else {
                Err(EngineError::Failed(
                    format!("Couldn’t restart. {}", last_line(&String::from_utf8_lossy(&out.stderr))).trim().to_string(),
                ))
            }
        }
        Err(e) => Err(EngineError::Failed(format!("Couldn’t restart ({e})."))),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_dir(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("wisp-updates-test-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        dir
    }

    fn failed(r: Result<impl std::fmt::Debug, EngineError>) -> String {
        match r {
            Err(EngineError::Failed(m)) => m,
            other => panic!("expected Failed, got {other:?}"),
        }
    }

    #[test]
    fn reads_the_build() {
        let dir = temp_dir("build");
        let file = dir.join("image-info.json");
        assert_eq!(build_in(&file), WispBuild::default(), "a development build");
        std::fs::write(
            &file,
            r#"{"version": "45.20261206", "build_date": "2026-12-06T04:10:00Z",
                "commit": "0123456789abcdef0123", "hermes_version": "0.23.6"}"#,
        )
        .unwrap();
        let b = build_in(&file);
        assert_eq!(b.build_date.as_deref(), Some("2026-12-06T04:10:00Z"));
        assert_eq!(b.commit.as_deref(), Some("0123456789ab"));
        assert_eq!(b.engine_version.as_deref(), Some("0.23.6"));
        std::fs::write(&file, r#"{"build_date": "unknown", "commit": "", "hermes_version": 3}"#).unwrap();
        assert_eq!(build_in(&file), WispBuild::default());
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn reads_the_preview() {
        let p = parse_preview(
            true,
            r#"{"version": 1, "can_go_back": true, "current": {"build_date": "2026-12-06",
                "commit": "0123456789abcdef", "timestamp": 200}, "previous": {"version": "45.1",
                "timestamp": 100}, "staged_update": true, "forgets": ["The computer’s name"],
                "apps_removed": ["org.gnome.Maps"], "apps_removed_names": ["Maps"], "later": "ignored"}"#,
            "",
        )
        .unwrap();
        assert!(p.can_go_back && p.staged_update && !p.going_back && !p.previous_is_newer);
        assert_eq!(p.current.as_ref().unwrap().commit.as_deref(), Some("0123456789ab"));
        assert_eq!(p.previous.as_ref().unwrap().build_date, None);
        assert_eq!(p.previous.as_ref().unwrap().timestamp, Some(100));
        assert_eq!(p.forgets, vec!["The computer’s name".to_string()]);
        assert_eq!(p.apps_removed, vec!["org.gnome.Maps".to_string()]);
        assert_eq!(p.apps_removed_names, vec!["Maps".to_string()]);

        let p = parse_preview(true, r#"{"version": 1}"#, "").unwrap();
        assert!(!p.can_go_back && p.previous.is_none() && p.forgets.is_empty());
        assert!(p.apps_removed_names.is_empty());

        assert_eq!(failed(parse_preview(true, r#"{"version": 2, "can_go_back": true}"#, "")), "Update Wisp to see this.");
        assert_eq!(
            failed(parse_preview(false, r#"{"version": 1, "error": "Wisp couldn’t read which versions are on this PC."}"#, "")),
            "Wisp couldn’t read which versions are on this PC."
        );
        assert_eq!(
            failed(parse_preview(false, "", "Traceback\nOSError: boom\n")),
            "Wisp couldn’t look for the previous Wisp. OSError: boom"
        );
        assert!(parse_preview(true, r#"{"version": 1, "forgets": "not a list"}"#, "").is_err());
    }

    #[test]
    fn reads_what_going_back_said() {
        assert!(applied(Some(126), "", "").unwrap().is_none(), "dialog closed");
        assert!(applied(Some(127), "", "Not authorized").unwrap().is_none(), "password refused");
        let to = applied(Some(0), r#"{"ok": true, "to": {"version": "45.1"}}"#, "").unwrap().unwrap();
        assert_eq!(to["version"], "45.1");
        assert_eq!(applied(Some(0), r#"{"ok": true}"#, "").unwrap(), Some(Value::Null));
        assert_eq!(
            failed(applied(Some(1), r#"{"ok": false, "message": "There is no previous Wisp on this PC."}"#, "")),
            "There is no previous Wisp on this PC."
        );
        assert_eq!(failed(applied(Some(1), "", "boom\n")), "Wisp couldn’t go back. boom");
        assert_eq!(failed(applied(None, "", "")), "Wisp couldn’t go back.");
    }

    #[test]
    fn remembers_going_back() {
        let dir = temp_dir("went-back").join("state/wisp");
        write_went_back(&dir, json!({"version": "45.1"}), 1_800_000_000).unwrap();
        let doc: Value = serde_json::from_str(&std::fs::read_to_string(dir.join("went-back.json")).unwrap()).unwrap();
        assert_eq!(doc["version"], 1);
        assert_eq!(doc["at"], 1_800_000_000u64);
        assert_eq!(doc["to_build"]["version"], "45.1");
        assert!(!dir.join("went-back.json.tmp").exists());
        let _ = std::fs::remove_dir_all(dir.parent().unwrap().parent().unwrap());
    }
}
