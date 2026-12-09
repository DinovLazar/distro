//! Self-building (Phase 4.06): Will improves Wisp and himself (D-4.06-1).
//!
//! Two switches since Phase 6.03 (D-6.03-4), one for each half:
//! - "Will can change Wisp", off by default: what Will builds in his
//!   workshop and you approved, made live by `/usr/libexec/wisp/wisp-workshop`
//!   (each change a git commit there, so any of them can be undone). The
//!   switch is `~/.config/wisp/self-building.json`; the `wisp-self-building`
//!   Hermes plugin gives Will his build tools only while it is on.
//! - "Will learns from his work", on by default: Hermes's learning loop,
//!   saving and polishing skills on his own after long tasks
//!   (`skills.creation_nudge_interval`) and tidying old ones
//!   (`curator.enabled`), set through Hermes's settings backend like the
//!   memory switch (D-4.05-4). `wisp-engine-setup` turns it on once (its
//!   default step 3).
//!
//! The page reads the workshop only, so opening it never wakes Hermes's
//! settings backend.

use std::path::PathBuf;
use std::process::Stdio;
use std::time::Duration;

use serde_json::{json, Value};
use tokio::process::Command;

use crate::backend;
use crate::engine::EngineError;
use crate::hermes;

/// Hermes's own value when its config says nothing (agent_init.py).
const LEARNING_INTERVAL: u64 = 10;

fn workshop_bin() -> PathBuf {
    // `WISP_WORKSHOP_BIN` counts in development builds only: in a release,
    // Will could set it and point the app at a program he wrote (SEC-06).
    std::env::var_os("WISP_WORKSHOP_BIN")
        .filter(|_| cfg!(debug_assertions))
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/usr/libexec/wisp/wisp-workshop"))
}

/// Run `wisp-workshop <args> --json`; its `{"error": ...}` becomes ours.
async fn workshop(args: &[&str]) -> Result<Value, EngineError> {
    let mut cmd = Command::new(workshop_bin());
    cmd.args(args)
        .arg("--json")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true);
    let out = tokio::time::timeout(Duration::from_secs(120), cmd.output())
        .await
        .map_err(|_| EngineError::Failed("Will’s workshop took too long to answer.".into()))?
        .map_err(|e| EngineError::Failed(format!("Couldn’t open Will’s workshop ({e}).")))?;
    let text = String::from_utf8_lossy(&out.stdout);
    let value: Value = serde_json::from_str(text.trim()).map_err(|_| {
        let err = String::from_utf8_lossy(&out.stderr);
        EngineError::Failed(format!("Will’s workshop gave no answer. {}", err.trim()).trim().to_string())
    })?;
    if let Some(e) = value.get("error").and_then(Value::as_str) {
        return Err(EngineError::Failed(e.to_string()));
    }
    Ok(value)
}

/// Hermes's learning loop on or off, in its config.
fn learning(on: bool) -> Value {
    json!({"config": {
        "skills": {"creation_nudge_interval": if on { LEARNING_INTERVAL } else { 0 }},
        "curator": {"enabled": on},
    }})
}

/// Whether learning is on, from Hermes's `skills` settings: an interval of
/// 0 is off; no setting is Hermes's own default, on.
fn learning_from(skills: &Value) -> bool {
    skills.get("creation_nudge_interval").and_then(Value::as_u64).unwrap_or(LEARNING_INTERVAL) > 0
}

/// Read through Hermes's own command line, so opening the page never starts
/// the settings backend. None when it can't be read.
async fn learning_on() -> Option<bool> {
    let out = hermes::run(&["config", "get", "skills", "--json"], Duration::from_secs(30)).await.ok()?;
    if !out.ok {
        return out.text.contains("Config key not set").then_some(true);
    }
    hermes::json(&out.text).map(|v| learning_from(&v))
}

/// Whether Will may change Wisp (`on`) and learns from his work
/// (`learning`, null when unknown), and every change he made, newest first.
#[tauri::command]
pub async fn self_building() -> Result<Value, EngineError> {
    let mut status = workshop(&["status"]).await?;
    if let Value::Object(map) = &mut status {
        map.insert("learning".into(), learning_on().await.map_or(Value::Null, Value::Bool));
    }
    Ok(status)
}

/// "Will can change Wisp" on or off. Off keeps what Will already built
/// (D-4.06-2) and makes his build tools refuse at once.
#[tauri::command]
pub async fn set_self_building(on: bool) -> Result<Value, EngineError> {
    workshop(&[if on { "on" } else { "off" }]).await
}

/// "Will learns from his work" on or off (D-6.03-4). Off must work even when
/// Hermes's settings backend can't start (CHB-08): then it goes through
/// Hermes's own command line and an engine restart.
#[tauri::command]
pub async fn set_learning(on: bool) -> Result<(), EngineError> {
    match backend::send(reqwest::Method::PUT, "/api/config", learning(on)).await {
        Ok(_) => Ok(()),
        Err(e) if on => Err(e),
        Err(e) => {
            eprintln!("wisp: learning off: Will's settings didn't answer ({e:?}); using Hermes's command line");
            learning_off_by_command_line().await;
            Ok(())
        }
    }
}

/// Learning off through `hermes config set`, then an engine restart so it
/// counts. Only logs what fails: the Off has already happened.
async fn learning_off_by_command_line() {
    let mut changed = false;
    for (key, value) in [("skills.creation_nudge_interval", "0"), ("curator.enabled", "false")] {
        match hermes::run(&["config", "set", key, value], Duration::from_secs(60)).await {
            Ok(out) if out.ok => changed = true,
            Ok(out) => eprintln!("wisp: couldn't set {key}: {}", hermes::gist(&out.text)),
            Err(e) => eprintln!("wisp: couldn't set {key}: {e:?}"),
        }
    }
    if changed {
        if let Err(e) = backend::restart_engine().await {
            eprintln!("wisp: couldn't restart Will's engine: {e:?}");
        }
    }
}

/// Take one change back.
#[tauri::command]
pub async fn undo_build(id: String) -> Result<Value, EngineError> {
    if id.is_empty() || !id.chars().all(|c| c.is_ascii_hexdigit()) {
        return Err(EngineError::Failed("That isn’t one of Will’s changes.".into()));
    }
    workshop(&["undo", &id]).await
}

/// Show the workshop folder in Files.
#[tauri::command]
pub async fn open_workshop() -> Result<(), EngineError> {
    let status = workshop(&["status"]).await?;
    let folder = status
        .get("folder")
        .and_then(Value::as_str)
        .ok_or_else(|| EngineError::Failed("Will’s workshop has no folder yet.".into()))?;
    if !std::path::Path::new(folder).is_dir() {
        return Err(EngineError::Failed("Will hasn’t built anything yet.".into()));
    }
    tauri_plugin_opener::open_path(folder, None::<&str>)
        .map_err(|e| EngineError::Failed(format!("Couldn’t open the folder ({e}).")))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn learning_follows_the_switch() {
        let on = learning(true);
        assert_eq!(on["config"]["skills"]["creation_nudge_interval"], 10);
        assert_eq!(on["config"]["curator"]["enabled"], true);
        let off = learning(false);
        assert_eq!(off["config"]["skills"]["creation_nudge_interval"], 0);
        assert_eq!(off["config"]["curator"]["enabled"], false);
    }

    #[test]
    fn learning_reads_hermes_settings() {
        assert!(learning_from(&json!({})));
        assert!(learning_from(&json!({"creation_nudge_interval": 10})));
        assert!(!learning_from(&json!({"creation_nudge_interval": 0})));
        assert!(learning_from(&Value::Null));
    }
}
