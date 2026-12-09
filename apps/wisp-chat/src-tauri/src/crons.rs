//! Crons (Phase 4.03): jobs Will runs on its own, on a schedule. They are
//! Hermes Agent's cron jobs, through its API server's `/api/jobs`. A new
//! job is made from a short form, "what" and "when" in plain words
//! (D-4.03-1); Hermes reads "every weekday at 8am", "every 2h", "in 30m"
//! or a cron line itself. Each run is a chat of its own (source "cron",
//! id `cron_<job>_<time>`), which the chat list marks Scheduled.
//!
//! A job can also send its result to a phone app that is on (D-4.03-8):
//! Hermes's `deliver` becomes "local,<app>", so the run still stays on this
//! PC as a chat, and the answer goes to the app's home chat too. Telegram,
//! WhatsApp and Signal get the first person on the app's allow list as
//! their home chat when there is none yet; Discord and Slack need a channel,
//! set with /sethome in it.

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
    /// The phone app the result also goes to ("telegram", ...), or None.
    send_to: Option<String>,
}

/// The phone apps a job may send its result to, as Hermes names them.
const PHONE_TARGETS: [&str; 5] = ["telegram", "whatsapp", "signal", "discord", "slack"];

/// The phone app in Hermes's `deliver` ("local,telegram" -> telegram).
fn send_to_of(deliver: &str) -> Option<String> {
    deliver
        .split(',')
        .map(|t| t.trim().split(':').next().unwrap_or("").to_ascii_lowercase())
        .find(|t| PHONE_TARGETS.contains(&t.as_str()))
}

/// Hermes's `deliver` for a job that stays on this PC and maybe goes to one app.
fn deliver_for(send_to: Option<&str>) -> String {
    match send_to {
        Some(app) => format!("local,{app}"),
        None => "local".into(),
    }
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
        send_to: text("deliver").as_deref().and_then(send_to_of),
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
pub async fn create_job(name: String, prompt: String, when: String, send_to: Option<String>) -> Result<Job, EngineError> {
    let cfg = engine::config()?;
    let send_to = send_to.filter(|a| !a.is_empty());
    if let Some(app) = send_to.as_deref() {
        ready_to_send(app).await?;
    }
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
    // taskbar dot and a notification tell you (D-4.03-2). A phone app gets
    // them too when one is picked (D-4.03-8).
    let body = json!({"name": name, "prompt": prompt, "schedule": when, "deliver": deliver_for(send_to.as_deref())});
    let made = send(&cfg, reqwest::Method::POST, "/api/jobs", Some(body)).await?;
    made.get("job").and_then(job).ok_or_else(|| EngineError::Failed("Will's engine made the job but didn't say so.".into()))
}

/// Change where a job's result goes: this PC only (None) or a phone app too.
#[tauri::command]
pub async fn job_send_to(id: String, send_to: Option<String>) -> Result<(), EngineError> {
    check_id(&id)?;
    let send_to = send_to.filter(|a| !a.is_empty());
    if let Some(app) = send_to.as_deref() {
        ready_to_send(app).await?;
    }
    let cfg = engine::config()?;
    let body = json!({"deliver": deliver_for(send_to.as_deref())});
    send(&cfg, reqwest::Method::PATCH, &format!("/api/jobs/{id}"), Some(body)).await?;
    Ok(())
}

/// A phone app can take a job's result: it is on, and it has a home chat.
/// Telegram, WhatsApp and Signal without one get the first person on their
/// allow list (a private chat with that person); Discord and Slack post in
/// a channel, which only /sethome in that channel can name.
async fn ready_to_send(app: &str) -> Result<(), EngineError> {
    if !PHONE_TARGETS.contains(&app) {
        return Err(EngineError::Failed(format!("Wisp can't send results to {app}.")));
    }
    let data = crate::backend::get("/api/messaging/platforms").await?;
    let card = data
        .get("platforms")
        .and_then(Value::as_array)
        .and_then(|all| all.iter().find(|p| p.get("id").and_then(Value::as_str) == Some(app)))
        .cloned()
        .unwrap_or(Value::Null);
    let name = card.get("name").and_then(Value::as_str).unwrap_or(app).to_string();
    if crate::phone::state_of(&card) == "not-set-up" {
        return Err(EngineError::Failed(format!("Set up {name} in Phone chat first.")));
    }
    if card.get("home_channel").is_some_and(|h| !h.is_null()) {
        return Ok(());
    }
    let home_key = format!("{}_HOME_CHANNEL", app.to_ascii_uppercase());
    // `hermes config get` prints the value and exits 0, or says "Config key
    // not set" and exits 1.
    if let Ok(out) = crate::hermes::run(&["config", "get", &home_key], Duration::from_secs(30)).await {
        if out.ok && !out.text.trim().is_empty() {
            return Ok(());
        }
    }
    let Some(first) = home_from_allow_list(app, &card) else {
        return Err(EngineError::Failed(match app {
            "discord" | "slack" => format!(
                "Type /sethome to Will in the {name} channel where the results should go, then pick {name} again."
            ),
            _ => format!("Add who may talk to Will on {name} first."),
        }));
    };
    let out = crate::hermes::run(&["config", "set", &home_key, &first], Duration::from_secs(30)).await?;
    if !out.ok {
        return Err(EngineError::Failed(format!("Couldn’t tell Will where to send results on {name}.")));
    }
    Ok(())
}

/// The first person on a phone app's allow list, as a home chat: only for
/// apps where a person's id is also the private chat with them.
fn home_from_allow_list(app: &str, card: &Value) -> Option<String> {
    if !matches!(app, "telegram" | "whatsapp" | "signal") {
        return None;
    }
    let key = format!("{}_ALLOWED_USERS", app.to_ascii_uppercase());
    card.get("env_vars")?
        .as_array()?
        .iter()
        .find(|v| v.get("key").and_then(Value::as_str) == Some(key.as_str()))?
        .get("value")?
        .as_str()?
        .split(',')
        .map(str::trim)
        .find(|e| !e.is_empty() && !e.contains('*') && e.chars().all(|c| c.is_ascii_alphanumeric() || c == '+' || c == '-'))
        .map(str::to_string)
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_the_phone_app_out_of_deliver() {
        assert_eq!(send_to_of("local"), None);
        assert_eq!(send_to_of("local,telegram"), Some("telegram".into()));
        assert_eq!(send_to_of("telegram:12345"), Some("telegram".into()));
        assert_eq!(send_to_of("origin, WhatsApp"), Some("whatsapp".into()));
        assert_eq!(send_to_of("inbox"), None);
    }

    #[test]
    fn writes_deliver_that_keeps_the_run_on_this_pc() {
        assert_eq!(deliver_for(None), "local");
        assert_eq!(deliver_for(Some("signal")), "local,signal");
    }

    #[test]
    fn a_home_chat_comes_from_the_first_person_allowed() {
        let card = json!({"env_vars": [{"key": "TELEGRAM_ALLOWED_USERS", "value": " 12345, 678"}]});
        assert_eq!(home_from_allow_list("telegram", &card), Some("12345".into()));
        let wa = json!({"env_vars": [{"key": "WHATSAPP_ALLOWED_USERS", "value": "15557654321"}]});
        assert_eq!(home_from_allow_list("whatsapp", &wa), Some("15557654321".into()));
        let everyone = json!({"env_vars": [{"key": "SIGNAL_ALLOWED_USERS", "value": "*"}]});
        assert_eq!(home_from_allow_list("signal", &everyone), None);
        let discord = json!({"env_vars": [{"key": "DISCORD_ALLOWED_USERS", "value": "42"}]});
        assert_eq!(home_from_allow_list("discord", &discord), None);
        assert_eq!(home_from_allow_list("telegram", &json!({})), None);
    }
}
