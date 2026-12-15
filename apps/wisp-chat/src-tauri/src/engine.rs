//! Talks to Will's engine: Hermes Agent's local API server (D-2.01-2).
//!
//! The engine listens on 127.0.0.1 (default port 8642) and wants a bearer
//! key. Both are read from Hermes's own settings file, `~/.hermes/.env`
//! (or `$HERMES_HOME/.env`), the same place the GNOME Shell extension reads.
//! The key stays here in Rust: the web view never sees it.

use std::collections::HashMap;
use std::io::Read;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::io::AsRawFd;
use std::path::{Path, PathBuf};
use std::time::Duration;

use base64::Engine as _;
use futures_util::StreamExt;
use serde::Serialize;
use serde_json::{json, Value};
use tauri::ipc::Channel;

// The pictures Wisp shows and sends: the same list as `describe_paths`.
use crate::IMAGE_EXTENSIONS;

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

/// Chat and run ids go into the engine's URL paths, so only plain ones get
/// through (CHB-14, SEC-20): 1 to 200 bytes of letters, digits and
/// `_ . : @ -`, and never "." or "..". Hermes's own ids all fit
/// (`20261207_101500_a1b2c3`, `wisp-<secs>-<hex>`, `cron_<hex>_<ts>`,
/// `room_<hex>`, `run_<hex>`). An id with `/`, `?`, `#`, `%` or a space
/// would reach another endpoint or break the path. It is refused rather
/// than encoded, because the engine decodes `%2F` before routing.
pub(crate) fn check_id(id: &str) -> Result<&str, EngineError> {
    let plain = !id.is_empty()
        && id.len() <= 200
        && id != "."
        && id != ".."
        && id.bytes().all(|b| b.is_ascii_alphanumeric() || b"_.:@-".contains(&b));
    if plain {
        Ok(id)
    } else {
        Err(EngineError::Failed("That chat can’t be found.".into()))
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
    static CLIENT: std::sync::OnceLock<reqwest::Client> = std::sync::OnceLock::new();
    CLIENT.get_or_init(|| reqwest::Client::builder()
        .connect_timeout(Duration::from_secs(5))
        .build().expect("http client")).clone()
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
        .map_err(offline)?
        .error_for_status().map_err(EngineError::failed)?;
    Ok(())
}

/// The kind of picture these first bytes start, or None if they don't start
/// one Wisp knows. The bytes decide, not the file's name (CHB-13).
fn sniff(head: &[u8]) -> Option<&'static str> {
    if head.starts_with(&[0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A]) {
        Some("image/png")
    } else if head.starts_with(&[0xFF, 0xD8, 0xFF]) {
        Some("image/jpeg")
    } else if head.starts_with(b"GIF87a") || head.starts_with(b"GIF89a") {
        Some("image/gif")
    } else if head.len() >= 12 && head.starts_with(b"RIFF") && &head[8..12] == b"WEBP" {
        Some("image/webp")
    } else if head.len() >= 18
        && head.starts_with(b"BM")
        // "BM" alone is any file that starts so: a real one is followed, at
        // byte 14, by the size of one of the known picture headers.
        && [12, 40, 52, 56, 108, 124].contains(&u32::from_le_bytes([head[14], head[15], head[16], head[17]]))
    {
        Some("image/bmp")
    } else {
        None
    }
}

/// Is `real` (a canonical path) inside one of `roots`? Whole folder names
/// only: `~/.hermes-old` is not inside `~/.hermes`.
fn under_any(real: &Path, roots: &[PathBuf]) -> bool {
    roots.iter().any(|root| real.starts_with(root))
}

/// Folders whose files never become pictures for the web view (CHB-13,
/// SEC-20): Wisp's settings, this login's keys and Will's engine (keys,
/// chats, logs). The second list are the exceptions inside them: Hermes's
/// copies of pictures sent in chats, which the chat shows (a phone chat's
/// pictures are only there). Hermes 0.23 keeps the copy a message names in
/// `cache/documents/native-inputs`, after staging it in `cache/images`; the
/// `*_cache` folders are the older names of the same places.
/// `~/Will/Recordings` and the skills Hermes links to `~/Will` are outside.
fn private_roots() -> (Vec<PathBuf>, Vec<PathBuf>) {
    let real = |p: PathBuf| std::fs::canonicalize(&p).unwrap_or(p);
    let mut closed = Vec::new();
    if let Some(home) = std::env::var_os("HOME").filter(|h| !h.is_empty()) {
        closed.push(real(PathBuf::from(home).join(".config/wisp")));
    }
    if let Some(run) = std::env::var_os("XDG_RUNTIME_DIR").filter(|r| !r.is_empty()) {
        closed.push(real(PathBuf::from(run).join("wisp")));
    }
    // Where `approval_key` reads, whatever XDG_RUNTIME_DIR says.
    let uid = unsafe { libc::getuid() };
    closed.push(real(PathBuf::from(format!("/run/user/{uid}/wisp"))));
    let hermes = hermes_home();
    let open: Vec<PathBuf> = ["cache/images", "image_cache", "cache/documents/native-inputs", "document_cache/native-inputs"]
        .into_iter()
        .map(|dir| real(hermes.join(dir)))
        .collect();
    closed.push(real(hermes));
    (closed, open)
}

/// Does this path name a picture Wisp shows?
fn picture_name(path: &Path) -> bool {
    let ext = path.extension().map(|e| e.to_string_lossy().to_ascii_lowercase()).unwrap_or_default();
    IMAGE_EXTENSIONS.contains(&ext.as_str())
}

/// A picture on disk as a data URL. Only real pictures, at most 15 MB, and
/// never from the folders in `private_roots` (CHB-13, SEC-20): a script
/// that got into the web view can't read keys or other files through it.
fn image_data_url(path: &str) -> Result<String, EngineError> {
    let name = Path::new(path)
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_else(|| "that file".into());
    let cant_read = || EngineError::Failed(format!("Can’t read {name}."));
    let not_picture = || EngineError::Failed(format!("Can’t show {name} as a picture."));
    let too_big = || EngineError::Failed(format!("{name} is too big to send as a picture (over 15 MB)."));

    let real = std::fs::canonicalize(path).map_err(|_| cant_read())?;
    if !picture_name(&real) {
        return Err(not_picture());
    }
    // Open it, then check the file that was opened: a file swapped in after
    // the check above is the one judged, and a pipe can't hang the read.
    let file = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(&real)
        .map_err(|_| cant_read())?;
    let meta = file.metadata().map_err(|_| cant_read())?;
    if !meta.is_file() {
        return Err(not_picture());
    }
    let opened = std::fs::read_link(format!("/proc/self/fd/{}", file.as_raw_fd())).unwrap_or(real);
    let (closed, open) = private_roots();
    if !picture_name(&opened) || (under_any(&opened, &closed) && !under_any(&opened, &open)) {
        return Err(not_picture());
    }
    if meta.len() > MAX_IMAGE_BYTES {
        return Err(too_big());
    }
    // Read at most one byte past the limit, in case it grew meanwhile.
    let mut bytes = Vec::new();
    file.take(MAX_IMAGE_BYTES + 1).read_to_end(&mut bytes).map_err(|_| cant_read())?;
    if bytes.len() as u64 > MAX_IMAGE_BYTES {
        return Err(too_big());
    }
    let mime = sniff(&bytes).ok_or_else(not_picture)?;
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
    intro_step: Option<String>,
    on_event: Channel<Value>,
) -> Result<String, EngineError> {
    check_id(&session_id)?;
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
    let mut instructions: Vec<String> = crate::projects::instructions_for(&session_id).into_iter().collect();
    // Meet Will (D-7.06-6): after each answer Will hears what to say next.
    // Only Wisp's own fixed words for a known step, never the window's text.
    if let Some(step) = intro_step.as_deref() {
        instructions.extend(crate::onboarding::intro_instructions(step));
    }
    if !instructions.is_empty() {
        body["instructions"] = json!(instructions.join("\n\n"));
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
    check_id(&run_id)?;

    let follow_id = run_id.clone();
    let follower = tauri::async_runtime::spawn(async move {
        if let Err(e) = follow(&cfg, &follow_id, &on_event).await {
            let _ = on_event.send(json!({"event": "run.failed", "error": e}));
        }
    });
    let mut tasks = followers().lock().unwrap_or_else(|e| e.into_inner());
    tasks.retain(|t| !t.inner().is_finished());
    tasks.push(follower);
    Ok(run_id)
}

fn followers() -> &'static std::sync::Mutex<Vec<tauri::async_runtime::JoinHandle<()>>> {
    static FOLLOWERS: std::sync::OnceLock<std::sync::Mutex<Vec<tauri::async_runtime::JoinHandle<()>>>> = std::sync::OnceLock::new();
    FOLLOWERS.get_or_init(|| std::sync::Mutex::new(Vec::new()))
}

#[tauri::command]
pub fn unfollow_runs() {
    for task in followers().lock().unwrap_or_else(|e| e.into_inner()).drain(..) { task.abort(); }
}

/// Read the run's event stream (SSE) and pass every event to the window.
async fn follow(cfg: &Config, run_id: &str, on_event: &Channel<Value>) -> Result<(), String> {
    check_id(run_id).map_err(|e| match e {
        EngineError::NotSetUp(m) | EngineError::Offline(m) | EngineError::Failed(m) => m,
    })?;
    let mut seen: i64 = -1;
    for attempt in 0..4 {
        let mut req = client().get(format!("{}/v1/runs/{run_id}/events", cfg.base))
            .bearer_auth(&cfg.key).header("Accept", "text/event-stream");
        if seen >= 0 { req = req.header("Last-Event-ID", seen.to_string()); }
        let res = tokio::time::timeout(Duration::from_secs(30), req.send()).await;
        let res = match res { Ok(Ok(r)) => r, _ => {
            if attempt == 3 { return Err("Will's engine stopped answering.".into()); }
            continue;
        }};
        if !res.status().is_success() { return Err(format!("Will's engine answered {}.", res.status())); }
        let mut stream = res.bytes_stream();
        let mut buf = Vec::new();
        loop {
            let chunk = match tokio::time::timeout(Duration::from_secs(45), stream.next()).await {
                Ok(Some(Ok(chunk))) => chunk,
                _ => break,
            };
            buf.extend_from_slice(&chunk);
            while let Some(nl) = buf.iter().position(|b| *b == b'\n') {
                let line: Vec<u8> = buf.drain(..=nl).collect();
                let line = String::from_utf8_lossy(&line);
                let Some(data) = line.trim_end().strip_prefix("data:") else { continue };
                let Ok(event) = serde_json::from_str::<Value>(data.trim()) else { continue };
                if let Some(seq) = event.get("seq").and_then(Value::as_i64) {
                    if seq <= seen { continue; }
                    seen = seq;
                }
                let name = event.get("event").and_then(Value::as_str).unwrap_or("").to_string();
                if on_event.send(event).is_err() { return Ok(()); }
                if matches!(name.as_str(), "run.completed" | "run.failed" | "run.cancelled" | "run.interrupted") { return Ok(()); }
            }
        }
        tokio::time::sleep(Duration::from_secs(1 << attempt)).await;
    }
    Err("Will's engine closed the chat stream early. Open the chat to recover the answer.".into())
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
    check_id(&run_id)?;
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
    check_id(&run_id)?;
    let cfg = config()?;
    client()
        .post(format!("{}/v1/runs/{run_id}/stop", cfg.base))
        .bearer_auth(&cfg.key)
        .timeout(Duration::from_secs(15))
        .json(&json!({}))
        .send()
        .await
        .map_err(offline)?
        .error_for_status().map_err(EngineError::failed)?;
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
    check_id(&session_id)?;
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
    check_id(&session_id)?;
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
    check_id(&run_id)?;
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
    check_id(&run_id)?;
    let cfg = config()?;
    let follower = tauri::async_runtime::spawn(async move {
        if let Err(e) = follow(&cfg, &run_id, &on_event).await {
            let _ = on_event.send(json!({"event": "run.failed", "error": e}));
        }
    });
    let mut tasks = followers().lock().unwrap_or_else(|e| e.into_inner());
    tasks.retain(|t| !t.inner().is_finished());
    tasks.push(follower);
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
    // An id that can't go into a URL path can't be opened either (CHB-14).
    // Activity and Crons take their ids from here too.
    if check_id(&id).is_err() {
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
    let id = check_id(id)?;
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

fn undo_bin() -> PathBuf {
    std::env::var_os("WISP_CHAT_UNDO_BIN")
        .filter(|_| cfg!(debug_assertions))
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/usr/libexec/wisp/wisp-chat-undo"))
}

/// Try again and Edit (D-3.01-8): take your last message and Will's answer to
/// it out of the chat, so Will no longer sees them, and give back the text of
/// the message. The window sends it again (Try again) or puts it back in the
/// message box (Edit). Hermes's API server has no undo, so
/// `/usr/libexec/wisp/wisp-chat-undo` does it on Hermes's own database. The
/// window offers it only when Will isn't working in that chat.
#[tauri::command]
pub async fn undo_last_turn(session_id: String) -> Result<String, EngineError> {
    check_id(&session_id)?;
    let mut cmd = tokio::process::Command::new(undo_bin());
    cmd.arg(&session_id)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::null())
        .kill_on_drop(true);
    let out = tokio::time::timeout(Duration::from_secs(30), cmd.output())
        .await
        .map_err(|_| EngineError::failed("Undo took too long."))?
        .map_err(|e| EngineError::Failed(format!("Couldn't undo ({e}).")))?;
    undo_answer(&String::from_utf8_lossy(&out.stdout))
}

/// What wisp-chat-undo printed: the undone text, or its words for why not.
fn undo_answer(stdout: &str) -> Result<String, EngineError> {
    let line = stdout.lines().rev().find(|l| l.trim_start().starts_with('{')).unwrap_or("");
    let v: Value = serde_json::from_str(line).unwrap_or(Value::Null);
    if v.get("ok").and_then(Value::as_bool) == Some(true) {
        return Ok(v.get("text").and_then(Value::as_str).unwrap_or("").to_string());
    }
    let why = v.get("error").and_then(Value::as_str).unwrap_or("Couldn't undo.");
    Err(EngineError::Failed(why.to_string()))
}

fn goals_bin() -> PathBuf {
    std::env::var_os("WISP_GOALS_BIN")
        .filter(|_| cfg!(debug_assertions))
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/usr/libexec/wisp/wisp-goals"))
}

/// Goals and loops (D-3.01-9): the chat's goal and loop, as
/// `/usr/libexec/wisp/wisp-goals` reads them from Hermes (`{goal, loop}`,
/// each null when there is none). With `action` ("pause", "resume" or
/// "stop") and `kind` ("goal" or "loop") it changes that one first.
#[tauri::command]
pub async fn chat_automation(session_id: String, action: Option<String>, kind: Option<String>) -> Result<Value, EngineError> {
    check_id(&session_id)?;
    let mut args: Vec<String> = Vec::new();
    match (action.as_deref(), kind.as_deref()) {
        (None, _) => args.extend(["status".to_string(), session_id]),
        (Some(a @ ("pause" | "resume" | "stop")), Some(k @ ("goal" | "loop"))) => {
            args.extend([a.to_string(), k.to_string(), session_id])
        }
        _ => return Err(EngineError::failed("That can’t be done to a goal.")),
    }
    let mut cmd = tokio::process::Command::new(goals_bin());
    cmd.args(&args)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::piped())
        .stderr(std::process::Stdio::null())
        .kill_on_drop(true);
    let out = tokio::time::timeout(Duration::from_secs(20), cmd.output())
        .await
        .map_err(|_| EngineError::failed("Reading the chat’s goal took too long."))?
        .map_err(|e| EngineError::Failed(format!("Couldn't read the chat's goal ({e}).")))?;
    automation_answer(&String::from_utf8_lossy(&out.stdout))
}

fn automation_answer(stdout: &str) -> Result<Value, EngineError> {
    let line = stdout.lines().rev().find(|l| l.trim_start().starts_with('{')).unwrap_or("");
    let v: Value = serde_json::from_str(line).unwrap_or(Value::Null);
    if v.get("ok").and_then(Value::as_bool) == Some(true) {
        return Ok(json!({"goal": v.get("goal").cloned().unwrap_or(Value::Null),
                         "loop": v.get("loop").cloned().unwrap_or(Value::Null)}));
    }
    let why = v.get("error").and_then(Value::as_str).unwrap_or("Couldn't read the chat's goal.");
    Err(EngineError::Failed(why.to_string()))
}

/// The chats with these ids, for a project's page: they may be older than
/// any page of the chat list. Chats Hermes no longer has are left out.
#[tauri::command]
pub async fn chats_by_id(ids: Vec<String>) -> Result<Vec<ChatSummary>, EngineError> {
    let cfg = config()?;
    // Ids that can't be in a URL path are left out, like chats Hermes lost.
    let paths: Vec<String> = ids
        .iter()
        .filter(|id| check_id(id).is_ok())
        .map(|id| format!("/api/sessions/{id}"))
        .collect();
    let mut out = Vec::new();
    for batch in paths.chunks(8) {
        let reads = batch.iter().map(|path| get_json(&cfg, path));
        for meta in futures_util::future::join_all(reads).await {
            let Some(s) = meta?.get("session").cloned() else { continue };
            if let Some(chat) = summary(&s) { out.push(chat); }
        }
    }
    out.sort_by(|a, b| b.last_active.total_cmp(&a.last_active));
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn automation_answers() {
        let v = automation_answer("{\"ok\": true, \"goal\": {\"text\": \"x\"}, \"loop\": null}").unwrap();
        assert_eq!(v["goal"]["text"], "x");
        assert!(v["loop"].is_null());
        assert!(automation_answer("{\"ok\": false, \"error\": \"nope\"}").is_err());
        assert!(automation_answer("").is_err());
    }

    #[test]
    fn undo_answers() {
        assert_eq!(undo_answer("{\"ok\": true, \"text\": \"hello\", \"undone\": 1}\n").unwrap(), "hello");
        // Hermes's own Python may print a warning first.
        assert_eq!(undo_answer("warning: x\n{\"ok\": true, \"text\": \"hi\"}").unwrap(), "hi");
        let err = undo_answer("{\"ok\": false, \"error\": \"There is nothing to undo in this chat.\"}").unwrap_err();
        assert!(format!("{err:?}").contains("nothing to undo"));
        assert!(undo_answer("").is_err());
        assert!(undo_answer("Traceback ...").is_err());
    }

    #[test]
    fn plain_ids_only() {
        for good in [
            "20261207_101500_a1b2c3",
            "wisp-1765100000-0a1b2c",
            "cron_3f9a1c2b4d5e_1765100000",
            "room_5e6f7a8b",
            "run_0123456789abcdef",
            "telegram:12345@group",
            "a.b",
        ] {
            assert_eq!(check_id(good).ok(), Some(good), "{good}");
        }
        let long = "a".repeat(201);
        assert!(check_id(&"a".repeat(200)).is_ok());
        for bad in [
            "",
            ".",
            "..",
            "a/b",
            "x/../../../api/jobs/abc",
            "a?b",
            "a#b",
            "a%2Fb",
            "a b",
            long.as_str(),
            "chät",
            "a\nb",
        ] {
            assert!(check_id(bad).is_err(), "{bad:?}");
        }
        assert!(summary(&json!({"id": "x/../../../api/jobs/abc", "title": "Odd"})).is_none());
        assert!(summary(&json!({"id": "wisp-1-a", "title": "Fine"})).is_some());
    }

    #[test]
    fn pictures_by_their_bytes() {
        let png = [0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A, 0, 0, 0, 13];
        assert_eq!(sniff(&png), Some("image/png"));
        assert_eq!(sniff(&[0xFF, 0xD8, 0xFF, 0xE0]), Some("image/jpeg"));
        assert_eq!(sniff(b"GIF89a...."), Some("image/gif"));
        assert_eq!(sniff(b"RIFF\x10\0\0\0WEBPVP8 "), Some("image/webp"));
        let mut bmp = b"BM\x36\0\0\0\0\0\0\0\x36\0\0\0".to_vec();
        bmp.extend_from_slice(&40u32.to_le_bytes());
        assert_eq!(sniff(&bmp), Some("image/bmp"));
        assert_eq!(sniff(b"BM\x36\0"), None);
        assert_eq!(sniff(b"BMW owners' club notes, page 1"), None);
        assert_eq!(sniff(b"RIFF\x10\0\0\0WAVE"), None);
        assert_eq!(sniff(b"API_SERVER_KEY=sk-123"), None);
        assert_eq!(sniff(b""), None);

        let dir = std::env::temp_dir().join(format!("wisp-image-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let path = |name: &str| dir.join(name).to_string_lossy().into_owned();
        std::fs::write(dir.join("tiny.png"), png).unwrap();
        assert!(image_data_url(&path("tiny.png")).unwrap().starts_with("data:image/png;base64,"));
        // A text file with a picture's name is refused.
        std::fs::write(dir.join("x.png"), "API_SERVER_KEY=sk-123\n").unwrap();
        let err = image_data_url(&path("x.png")).unwrap_err();
        assert!(matches!(&err, EngineError::Failed(m) if m.contains("x.png") && !m.contains(&*dir.to_string_lossy())), "{err:?}");
        // The bytes name the kind, not the file name.
        std::fs::write(dir.join("photo.png"), [0xFFu8, 0xD8, 0xFF, 0xE0, 0, 16]).unwrap();
        assert!(image_data_url(&path("photo.png")).unwrap().starts_with("data:image/jpeg;base64,"));
        // Not a picture's name: refused before it is read.
        std::fs::write(dir.join(".env"), "API_SERVER_KEY=sk-123\n").unwrap();
        assert!(image_data_url(&path(".env")).is_err());
        std::fs::write(dir.join("notes.txt"), png).unwrap();
        assert!(image_data_url(&path("notes.txt")).is_err());
        // A link with a picture's name to a file that isn't one.
        #[cfg(unix)]
        {
            let _ = std::fs::remove_file(dir.join("link.png"));
            std::os::unix::fs::symlink(dir.join(".env"), dir.join("link.png")).unwrap();
            assert!(image_data_url(&path("link.png")).is_err());
        }
        assert!(image_data_url(&path("missing.png")).is_err());
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn private_folders_but_phone_pictures() {
        let closed = [PathBuf::from("/home/u/.hermes"), PathBuf::from("/home/u/.config/wisp")];
        let open = [
            PathBuf::from("/home/u/.hermes/cache/images"),
            PathBuf::from("/home/u/.hermes/image_cache"),
            PathBuf::from("/home/u/.hermes/cache/documents/native-inputs"),
        ];
        let refused = |p: &str| under_any(Path::new(p), &closed) && !under_any(Path::new(p), &open);
        assert!(refused("/home/u/.hermes/.env"));
        assert!(refused("/home/u/.hermes/sessions/a.png"));
        assert!(refused("/home/u/.config/wisp/x.png"));
        assert!(!refused("/home/u/.hermes/cache/images/tg_123.jpg"));
        assert!(!refused("/home/u/.hermes/image_cache/wa_456.png"));
        assert!(!refused("/home/u/.hermes/cache/documents/native-inputs/0a1b/photo.jpg"));
        assert!(refused("/home/u/.hermes/cache/documents/report.png"));
        assert!(!refused("/home/u/Will/Recordings/rec-1/shots/1.png"));
        assert!(!refused("/home/u/.hermes-old/a.png"), "whole folder names only");
        assert!(!refused("/home/u/Pictures/cat.png"));
    }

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
