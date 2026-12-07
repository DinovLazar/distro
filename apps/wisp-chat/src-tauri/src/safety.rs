//! Will's safety rules (D-4.03-7, SEC-24): whether they are on, and the fix
//! when they are not. After Will's engine starts, `wisp-engine-check` writes
//! `/run/user/<uid>/wisp/engine-status.json`:
//! `{"safety": "on" | "off" | "unknown", "problems": [...], ...}`. "off" means the
//! `wisp-autonomy` plugin isn't running or Hermes's approvals aren't manual,
//! so Will would act without asking. The chat shows a banner then, and its
//! button runs `fix_safety_rules`, only when the user clicks it.

use std::path::{Path, PathBuf};
use std::time::Duration;

use serde::Serialize;
use serde_json::Value;

use crate::backend;
use crate::engine::EngineError;
use crate::hermes;

#[derive(Serialize)]
pub struct Safety {
    /// "on", "off" or "unknown" (no status yet, or one Wisp can't read).
    safety: String,
    /// What the health check found wrong: "autonomy-off" (the plugin isn't
    /// running), "approvals-not-manual", "approval-guard-off" (answers
    /// without the approval key are not refused; a restart tries again).
    problems: Vec<String>,
}

/// Keyed on the uid, never on XDG_RUNTIME_DIR, like the approval key.
fn status_file() -> PathBuf {
    let uid = unsafe { libc::getuid() };
    PathBuf::from(format!("/run/user/{uid}/wisp/engine-status.json"))
}

fn safety_in(path: &Path) -> Safety {
    let doc = std::fs::read_to_string(path)
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .unwrap_or(Value::Null);
    let safety = match doc.get("safety").and_then(Value::as_str) {
        Some(s @ ("on" | "off")) => s.to_string(),
        _ => "unknown".to_string(),
    };
    let problems: Vec<String> = doc
        .get("problems")
        .and_then(Value::as_array)
        .map(|list| list.iter().filter_map(Value::as_str).map(str::to_string).collect())
        .unwrap_or_default();
    Safety { safety, problems }
}

/// Are Will's safety rules on? A missing or unreadable status is "unknown",
/// not an error: the engine may still be starting.
#[tauri::command]
pub async fn safety_status() -> Safety {
    safety_in(&status_file())
}

/// Turn Will's safety rules back on: the `wisp-autonomy` plugin on,
/// approvals manual, then a restart so the engine loads both (its health
/// check then writes a fresh status).
#[tauri::command]
pub async fn fix_safety_rules() -> Result<(), EngineError> {
    crate::plugins::set_plugin_enabled("wisp-autonomy".into(), true).await?;
    let out = hermes::run(&["config", "set", "approvals.mode", "manual"], Duration::from_secs(60)).await?;
    if !out.ok {
        return Err(EngineError::Failed(hermes::gist(&out.text)));
    }
    backend::restart_engine().await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_the_health_check() {
        let dir = std::env::temp_dir().join(format!("wisp-safety-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let file = dir.join("engine-status.json");
        assert_eq!(safety_in(&file).safety, "unknown", "no file yet");
        std::fs::write(&file, r#"{"version": 1, "safety": "off", "problems": ["approvals-not-manual", 3]}"#).unwrap();
        let s = safety_in(&file);
        assert_eq!(s.safety, "off");
        assert_eq!(s.problems, vec!["approvals-not-manual".to_string()]);
        std::fs::write(&file, r#"{"safety": "on"}"#).unwrap();
        let s = safety_in(&file);
        assert_eq!(s.safety, "on");
        assert!(s.problems.is_empty());
        std::fs::write(&file, r#"{"safety": "maybe"}"#).unwrap();
        assert_eq!(safety_in(&file).safety, "unknown");
        std::fs::write(&file, "{\"safety\": \"of").unwrap();
        assert_eq!(safety_in(&file).safety, "unknown", "caught half-written");
        std::fs::write(&file, "[]").unwrap();
        assert_eq!(safety_in(&file).safety, "unknown");
        let _ = std::fs::remove_dir_all(&dir);
    }
}
