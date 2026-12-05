//! Crons (Phase 4.03): jobs Will runs on its own, on a schedule. They are
//! Hermes Agent's cron jobs, through its API server's `/api/jobs`. A new
//! job is made from a short form, "what" and "when" in plain words
//! (D-4.03-1); Hermes reads "every weekday at 8am", "every 2h", "in 30m"
//! or a cron line itself. Each run is a chat of its own (source "cron",
//! id `cron_<job>_<time>`), which the chat list marks Scheduled.

use std::time::Duration;

use serde::Serialize;
use serde_json::{json, Value};

use crate::engine::{self, ChatSummary, Config, EngineError};

#[derive(Serialize)]
pub struct Job {
    id: String,
    name: String,
    prompt: String,
    /// The schedule the way it was typed, or Hermes's reading of it.
    when: String,
    /// "scheduled", "paused", "running", "completed" or "error".
    state: String,
    /// ISO times, or null.
    next_run: Option<String>,
    last_run: Option<String>,
    /// "ok" or "error" after a run.
    last_status: Option<String>,
    last_error: Option<String>,
}

fn job(v: &Value) -> Option<Job> {
    let text = |k: &str| v.get(k).and_then(Value::as_str).map(str::to_string);
    let id = text("id")?;
    let enabled = v.get("enabled").and_then(Value::as_bool).unwrap_or(true);
    let running = v.get("live_execution").map(|l| !l.is_null()).unwrap_or(false);
    let mut state = text("state").unwrap_or_else(|| "scheduled".into());
    if running {
        state = "running".into();
    } else if !enabled && state == "scheduled" {
        state = "paused".into();
    }
    Some(Job {
        name: text("name").filter(|n| !n.trim().is_empty()).unwrap_or_else(|| id.clone()),
        prompt: text("prompt").unwrap_or_default(),
        when: text("schedule_display")
            .or_else(|| v.pointer("/schedule/display").and_then(Value::as_str).map(str::to_string))
            .unwrap_or_default(),
        state,
        next_run: text("next_run_at"),
        last_run: text("last_run_at"),
        last_status: text("last_status"),
        last_error: text("last_error"),
        id,
    })
}

/// Send a change to `/api/jobs` and turn Hermes's refusal into a sentence.
async fn send(cfg: &Config, method: reqwest::Method, path: &str, body: Option<Value>) -> Result<Value, EngineError> {
    let mut req = engine::client()
        .request(method, format!("{}{}", cfg.base, path))
        .bearer_auth(&cfg.key)
        .timeout(Duration::from_secs(30));
    if let Some(body) = body {
        req = req.json(&body);
    }
    let res = req.send().await.map_err(engine::offline)?;
    let status = res.status();
    let body: Value = res.json().await.unwrap_or(Value::Null);
    if status.is_success() {
        return Ok(body);
    }
    if status == reqwest::StatusCode::NOT_IMPLEMENTED {
        return Err(EngineError::Failed("Will's engine was installed without scheduled jobs.".into()));
    }
    let detail = body
        .get("error")
        .and_then(|e| e.as_str().map(str::to_string).or_else(|| e.get("message").and_then(Value::as_str).map(str::to_string)))
        .unwrap_or_default();
    Err(EngineError::Failed(if detail.is_empty() {
        format!("Will's engine answered {status}.")
    } else {
        detail
    }))
}

fn check_id(id: &str) -> Result<(), EngineError> {
    if id.len() == 12 && id.chars().all(|c| c.is_ascii_hexdigit()) {
        Ok(())
    } else {
        Err(EngineError::Failed("That job doesn't exist.".into()))
    }
}

/// Every job, paused and finished ones too, the next to run first.
#[tauri::command]
pub async fn list_jobs() -> Result<Vec<Job>, EngineError> {
    let cfg = engine::config()?;
    let data = engine::get_json(&cfg, "/api/jobs?include_disabled=true").await?;
    let mut jobs: Vec<Job> = data.get("jobs").and_then(Value::as_array).into_iter().flatten().filter_map(job).collect();
    jobs.sort_by(|a, b| {
        let key = |j: &Job| (j.state != "running", j.next_run.is_none(), j.next_run.clone().unwrap_or_default());
        key(a).cmp(&key(b))
    });
    Ok(jobs)
}

/// A new job: what Will should do and when, in plain words.
#[tauri::command]
pub async fn create_job(name: String, prompt: String, when: String) -> Result<Job, EngineError> {
    let cfg = engine::config()?;
    let prompt = prompt.trim().to_string();
    let when = when.trim().to_string();
    let mut name: String = name.split_whitespace().collect::<Vec<_>>().join(" ");
    if name.is_empty() {
        // The first words of the task make a fine name.
        name = prompt.split_whitespace().take(6).collect::<Vec<_>>().join(" ");
        if name.chars().count() > 48 {
            name = name.chars().take(47).collect::<String>() + "…";
        }
    }
    if prompt.is_empty() {
        return Err(EngineError::Failed("Say what Will should do.".into()));
    }
    if when.is_empty() {
        return Err(EngineError::Failed("Say when Will should do it.".into()));
    }
    // Results stay on this PC (Hermes keeps each run as a chat); the
    // taskbar dot and a notification tell you (D-4.03-2).
    let body = json!({"name": name, "prompt": prompt, "schedule": when, "deliver": "local"});
    let made = send(&cfg, reqwest::Method::POST, "/api/jobs", Some(body)).await?;
    made.get("job").and_then(job).ok_or_else(|| EngineError::Failed("Will's engine made the job but didn't say so.".into()))
}

/// Pause, resume or run a job now.
#[tauri::command]
pub async fn job_action(id: String, action: String) -> Result<(), EngineError> {
    check_id(&id)?;
    if !matches!(action.as_str(), "pause" | "resume" | "run") {
        return Err(EngineError::Failed(format!("Unknown job action {action}.")));
    }
    let cfg = engine::config()?;
    send(&cfg, reqwest::Method::POST, &format!("/api/jobs/{id}/{action}"), Some(json!({}))).await?;
    Ok(())
}

/// Delete a job. The chats of its past runs stay.
#[tauri::command]
pub async fn delete_job(id: String) -> Result<(), EngineError> {
    check_id(&id)?;
    let cfg = engine::config()?;
    send(&cfg, reqwest::Method::DELETE, &format!("/api/jobs/{id}"), None).await?;
    Ok(())
}

/// The chats of a job's past runs, newest first.
#[tauri::command]
pub async fn job_runs(id: String) -> Result<Vec<ChatSummary>, EngineError> {
    check_id(&id)?;
    let cfg = engine::config()?;
    let prefix = format!("cron_{id}_");
    let page = engine::get_json(&cfg, "/api/sessions?source=cron&limit=200").await?;
    Ok(page
        .get("data")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter(|s| s.get("id").and_then(Value::as_str).is_some_and(|i| i.starts_with(&prefix)))
        .filter_map(engine::summary)
        .take(10)
        .collect())
}
