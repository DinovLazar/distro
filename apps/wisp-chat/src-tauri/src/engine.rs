//! Talks to Will's engine: Hermes Agent's local API server (D-2.01-2).
//!
//! The engine listens on 127.0.0.1 (default port 8642) and wants a bearer
//! key. Both are read from Hermes's own settings file, `~/.hermes/.env`
//! (or `$HERMES_HOME/.env`), the same place the GNOME Shell extension reads.
//! The key stays here in Rust: the web view never sees it.

use std::collections::HashMap;
use std::path::PathBuf;
use std::time::Duration;

use base64::Engine as _;
use futures_util::StreamExt;
use serde::Serialize;
use serde_json::{json, Value};
use tauri::ipc::Channel;

const DEFAULT_PORT: u16 = 8642;
/// Pictures bigger than this are refused: they would only slow the chat down.
const MAX_IMAGE_BYTES: u64 = 15 * 1024 * 1024;

pub fn hermes_home() -> PathBuf {
    if let Some(home) = std::env::var_os("HERMES_HOME") {
        return PathBuf::from(home);
    }
    let home = std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default();
    home.join(".hermes")
}

fn read_env_file() -> HashMap<String, String> {
    let mut env = HashMap::new();
    let Ok(text) = std::fs::read_to_string(hermes_home().join(".env")) else {
        return env;
    };
    for raw in text.lines() {
        let line = raw.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let Some((k, v)) = line.split_once('=') else { continue };
        let mut v = v.trim();
        if v.len() >= 2
            && ((v.starts_with('"') && v.ends_with('"')) || (v.starts_with('\'') && v.ends_with('\'')))
        {
            v = &v[1..v.len() - 1];
        }
        env.insert(k.trim().to_string(), v.to_string());
    }
    env
}

/// Errors the chat window knows how to explain.
#[derive(Debug, Serialize)]
#[serde(tag = "kind", content = "message", rename_all = "kebab-case")]
pub enum EngineError {
    /// Hermes has no API server key yet (Will is not set up).
    NotSetUp(String),
    /// Nothing answers on the port (the engine is not running).
    Offline(String),
    /// The engine answered, but with an error.
    Failed(String),
}

impl EngineError {
    pub(crate) fn failed(e: impl std::fmt::Display) -> Self {
        EngineError::Failed(e.to_string())
    }
}

pub(crate) struct Config {
    pub(crate) base: String,
    pub(crate) key: String,
}

pub(crate) fn config() -> Result<Config, EngineError> {
    let env = read_env_file();
    let enabled = env
        .get("API_SERVER_ENABLED")
        .map(|v| v.eq_ignore_ascii_case("true"))
        .unwrap_or(false);
    let key = env.get("API_SERVER_KEY").cloned().unwrap_or_default();
    if !enabled || key.is_empty() {
        return Err(EngineError::NotSetUp("Will is not set up yet.".into()));
    }
    let port = env
        .get("API_SERVER_PORT")
        .and_then(|p| p.parse::<u16>().ok())
        .unwrap_or(DEFAULT_PORT);
    Ok(Config { base: format!("http://127.0.0.1:{port}"), key })
}

pub(crate) fn client() -> reqwest::Client {
    reqwest::Client::builder()
        .connect_timeout(Duration::from_secs(5))
        .build()
        .expect("http client")
}

pub(crate) fn offline(e: reqwest::Error) -> EngineError {
    EngineError::Offline(format!("Will's engine is not running ({e})."))
}

pub(crate) async fn get_json(cfg: &Config, path: &str) -> Result<Value, EngineError> {
    let res = client()
        .get(format!("{}{}", cfg.base, path))
        .bearer_auth(&cfg.key)
        .timeout(Duration::from_secs(30))
        .send()
        .await
        .map_err(offline)?;
    let status = res.status();
    if status == reqwest::StatusCode::NOT_FOUND {
        return Ok(Value::Null);
    }
    if !status.is_success() {
        return Err(EngineError::Failed(format!("Will's engine answered {status}.")));
    }
    res.json().await.map_err(EngineError::failed)
}

/// Is Will ready to talk? Ok(()) or the reason why not.
#[tauri::command]
pub async fn engine_status() -> Result<(), EngineError> {
    let cfg = config()?;
    client()
        .get(format!("{}/health", cfg.base))
        .timeout(Duration::from_secs(5))
        .send()
        .await
        .map_err(offline)?;
    Ok(())
}

fn image_data_url(path: &str) -> Result<String, EngineError> {
    let meta = std::fs::metadata(path).map_err(|e| EngineError::Failed(format!("Can't read {path}: {e}")))?;
    if meta.len() > MAX_IMAGE_BYTES {
        return Err(EngineError::Failed(format!(
            "{path} is too big to send as a picture (over 15 MB)."
        )));
    }
    let bytes = std::fs::read(path).map_err(|e| EngineError::Failed(format!("Can't read {path}: {e}")))?;
    let mime = match path.rsplit('.').next().map(|e| e.to_ascii_lowercase()).as_deref() {
        Some("jpg") | Some("jpeg") => "image/jpeg",
        Some("gif") => "image/gif",
        Some("webp") => "image/webp",
        Some("bmp") => "image/bmp",
        _ => "image/png",
    };
    Ok(format!(
        "data:{mime};base64,{}",
        base64::engine::general_purpose::STANDARD.encode(bytes)
    ))
}

/// A small preview of a picture for the composer and the chat.
#[tauri::command]
pub async fn image_preview(path: String) -> Result<String, EngineError> {
    image_data_url(&path)
}

/// The model and effort the user picked in the chat. Empty fields mean
/// "Will's default" (Hermes's own settings).
#[derive(serde::Deserialize, Default)]
pub struct ModelChoice {
    provider: Option<String>,
    model: Option<String>,
    effort: Option<String>,
}

#[derive(Serialize)]
pub struct ModelInfo {
    id: String,
    /// The model can think longer (an effort level means something).
    reasoning: bool,
}

#[derive(Serialize)]
pub struct ProviderInfo {
    slug: String,
    name: String,
    models: Vec<ModelInfo>,
}

#[derive(Serialize)]
pub struct ModelOptions {
    /// Will's default provider and model (Hermes's config).
    provider: String,
    model: String,
    providers: Vec<ProviderInfo>,
}

/// The models Will can use right now: every provider that is signed in and
/// lists models, from Hermes's own picker inventory.
#[tauri::command]
pub async fn model_options() -> Result<ModelOptions, EngineError> {
    let cfg = config()?;
    let data = get_json(&cfg, "/api/model/options").await?;
    let text = |v: Option<&Value>| v.and_then(Value::as_str).unwrap_or("").to_string();
    let mut providers = Vec::new();
    for p in data.get("providers").and_then(Value::as_array).into_iter().flatten() {
        if p.get("authenticated").and_then(Value::as_bool) != Some(true) {
            continue;
        }
        let caps = p.get("capabilities");
        let models: Vec<ModelInfo> = p
            .get("models")
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .map(|id| ModelInfo {
                id: id.to_string(),
                reasoning: caps
                    .and_then(|c| c.get(id))
                    .and_then(|c| c.get("reasoning"))
                    .and_then(Value::as_bool)
                    .unwrap_or(true),
            })
            .collect();
        if models.is_empty() {
            continue;
        }
        providers.push(ProviderInfo { slug: text(p.get("slug")), name: text(p.get("name")), models });
    }
    // Will's default provider first.
    let current = text(data.get("provider"));
    providers.sort_by_key(|p| p.slug != current);
    Ok(ModelOptions { provider: current, model: text(data.get("model")), providers })
}

/// Send one message and stream Will's answer back over `on_event`.
///
/// `text` already carries the "[Attached file: …]" lines for files and
/// folders (Will reads them with its own file tools). `images` are paths of
/// pictures, sent as image parts so a vision model can see them.
/// Returns the run id at once; the events follow on the channel.
#[tauri::command]
pub async fn send_message(
    session_id: String,
    text: String,
    images: Vec<String>,
    choice: Option<ModelChoice>,
    on_event: Channel<Value>,
) -> Result<String, EngineError> {
    let cfg = config()?;
    let input = if images.is_empty() {
        Value::String(text)
    } else {
        let mut parts = vec![json!({"type": "text", "text": text})];
        for path in &images {
            parts.push(json!({"type": "image_url", "image_url": {"url": image_data_url(path)?}}));
        }
        json!([{"role": "user", "content": parts}])
    };
    let mut body = json!({"input": input, "session_id": session_id});
    // A chat in a project: Will hears the project's folder and notes
    // with every message (D-4.02-1).
    if let Some(instructions) = crate::projects::instructions_for(&session_id) {
        body["instructions"] = json!(instructions);
    }
    let choice = choice.unwrap_or_default();
    let filled = |v: Option<String>| v.filter(|s| !s.trim().is_empty());
    if let (Some(provider), Some(model)) = (filled(choice.provider), filled(choice.model)) {
        body["provider"] = json!(provider);
        body["model"] = json!(model);
    }
    if let Some(effort) = filled(choice.effort) {
        body["model_options"] = json!({"reasoning_effort": effort});
    }
    let res = client()
        .post(format!("{}/v1/runs", cfg.base))
        .bearer_auth(&cfg.key)
        .timeout(Duration::from_secs(60))
        .json(&body)
        .send()
        .await
        .map_err(offline)?;
    let status = res.status();
    let body: Value = res.json().await.unwrap_or(Value::Null);
    if !status.is_success() {
        let detail = body
            .pointer("/error/message")
            .and_then(Value::as_str)
            .unwrap_or("");
        return Err(EngineError::Failed(format!("Will's engine answered {status}. {detail}")));
    }
    let run_id = body
        .get("run_id")
        .and_then(Value::as_str)
        .ok_or_else(|| EngineError::failed("Will's engine gave no run id."))?
        .to_string();

    let follow_id = run_id.clone();
    tauri::async_runtime::spawn(async move {
        if let Err(e) = follow(&cfg, &follow_id, &on_event).await {
            let _ = on_event.send(json!({"event": "run.failed", "error": e}));
        }
    });
    Ok(run_id)
}

/// Read the run's event stream (SSE) and pass every event to the window.
async fn follow(cfg: &Config, run_id: &str, on_event: &Channel<Value>) -> Result<(), String> {
    let res = client()
        .get(format!("{}/v1/runs/{run_id}/events", cfg.base))
        .bearer_auth(&cfg.key)
        .header("Accept", "text/event-stream")
        .send()
        .await
        .map_err(|e| format!("Lost Will's engine ({e})."))?;
    if !res.status().is_success() {
        return Err(format!("Will's engine answered {}.", res.status()));
    }
    let mut stream = res.bytes_stream();
    let mut buf: Vec<u8> = Vec::new();
    while let Some(chunk) = stream.next().await {
        let chunk = chunk.map_err(|e| format!("Lost Will's engine ({e})."))?;
        buf.extend_from_slice(&chunk);
        while let Some(nl) = buf.iter().position(|b| *b == b'\n') {
            let line: Vec<u8> = buf.drain(..=nl).collect();
            let line = String::from_utf8_lossy(&line);
            let line = line.trim_end();
            // ids, ": keepalive" comments and blank lines are skipped
            let Some(data) = line.strip_prefix("data:") else { continue };
            let Ok(event) = serde_json::from_str::<Value>(data.trim()) else { continue };
            let name = event.get("event").and_then(Value::as_str).unwrap_or("").to_string();
            let _ = on_event.send(event);
            if matches!(
                name.as_str(),
                "run.completed" | "run.failed" | "run.cancelled" | "run.interrupted"
            ) {
                return Ok(());
            }
        }
    }
    Err("Will's engine closed the chat stream early.".into())
}

/// Answer an allow/deny question. `choice` is "once", "always" or "deny".
/// Returns false when the question had already gone (timed out or answered).
#[tauri::command]
pub async fn answer_approval(
    run_id: String,
    request_id: Option<String>,
    generation: Option<i64>,
    choice: String,
) -> Result<bool, EngineError> {
    let cfg = config()?;
    // Newer Hermes runs want exactly these three fields (see approvals.js).
    let body = match (&request_id, generation) {
        (Some(id), Some(g)) => json!({"request_id": id, "execution_generation": g, "choice": choice}),
        (Some(id), None) => json!({"request_id": id, "choice": choice}),
        _ => json!({"choice": choice}),
    };
    let mut req = client()
        .post(format!("{}/v1/runs/{run_id}/approval", cfg.base))
        .bearer_auth(&cfg.key)
        .timeout(Duration::from_secs(30))
        .json(&body);
    if let Some(key) = approval_key() {
        req = req.header("X-Wisp-Approval", key);
    }
    let res = req.send().await.map_err(offline)?;
    match res.status().as_u16() {
        200..=299 => Ok(true),
        404 | 409 => Ok(false),
        // The engine wants the approval key and didn't get the right one.
        403 => Err(EngineError::Failed("Wisp couldn’t confirm this answer. Try again.".into())),
        s => Err(EngineError::Failed(format!("Will's engine answered {s}."))),
    }
}

/// The key that answers Will's questions, apart from the one that starts
/// his runs: `wisp-engine-setup` writes it to this login's runtime folder,
/// which Will can't read without asking you (D-2.05-5, SEC-05). Read on
/// every answer, since it changes with each login.
fn approval_key() -> Option<String> {
    let uid = unsafe { libc::getuid() };
    let key = std::fs::read_to_string(format!("/run/user/{uid}/wisp/approval.key")).ok()?;
    let key = key.trim();
    (!key.is_empty()).then(|| key.to_string())
}

/// Stop Will mid-answer.
#[tauri::command]
pub async fn stop_run(run_id: String) -> Result<(), EngineError> {
    let cfg = config()?;
    client()
        .post(format!("{}/v1/runs/{run_id}/stop", cfg.base))
        .bearer_auth(&cfg.key)
        .timeout(Duration::from_secs(15))
        .json(&json!({}))
        .send()
        .await
        .map_err(offline)?;
    Ok(())
}

#[derive(Serialize)]
pub struct ChatMessage {
    role: String,
    text: String,
    images: usize,
}

#[derive(Serialize)]
pub struct Chat {
    title: Option<String>,
    messages: Vec<ChatMessage>,
}

fn message_text(content: &Value) -> (String, usize) {
    match content {
        Value::String(s) => (s.clone(), 0),
        Value::Array(parts) => {
            let mut text = Vec::new();
            let mut images = 0;
            for p in parts {
                match p.get("type").and_then(Value::as_str) {
                    Some("text") | Some("input_text") => {
                        text.push(p.get("text").and_then(Value::as_str).unwrap_or("").to_string())
                    }
                    Some("image_url") | Some("input_image") => images += 1,
                    _ => {}
                }
            }
            (text.join("\n"), images)
        }
        _ => (String::new(), 0),
    }
}

/// The chat's title, or None while Will has not named it yet.
#[tauri::command]
pub async fn chat_title(session_id: String) -> Result<Option<String>, EngineError> {
    let cfg = config()?;
    let meta = get_json(&cfg, &format!("/api/sessions/{session_id}")).await?;
    Ok(meta
        .pointer("/session/title")
        .and_then(Value::as_str)
        .map(str::to_string)
        .filter(|t| !t.trim().is_empty()))
}

/// Load an earlier chat (opened with `--chat <id>`): its title and the
/// user's and Will's messages, without tool calls and internal notes.
#[tauri::command]
pub async fn load_chat(session_id: String) -> Result<Chat, EngineError> {
    let cfg = config()?;
    let title = chat_title(session_id.clone()).await?;
    let list = get_json(&cfg, &format!("/api/sessions/{session_id}/messages?inline_images=false")).await?;
    let mut messages = Vec::new();
    for m in list.get("data").and_then(Value::as_array).into_iter().flatten() {
        let role = m.get("role").and_then(Value::as_str).unwrap_or("");
        if role != "user" && role != "assistant" {
            continue;
        }
        let (text, images) = message_text(m.get("content").unwrap_or(&Value::Null));
        if text.trim().is_empty() && images == 0 {
            continue; // an assistant turn that only called tools
        }
        messages.push(ChatMessage { role: role.to_string(), text, images });
    }
    Ok(Chat { title, messages })
}

// --- Linked chats (Phase 3.02) ---------------------------------------------

/// Runs that are over: no more events will come.
const FINISHED: [&str; 4] = ["completed", "failed", "cancelled", "interrupted"];

#[derive(Serialize)]
pub struct RunInfo {
    /// The chat the run belongs to.
    session_id: Option<String>,
    /// Will is still on it.
    live: bool,
}

/// Where a run stands, or None if the engine no longer knows it.
#[tauri::command]
pub async fn run_status(run_id: String) -> Result<Option<RunInfo>, EngineError> {
    let cfg = config()?;
    let run = get_json(&cfg, &format!("/v1/runs/{run_id}")).await?;
    if run.is_null() {
        return Ok(None);
    }
    let status = run.get("status").and_then(Value::as_str).unwrap_or("completed");
    Ok(Some(RunInfo {
        session_id: run.get("session_id").and_then(Value::as_str).map(str::to_string),
        live: !FINISHED.contains(&status),
    }))
}

/// Follow a run that is already going (one started from Super, or in
/// another window). The engine replays its events from the start, so the
/// answer so far shows up at once and the rest streams in.
#[tauri::command]
pub async fn follow_run(run_id: String, on_event: Channel<Value>) -> Result<(), EngineError> {
    let cfg = config()?;
    tauri::async_runtime::spawn(async move {
        if let Err(e) = follow(&cfg, &run_id, &on_event).await {
            let _ = on_event.send(json!({"event": "run.failed", "error": e}));
        }
    });
    Ok(())
}

#[derive(Serialize)]
pub struct ChatSummary {
    id: String,
    title: Option<String>,
    /// The start of the first message.
    preview: String,
    /// Seconds since 1970.
    last_active: f64,
    /// Where the chat was started: "api_server" for Wisp, or Hermes's own
    /// doors ("cli", "telegram", "cron", ...).
    source: String,
    /// Kept at the top of the list (Phase 4.02).
    pinned: bool,
}

impl ChatSummary {
    pub(crate) fn id(&self) -> &str {
        &self.id
    }

    pub(crate) fn source(&self) -> &str {
        &self.source
    }

    /// Will's name for the chat, or its first words (as `chatName` in the
    /// window does, without the "[Attached …]" lines).
    pub(crate) fn name(&self) -> String {
        if let Some(t) = self.title.as_deref().filter(|t| !t.trim().is_empty()) {
            return t.trim().to_string();
        }
        let first: String = self
            .preview
            .lines()
            .filter(|l| !l.trim_start().starts_with("[Attached"))
            .collect::<Vec<_>>()
            .join(" ");
        let words = first.split_whitespace().collect::<Vec<_>>().join(" ");
        if words.is_empty() {
            "Untitled chat".into()
        } else {
            words
        }
    }
}

#[derive(Serialize)]
pub struct ChatPage {
    chats: Vec<ChatSummary>,
    more: bool,
}

/// One row of Hermes's chat list (or one chat), as the window shows it.
pub(crate) fn summary(s: &Value) -> Option<ChatSummary> {
    if s.get("is_internal_child").and_then(Value::as_bool) == Some(true) {
        return None;
    }
    let text = |v: Option<&Value>| v.and_then(Value::as_str).unwrap_or("").to_string();
    let id = text(s.get("id"));
    if id.is_empty() {
        return None;
    }
    let title = text(s.get("title"));
    Some(ChatSummary {
        id,
        title: (!title.trim().is_empty()).then_some(title),
        preview: text(s.get("preview")),
        last_active: s
            .get("last_active")
            .or_else(|| s.get("started_at"))
            .and_then(Value::as_f64)
            .unwrap_or(0.0),
        source: text(s.get("source")),
        pinned: s.get("pinned").and_then(Value::as_bool).unwrap_or(false),
    })
}

/// Every saved chat, newest first, however it was started (D-3.02-1).
/// Pinned chats come on the first page wherever they are (Phase 4.02).
#[tauri::command]
pub async fn list_chats(offset: u32, limit: u32) -> Result<ChatPage, EngineError> {
    let cfg = config()?;
    let limit = limit.clamp(1, 200);
    let page = get_json(&cfg, &format!("/api/sessions?limit={limit}&offset={offset}")).await?;
    let chats = page.get("data").and_then(Value::as_array).into_iter().flatten().filter_map(summary).collect();
    Ok(ChatPage { chats, more: page.get("has_more").and_then(Value::as_bool).unwrap_or(false) })
}

// --- Old chats (Phase 4.02) ------------------------------------------------

/// PATCH or DELETE one of Hermes's chats. Hermes says why it refused
/// (a title already taken, say) in `error.message`.
async fn change_session(cfg: &Config, method: reqwest::Method, id: &str, body: Option<Value>) -> Result<(), EngineError> {
    let method_was_delete = method == reqwest::Method::DELETE;
    let mut req = client()
        .request(method, format!("{}/api/sessions/{id}", cfg.base))
        .bearer_auth(&cfg.key)
        .timeout(Duration::from_secs(30));
    if let Some(body) = body {
        req = req.json(&body);
    }
    let res = req.send().await.map_err(offline)?;
    let status = res.status();
    // Deleting a chat that is already gone is done, not an error.
    let gone = status == reqwest::StatusCode::NOT_FOUND && method_was_delete;
    if status.is_success() || gone {
        return Ok(());
    }
    let body: Value = res.json().await.unwrap_or(Value::Null);
    let detail = body.pointer("/error/message").and_then(Value::as_str).unwrap_or("");
    Err(EngineError::Failed(if detail.is_empty() {
        format!("Will's engine answered {status}.")
    } else {
        detail.to_string()
    }))
}

/// Give a chat a new name.
#[tauri::command]
pub async fn rename_chat(session_id: String, title: String) -> Result<(), EngineError> {
    let cfg = config()?;
    let title: String = title.split_whitespace().collect::<Vec<_>>().join(" ");
    change_session(&cfg, reqwest::Method::PATCH, &session_id, Some(json!({"title": title}))).await
}

/// Keep a chat at the top of the list, or let it go back.
#[tauri::command]
pub async fn pin_chat(session_id: String, pinned: bool) -> Result<(), EngineError> {
    let cfg = config()?;
    change_session(&cfg, reqwest::Method::PATCH, &session_id, Some(json!({"pinned": pinned}))).await
}

/// Delete a chat for good: Hermes drops it and its messages. It leaves its
/// project too.
#[tauri::command]
pub async fn delete_chat(session_id: String) -> Result<(), EngineError> {
    let cfg = config()?;
    change_session(&cfg, reqwest::Method::DELETE, &session_id, None).await?;
    crate::projects::forget_chat(&session_id);
    Ok(())
}

/// The chats with these ids, for a project's page: they may be older than
/// any page of the chat list. Chats Hermes no longer has are left out.
#[tauri::command]
pub async fn chats_by_id(ids: Vec<String>) -> Result<Vec<ChatSummary>, EngineError> {
    let cfg = config()?;
    let paths: Vec<String> = ids.iter().map(|id| format!("/api/sessions/{id}")).collect();
    let reads = paths.iter().map(|path| get_json(&cfg, path));
    let mut out = Vec::new();
    for meta in futures_util::future::join_all(reads).await {
        let Some(s) = meta?.get("session").cloned() else { continue };
        if let Some(chat) = summary(&s) {
            out.push(chat);
        }
    }
    out.sort_by(|a, b| b.last_active.total_cmp(&a.last_active));
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Against a running Hermes API server with chats `wisp-a` and `wisp-b`
    /// (HERMES_HOME pointing at its settings):
    /// `cargo test -- --ignored old_chats_live`.
    #[test]
    #[ignore]
    fn old_chats_live() {
        tauri::async_runtime::block_on(async {
            rename_chat("wisp-a".into(), "  Garden   plan ".into()).await.unwrap();
            pin_chat("wisp-b".into(), true).await.unwrap();
            let got = chats_by_id(vec!["wisp-a".into(), "wisp-b".into(), "missing".into()]).await.unwrap();
            assert_eq!(got.len(), 2);
            let a = got.iter().find(|c| c.id == "wisp-a").unwrap();
            assert_eq!(a.title.as_deref(), Some("Garden plan"));
            assert!(got.iter().find(|c| c.id == "wisp-b").unwrap().pinned);
            let page = list_chats(0, 50).await.unwrap();
            assert!(page.chats.iter().any(|c| c.id == "wisp-b" && c.pinned));
            pin_chat("wisp-b".into(), false).await.unwrap();
            delete_chat("wisp-a".into()).await.unwrap();
            delete_chat("wisp-a".into()).await.unwrap(); // already gone: still fine
            let page = list_chats(0, 50).await.unwrap();
            assert!(!page.chats.iter().any(|c| c.id == "wisp-a"));
            assert!(page.chats.iter().any(|c| c.id == "wisp-b" && !c.pinned));
        });
    }
}
