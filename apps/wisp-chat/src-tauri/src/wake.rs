//! "Hey Will" (D-2.02-4): start a chat with Will by voice.
//!
//! Off by default. The switch on the Settings page writes
//! `~/.config/wisp/wake.json` (`{"on": true, "phrase": "hey will"}`) and
//! turns the `wisp-wake.service` user unit on or off; the unit runs
//! `/usr/libexec/wisp/wisp-wake`, which listens with Hermes's own keyword
//! spotter on this PC, records what you say after the phrase, turns it into
//! words locally and starts a chat. Before turning it on the app asks
//! `wisp-wake check PHRASE` whether it can run here.

use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::Duration;

use serde::Serialize;
use serde_json::{json, Value};
use tokio::process::Command;

use crate::engine::EngineError;

const UNIT: &str = "wisp-wake.service";
const DEFAULT_PHRASE: &str = "hey will";

#[derive(Debug, Clone, Serialize, PartialEq)]
pub struct Wake {
    pub on: bool,
    pub phrase: String,
    /// The listener is running now.
    pub running: bool,
    /// Something the page should say, like "No microphone found.".
    pub note: String,
}

fn config_path() -> PathBuf {
    let home = std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default();
    std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| home.join(".config"))
        .join("wisp")
        .join("wake.json")
}

fn wake_bin() -> PathBuf {
    // Development builds only, as the other helpers (SEC-06).
    std::env::var_os("WISP_WAKE_BIN")
        .filter(|_| cfg!(debug_assertions))
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/usr/libexec/wisp/wisp-wake"))
}

/// Two to four plain English words, lower case; the same rule as wisp-wake.
pub(crate) fn clean_phrase(text: &str) -> Option<String> {
    let plain: String = text.chars().map(|c| if c.is_ascii_alphabetic() { c.to_ascii_lowercase() } else { ' ' }).collect();
    let words: Vec<&str> = plain.split_whitespace().collect();
    let phrase = words.join(" ");
    ((2..=4).contains(&words.len()) && phrase.len() <= 40).then_some(phrase)
}

/// What wake.json says, with the defaults for anything missing.
pub(crate) fn read_config(text: Option<&str>) -> (bool, String, Value) {
    let value: Value = text.and_then(|t| serde_json::from_str(t).ok()).filter(Value::is_object).unwrap_or_else(|| json!({}));
    let on = value.get("on").and_then(Value::as_bool).unwrap_or(false);
    let phrase = value.get("phrase").and_then(Value::as_str).and_then(clean_phrase).unwrap_or_else(|| DEFAULT_PHRASE.into());
    (on, phrase, value)
}

fn write_config(path: &Path, value: &Value) -> Result<(), EngineError> {
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(EngineError::failed)?;
    }
    let tmp = path.with_file_name(".wake.json.tmp");
    std::fs::write(&tmp, format!("{}\n", serde_json::to_string_pretty(value).map_err(EngineError::failed)?))
        .map_err(EngineError::failed)?;
    std::fs::rename(&tmp, path).map_err(EngineError::failed)
}

async fn systemctl(args: &[&str]) -> Result<(bool, String), EngineError> {
    let out = Command::new("systemctl")
        .arg("--user")
        .args(args)
        .stdin(Stdio::null())
        .output()
        .await
        .map_err(|e| EngineError::Failed(format!("Couldn’t reach systemd ({e}).")))?;
    let text = if out.status.success() { &out.stdout } else { &out.stderr };
    Ok((out.status.success(), String::from_utf8_lossy(text).trim().to_string()))
}

async fn running() -> bool {
    matches!(systemctl(&["is-active", UNIT]).await, Ok((true, _)))
}

/// `wisp-wake check PHRASE`: {"ok", "error", "microphone"}.
pub(crate) fn check_answer(stdout: &str) -> Result<String, EngineError> {
    let v: Value = serde_json::from_str(stdout.trim())
        .map_err(|_| EngineError::Failed("“Hey Will” couldn’t check this computer.".into()))?;
    let error = v.get("error").and_then(Value::as_str).unwrap_or("").to_string();
    if v.get("ok").and_then(Value::as_bool) != Some(true) {
        return Err(EngineError::Failed(if error.is_empty() { "“Hey Will” can’t run here.".into() } else { error }));
    }
    Ok(error)
}

async fn check(phrase: &str) -> Result<String, EngineError> {
    let mut cmd = Command::new(wake_bin());
    cmd.args(["check", phrase]).stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::null()).kill_on_drop(true);
    let out = tokio::time::timeout(Duration::from_secs(60), cmd.output())
        .await
        .map_err(|_| EngineError::Failed("“Hey Will” took too long to start.".into()))?
        .map_err(|e| EngineError::Failed(format!("Couldn’t start “Hey Will” ({e}).")))?;
    check_answer(&String::from_utf8_lossy(&out.stdout))
}

#[tauri::command]
pub async fn wake() -> Result<Wake, EngineError> {
    let text = std::fs::read_to_string(config_path()).ok();
    let (on, phrase, _) = read_config(text.as_deref());
    Ok(Wake { on, phrase, running: on && running().await, note: String::new() })
}

#[tauri::command]
pub async fn set_wake(on: bool, phrase: Option<String>) -> Result<Wake, EngineError> {
    let path = config_path();
    let text = std::fs::read_to_string(&path).ok();
    let (_, old_phrase, mut value) = read_config(text.as_deref());
    let phrase = match phrase {
        Some(p) => clean_phrase(&p).ok_or_else(|| EngineError::Failed("Use two to four plain words, like “hey will”.".into()))?,
        None => old_phrase,
    };
    let mut note = String::new();
    if on {
        note = check(&phrase).await?;
    }
    value["on"] = json!(on);
    value["phrase"] = json!(phrase);
    write_config(&path, &value)?;
    let (ok, err) = if on {
        let (ok, err) = systemctl(&["enable", UNIT]).await?;
        if ok { systemctl(&["restart", UNIT]).await? } else { (ok, err) }
    } else {
        systemctl(&["disable", "--now", UNIT]).await?
    };
    if !ok {
        return Err(EngineError::Failed(format!("Couldn’t turn “Hey Will” {}: {err}", if on { "on" } else { "off" })));
    }
    Ok(Wake { on, phrase, running: on && running().await, note })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn phrases() {
        assert_eq!(clean_phrase("Hey Will").as_deref(), Some("hey will"));
        assert_eq!(clean_phrase("  OK,  computer! ").as_deref(), Some("ok computer"));
        assert_eq!(clean_phrase("will"), None);
        assert_eq!(clean_phrase("a b c d e"), None);
        assert_eq!(clean_phrase(""), None);
    }

    #[test]
    fn config() {
        assert_eq!(read_config(None).0, false);
        assert_eq!(read_config(None).1, "hey will");
        let (on, phrase, value) = read_config(Some(r#"{"on": true, "phrase": "Hello Fox", "sensitivity": 0.6}"#));
        assert!(on);
        assert_eq!(phrase, "hello fox");
        assert_eq!(value["sensitivity"], json!(0.6)); // kept when the page saves
        assert_eq!(read_config(Some(r#"{"on": "yes"}"#)).0, false);
        assert_eq!(read_config(Some("[1]")).1, "hey will");
    }

    #[test]
    fn check_answers() {
        assert_eq!(check_answer(r#"{"ok": true, "error": "", "microphone": true}"#).unwrap(), "");
        assert_eq!(check_answer(r#"{"ok": true, "error": "No microphone found.", "microphone": false}"#).unwrap(), "No microphone found.");
        assert!(matches!(check_answer(r#"{"ok": false, "error": "Hey Will can’t start: x"}"#), Err(EngineError::Failed(e)) if e.contains("can’t start")));
        assert!(check_answer("").is_err());
    }
}
