//! Settings (Phase 4.04): how Will thinks and what it may do. Every way in
//! that D-2.01-1 allows: an API key for Claude, OpenAI, Gemini or
//! OpenRouter, Sign in with ChatGPT and a local model. Claude Pro or Max
//! can't be used by Will: Anthropic doesn't let other apps use Claude plans,
//! so Claude is by API key only (D-7.06-5). Then Will's default model
//! and effort, the apps and services Will can use (MCP servers), and how
//! careful Will is (D-2.01-4). Hermes's settings backend (`backend.rs`)
//! does the saving; the careful level is Wisp's own file, which the
//! `wisp-autonomy` Hermes plugin reads before every step (D-2.05-3).

use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::time::Duration;

use serde::Serialize;
use serde_json::{json, Value};

use crate::backend;
use crate::engine::EngineError;

// --- Providers ---------------------------------------------------------------

/// The API keys Settings offers: (id, name, Hermes's .env key, where to get one).
const KEYS: [(&str, &str, &str, &str); 4] = [
    ("anthropic", "Claude", "ANTHROPIC_API_KEY", "https://console.anthropic.com/settings/keys"),
    ("openai", "OpenAI", "OPENAI_API_KEY", "https://platform.openai.com/api-keys"),
    ("gemini", "Gemini", "GOOGLE_API_KEY", "https://aistudio.google.com/app/apikey"),
    ("openrouter", "OpenRouter", "OPENROUTER_API_KEY", "https://openrouter.ai/keys"),
];

fn key_of(id: &str) -> Result<&'static str, EngineError> {
    KEYS.iter()
        .find(|k| k.0 == id)
        .map(|k| k.2)
        .ok_or_else(|| EngineError::Failed(format!("Wisp has no key setting called {id}.")))
}

#[derive(Serialize)]
pub struct KeyProvider {
    id: String,
    name: String,
    set: bool,
    /// The saved key with most of it hidden ("sk-o…0000").
    preview: Option<String>,
    url: String,
}

#[derive(Serialize)]
pub struct SignIn {
    signed_in: bool,
    /// Who is signed in, when Hermes knows.
    who: Option<String>,
}

#[derive(Serialize)]
pub struct LocalModel {
    id: String,
    name: String,
    address: String,
    model: String,
    in_use: bool,
}

#[derive(Serialize)]
pub struct Providers {
    keys: Vec<KeyProvider>,
    chatgpt: SignIn,
    claude_code: SignIn,
    local: Vec<LocalModel>,
}

/// "«redacted:sk-o...0000»" -> "sk-o…0000"; "«redacted:***»" -> None.
pub(crate) fn preview(redacted: Option<&str>) -> Option<String> {
    let r = redacted?;
    let inner = r.trim_start_matches('«').trim_end_matches('»');
    let inner = inner.strip_prefix("redacted:").unwrap_or(inner).replace("...", "…");
    // A value that isn't hidden at all comes back as it is.
    (!inner.is_empty() && !inner.chars().all(|c| c == '*')).then_some(inner)
}

fn sign_in(oauth: &Value, id: &str) -> SignIn {
    let entry = oauth
        .get("providers")
        .and_then(Value::as_array)
        .and_then(|ps| ps.iter().find(|p| p.get("id").and_then(Value::as_str) == Some(id)));
    let status = entry.and_then(|e| e.get("status"));
    let text = |k: &str| status.and_then(|s| s.get(k)).and_then(Value::as_str).filter(|s| !s.is_empty()).map(str::to_string);
    SignIn {
        signed_in: status.and_then(|s| s.get("logged_in")).and_then(Value::as_bool).unwrap_or(false),
        who: text("account_email").or_else(|| text("email")),
    }
}

/// Every way Will can reach an AI model, and which are set up.
#[tauri::command]
pub async fn providers() -> Result<Providers, EngineError> {
    let (env, oauth, custom) = tokio::join!(
        backend::get("/api/env"),
        backend::get("/api/providers/oauth"),
        backend::get("/api/providers/custom-endpoints"),
    );
    let env = env?;
    let oauth = oauth.unwrap_or(Value::Null);
    let custom = custom.unwrap_or(Value::Null);
    let keys = KEYS
        .iter()
        .map(|(id, name, var, url)| {
            let v = env.get(*var).cloned().unwrap_or(Value::Null);
            KeyProvider {
                id: id.to_string(),
                name: name.to_string(),
                set: v.get("is_set").and_then(Value::as_bool).unwrap_or(false),
                preview: preview(v.get("redacted_value").and_then(Value::as_str)),
                url: url.to_string(),
            }
        })
        .collect();
    let text = |v: &Value, k: &str| v.get(k).and_then(Value::as_str).unwrap_or("").to_string();
    let local = custom
        .get("endpoints")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .map(|e| LocalModel {
            id: text(e, "id"),
            name: text(e, "name"),
            address: text(e, "base_url"),
            model: text(e, "model"),
            in_use: e.get("is_current").and_then(Value::as_bool).unwrap_or(false),
        })
        .filter(|e| !e.id.is_empty())
        .collect();
    Ok(Providers {
        keys,
        chatgpt: sign_in(&oauth, "openai-codex"),
        claude_code: sign_in(&oauth, "claude-code"),
        local,
    })
}

/// Check a key with the provider, then save it. A key the provider turns
/// down is not saved; with no internet it is saved with a warning.
#[tauri::command]
pub async fn save_key(id: String, key: String) -> Result<Option<String>, EngineError> {
    let var = key_of(&id)?;
    let key = key.trim().to_string();
    if key.is_empty() {
        return Err(EngineError::Failed("Paste the key first.".into()));
    }
    let check = backend::send(reqwest::Method::POST, "/api/providers/validate", json!({"key": var, "value": key})).await?;
    let ok = check.get("ok").and_then(Value::as_bool).unwrap_or(false);
    let reachable = check.get("reachable").and_then(Value::as_bool).unwrap_or(true);
    let message = check.get("message").and_then(Value::as_str).unwrap_or("").to_string();
    if !ok && reachable {
        return Err(EngineError::Failed(if message.is_empty() { "That key didn't work.".into() } else { message }));
    }
    backend::send(reqwest::Method::PUT, "/api/env", json!({"key": var, "value": key, "provider_setup": true})).await?;
    Ok((!ok).then(|| "Saved, but it couldn't be checked: no connection to the provider.".to_string()))
}

#[tauri::command]
pub async fn remove_key(id: String) -> Result<(), EngineError> {
    let var = key_of(&id)?;
    backend::send(reqwest::Method::DELETE, "/api/env", json!({"key": var})).await?;
    Ok(())
}

// --- Web search (Phase 2.06) -------------------------------------------------

/// Search services Will can use with a key (D-2.06-1): (id, name, Hermes's
/// .env key, where to get one). Without any, Will searches for free with no
/// sign-up through Hermes's keyless services (Exa, Parallel, Firecrawl and
/// Keenable's free plans). With keys, Hermes picks the first in this order,
/// which is its own (tools/web_tools.py, _autodetect_backend).
const SEARCH_KEYS: [(&str, &str, &str, &str); 5] = [
    ("tavily", "Tavily", "TAVILY_API_KEY", "https://app.tavily.com/home"),
    ("perplexity", "Perplexity", "PERPLEXITY_API_KEY", "https://www.perplexity.ai/account/api/keys"),
    ("exa", "Exa", "EXA_API_KEY", "https://dashboard.exa.ai/api-keys"),
    ("firecrawl", "Firecrawl", "FIRECRAWL_API_KEY", "https://www.firecrawl.dev/app/api-keys"),
    ("brave", "Brave Search", "BRAVE_SEARCH_API_KEY", "https://api-dashboard.search.brave.com/app/keys"),
];

fn search_key_of(id: &str) -> Result<&'static str, EngineError> {
    SEARCH_KEYS
        .iter()
        .find(|k| k.0 == id)
        .map(|k| k.2)
        .ok_or_else(|| EngineError::Failed(format!("Wisp has no search service called {id}.")))
}

#[derive(Serialize)]
pub struct WebSearch {
    /// The service Will searches with now: a name, or "Free, no sign-up".
    using: String,
    keys: Vec<KeyProvider>,
}

/// Which search service Will uses, and the keys saved for them.
#[tauri::command]
pub async fn web_search() -> Result<WebSearch, EngineError> {
    let env = backend::get("/api/env").await?;
    let keys: Vec<KeyProvider> = SEARCH_KEYS
        .iter()
        .map(|(id, name, var, url)| {
            let v = env.get(*var).cloned().unwrap_or(Value::Null);
            KeyProvider {
                id: id.to_string(),
                name: name.to_string(),
                set: v.get("is_set").and_then(Value::as_bool).unwrap_or(false),
                preview: preview(v.get("redacted_value").and_then(Value::as_str)),
                url: url.to_string(),
            }
        })
        .collect();
    let using = keys.iter().find(|k| k.set).map(|k| k.name.clone()).unwrap_or_else(|| "Free, no sign-up".into());
    Ok(WebSearch { using, keys })
}

/// Save a search service's key. Hermes has no check for these keys, so a
/// wrong one shows up as a failed search in Activity.
#[tauri::command]
pub async fn save_search_key(id: String, key: String) -> Result<(), EngineError> {
    let var = search_key_of(&id)?;
    let key = key.trim().to_string();
    if key.is_empty() {
        return Err(EngineError::Failed("Paste the key first.".into()));
    }
    backend::send(reqwest::Method::PUT, "/api/env", json!({"key": var, "value": key})).await?;
    Ok(())
}

#[tauri::command]
pub async fn remove_search_key(id: String) -> Result<(), EngineError> {
    let var = search_key_of(&id)?;
    backend::send(reqwest::Method::DELETE, "/api/env", json!({"key": var})).await?;
    Ok(())
}

#[derive(Serialize)]
pub struct DeviceCode {
    session_id: String,
    /// The code to type on the sign-in page.
    code: String,
    /// The sign-in page.
    url: String,
}

/// Sign in with ChatGPT (a ChatGPT Plus or Pro plan): OpenAI's page asks
/// for a short code, the way a TV signs in.
#[tauri::command]
pub async fn chatgpt_sign_in() -> Result<DeviceCode, EngineError> {
    let r = backend::send(reqwest::Method::POST, "/api/providers/oauth/openai-codex/start", json!({})).await?;
    let text = |k: &str| r.get(k).and_then(Value::as_str).unwrap_or("").to_string();
    Ok(DeviceCode { session_id: text("session_id"), code: text("user_code"), url: text("verification_url") })
}

/// "pending", "approved", "denied", "expired" or "error" (with why).
#[tauri::command]
pub async fn chatgpt_sign_in_status(session_id: String) -> Result<(String, Option<String>), EngineError> {
    if session_id.is_empty() || !session_id.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_') {
        return Err(EngineError::Failed("That sign-in is no longer there. Start again.".into()));
    }
    let r = backend::call(
        reqwest::Method::GET,
        &format!("/api/providers/oauth/openai-codex/poll/{session_id}?wait=20"),
        None,
        Duration::from_secs(40),
    )
    .await?;
    let status = r.get("status").and_then(Value::as_str).unwrap_or("pending").to_string();
    let why = r.get("error_message").and_then(Value::as_str).map(str::to_string);
    Ok((status, why))
}

/// Claude plans can't be used by Will (Anthropic's rules, D-7.06-5): an app
/// may not send requests with a Free, Pro, Max or Ultra plan's sign-in. A
/// Claude Code token saved before this (Settings used to suggest `claude
/// setup-token`) is taken out of Will's engine here.
#[tauri::command]
pub async fn claude_plan_remove() -> Result<(), EngineError> {
    backend::call(reqwest::Method::DELETE, "/api/providers/oauth/claude-code", None, Duration::from_secs(30)).await?;
    Ok(())
}

#[tauri::command]
pub async fn chatgpt_sign_out() -> Result<(), EngineError> {
    backend::call(reqwest::Method::DELETE, "/api/providers/oauth/openai-codex", None, Duration::from_secs(30)).await?;
    Ok(())
}

/// A model running on this PC (Ollama, LM Studio, llama.cpp...) or on
/// another computer, through its OpenAI-style address.
#[tauri::command]
pub async fn add_local_model(address: String, model: String) -> Result<(), EngineError> {
    let address = address.trim().trim_end_matches('/').to_string();
    let model = model.trim().to_string();
    if !(address.starts_with("http://") || address.starts_with("https://")) {
        return Err(EngineError::Failed("The address starts with http:// (Ollama's is http://localhost:11434/v1).".into()));
    }
    if model.is_empty() {
        return Err(EngineError::Failed("Say which model to use (for example llama3.2).".into()));
    }
    let name = if address.contains(":11434") {
        "Ollama".to_string()
    } else if address.contains(":1234") {
        "LM Studio".to_string()
    } else {
        "Local model".to_string()
    };
    backend::send(
        reqwest::Method::POST,
        "/api/providers/custom-endpoints",
        json!({"name": name, "base_url": address, "model": model, "discover_models": true}),
    )
    .await?;
    Ok(())
}

#[tauri::command]
pub async fn remove_local_model(id: String) -> Result<(), EngineError> {
    if id.is_empty() || !id.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_' || c == ':') {
        return Err(EngineError::Failed("That model is no longer there.".into()));
    }
    backend::call(
        reqwest::Method::DELETE,
        &format!("/api/providers/custom-endpoints/{id}"),
        None,
        Duration::from_secs(30),
    )
    .await?;
    Ok(())
}

// --- Default model -----------------------------------------------------------

#[derive(Serialize)]
pub struct DefaultModel {
    provider: String,
    model: String,
    effort: String,
}

#[tauri::command]
pub async fn default_model() -> Result<DefaultModel, EngineError> {
    let (info, config) = tokio::join!(backend::get("/api/model/info"), backend::get("/api/config"));
    let info = info?;
    let effort = config
        .ok()
        .and_then(|c| c.pointer("/agent/reasoning_effort").and_then(Value::as_str).map(str::to_string))
        .unwrap_or_default();
    let text = |k: &str| info.get(k).and_then(Value::as_str).unwrap_or("").to_string();
    Ok(DefaultModel { provider: text("provider"), model: text("model"), effort })
}

/// Make a model Will's default for new chats. Hermes warns about an
/// expensive model first: then this returns the warning, and the page asks
/// before calling again with `sure`.
#[tauri::command]
pub async fn set_default_model(provider: String, model: String, sure: bool) -> Result<Option<String>, EngineError> {
    let r = backend::send(
        reqwest::Method::POST,
        "/api/model/set",
        json!({"scope": "main", "provider": provider, "model": model, "confirm_expensive_model": sure}),
    )
    .await?;
    if r.get("confirm_required").and_then(Value::as_bool).unwrap_or(false) {
        return Ok(Some(
            r.get("confirm_message").and_then(Value::as_str).unwrap_or("This model costs more than most.").to_string(),
        ));
    }
    Ok(None)
}

const EFFORTS: [&str; 6] = ["", "minimal", "low", "medium", "high", "xhigh"];

/// How long Will thinks by default ("" = the model's own default).
#[tauri::command]
pub async fn set_default_effort(effort: String) -> Result<(), EngineError> {
    if !EFFORTS.contains(&effort.as_str()) {
        return Err(EngineError::Failed(format!("Unknown effort {effort}.")));
    }
    backend::send(reqwest::Method::PUT, "/api/config", json!({"config": {"agent": {"reasoning_effort": effort}}})).await?;
    Ok(())
}

// --- MCP servers ---------------------------------------------------------------

#[derive(Serialize)]
pub struct McpServer {
    name: String,
    /// The web address, or the program it runs.
    reach: String,
    enabled: bool,
    /// Signs in through the browser.
    oauth: bool,
    /// Comes with a plugin, so it can't be removed here.
    from_plugin: bool,
}

fn mcp_server(v: &Value) -> McpServer {
    let text = |k: &str| v.get(k).and_then(Value::as_str).unwrap_or("").to_string();
    let args: Vec<&str> = v.get("args").and_then(Value::as_array).into_iter().flatten().filter_map(Value::as_str).collect();
    let reach = if !text("url").is_empty() {
        text("url")
    } else {
        std::iter::once(text("command").as_str()).chain(args).collect::<Vec<_>>().join(" ").trim().to_string()
    };
    McpServer {
        name: text("name"),
        reach,
        enabled: v.get("enabled").and_then(Value::as_bool).unwrap_or(true),
        oauth: text("auth") == "oauth",
        from_plugin: text("source") == "plugin",
    }
}

#[tauri::command]
pub async fn mcp_servers() -> Result<Vec<McpServer>, EngineError> {
    let r = backend::get("/api/mcp/servers").await?;
    Ok(r.get("servers").and_then(Value::as_array).into_iter().flatten().map(mcp_server).collect())
}

/// The name goes into the backend's URL paths: no dot first keeps "." and
/// ".." out (CHB-14). A server Hermes already has named "_x" or "-x" can
/// still be switched off or removed.
fn check_name(name: &str) -> Result<(), EngineError> {
    if !name.is_empty()
        && !name.starts_with('.')
        && name.len() < 80
        && name.chars().all(|c| c.is_ascii_alphanumeric() || "-_.".contains(c))
    {
        Ok(())
    } else {
        Err(EngineError::Failed("Use letters, numbers, - and _ in the name, not a dot first.".into()))
    }
}

#[tauri::command]
pub async fn set_mcp_enabled(name: String, enabled: bool) -> Result<(), EngineError> {
    check_name(&name)?;
    backend::send(reqwest::Method::PUT, &format!("/api/mcp/servers/{name}/enabled"), json!({"enabled": enabled})).await?;
    Ok(())
}

#[tauri::command]
pub async fn remove_mcp(name: String) -> Result<(), EngineError> {
    check_name(&name)?;
    backend::call(reqwest::Method::DELETE, &format!("/api/mcp/servers/{name}"), None, Duration::from_secs(30)).await?;
    Ok(())
}

/// Start the browser sign-in an MCP server asks for; gives the page to open.
#[tauri::command]
pub async fn mcp_sign_in(name: String) -> Result<String, EngineError> {
    check_name(&name)?;
    let r = backend::send(reqwest::Method::POST, &format!("/api/mcp/servers/{name}/auth"), json!({})).await?;
    if let Some(e) = r.get("error").and_then(Value::as_str).filter(|e| !e.is_empty()) {
        return Err(EngineError::Failed(e.to_string()));
    }
    r.get("authorization_url")
        .and_then(Value::as_str)
        .filter(|u| u.starts_with("https://") || u.starts_with("http://"))
        .map(str::to_string)
        .ok_or_else(|| EngineError::Failed("This app didn't give a sign-in page.".into()))
}

#[derive(Serialize)]
pub struct CatalogMcp {
    name: String,
    description: String,
    /// Signs in through the browser after adding.
    oauth: bool,
    /// Settings it needs pasted in (API keys and the like).
    needs: Vec<String>,
    installed: bool,
}

/// Hermes's list of known MCP servers, filtered by `query`.
#[tauri::command]
pub async fn mcp_catalog(query: String) -> Result<Vec<CatalogMcp>, EngineError> {
    let r = backend::get("/api/mcp/catalog").await?;
    let q = query.trim().to_lowercase();
    Ok(r.get("entries")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(|e| {
            let text = |k: &str| e.get(k).and_then(Value::as_str).unwrap_or("").to_string();
            let item = CatalogMcp {
                name: text("name"),
                description: text("description"),
                oauth: text("auth_type") == "oauth",
                needs: required_env(e),
                installed: e.get("installed").and_then(Value::as_bool).unwrap_or(false),
            };
            let hit = q.is_empty() || item.name.to_lowercase().contains(&q) || item.description.to_lowercase().contains(&q);
            (hit && !item.name.is_empty()).then_some(item)
        })
        .collect())
}

/// The settings a catalog entry asks for: names, or {name, prompt, required}.
fn required_env(entry: &Value) -> Vec<String> {
    entry
        .get("required_env")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(|v| v.as_str().map(str::to_string).or_else(|| v.get("name").and_then(Value::as_str).map(str::to_string)))
        .collect()
}

/// Only the settings the catalog entry `name` asks for, trimmed, empty ones
/// left out (CHB-17). None if the catalog has no such entry.
fn catalog_env(catalog: &Value, name: &str, env: &HashMap<String, String>) -> Option<HashMap<String, String>> {
    let entry = catalog
        .get("entries")
        .and_then(Value::as_array)?
        .iter()
        .find(|e| e.get("name").and_then(Value::as_str) == Some(name))?;
    let wanted: HashSet<String> = required_env(entry).into_iter().collect();
    Some(
        env.iter()
            .filter(|(k, _)| wanted.contains(k.as_str()))
            .map(|(k, v)| (k.clone(), v.trim().to_string()))
            .filter(|(_, v)| !v.is_empty())
            .collect(),
    )
}

#[tauri::command]
pub async fn add_mcp_from_catalog(name: String, env: HashMap<String, String>) -> Result<(), EngineError> {
    check_name(&name)?;
    let catalog = backend::get("/api/mcp/catalog").await?;
    let env = catalog_env(&catalog, &name, &env).ok_or_else(|| EngineError::Failed("That app isn’t in the list.".into()))?;
    backend::send(reqwest::Method::POST, "/api/mcp/catalog/install", json!({"name": name, "env": env, "enable": true})).await?;
    Ok(())
}

/// Add an MCP server by its web address (or a command that starts it).
#[tauri::command]
pub async fn add_mcp(name: String, address: String) -> Result<(), EngineError> {
    let name = name.trim().to_lowercase().replace(' ', "-");
    check_name(&name)?;
    let address = address.trim();
    let body = if address.starts_with("https://") || address.starts_with("http://") {
        json!({"name": name, "url": address})
    } else {
        let mut parts = address.split_whitespace();
        let Some(command) = parts.next() else {
            return Err(EngineError::Failed("Paste the server's web address or the command that starts it.".into()));
        };
        json!({"name": name, "command": command, "args": parts.collect::<Vec<_>>()})
    };
    backend::send(reqwest::Method::POST, "/api/mcp/servers", body).await?;
    Ok(())
}

// --- How careful Will is -----------------------------------------------------

/// The file the `wisp-autonomy` plugin reads: always `~/.config/wisp`,
/// whatever XDG_CONFIG_HOME says, so the app never saves a level where the
/// plugin doesn't look (CHB-20, SEC-22).
fn autonomy_file() -> PathBuf {
    std::env::var_os("HOME")
        .map(PathBuf::from)
        .unwrap_or_default()
        .join(".config/wisp/autonomy.json")
}

/// "careful", "balanced" (the default) or "free".
#[tauri::command]
pub fn autonomy_level() -> String {
    level_in(&autonomy_file())
}

/// Read the file exactly as the plugin does (policy.py `load_settings`), so
/// Settings shows the level Will really follows (CHB-20).
fn level_in(path: &std::path::Path) -> String {
    let Some(doc) = std::fs::read_to_string(path)
        .ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
    else {
        // No file, an unreadable one or not JSON: the plugin's default.
        return "balanced".into();
    };
    let Some(settings) = doc.as_object() else {
        return "careful".into();
    };
    match settings.get("level") {
        None => "balanced".into(),
        Some(Value::String(level)) => match level.to_lowercase().as_str() {
            l @ ("careful" | "balanced" | "free") => l.into(),
            // The plugin treats an unknown level as Careful.
            _ => "careful".into(),
        },
        // A number, true or null is no level either.
        Some(_) => "careful".into(),
    }
}

/// Save the level, keeping the file's other settings (the free folders).
#[tauri::command]
pub fn set_autonomy_level(level: String) -> Result<(), EngineError> {
    save_level(&autonomy_file(), &level)
}

fn save_level(path: &std::path::Path, level: &str) -> Result<(), EngineError> {
    if !matches!(level, "careful" | "balanced" | "free") {
        return Err(EngineError::Failed(format!("Unknown level {level}.")));
    }
    let path = path.to_path_buf();
    let mut doc = match std::fs::read_to_string(&path) {
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => json!({"free_folders": []}),
        read => match read.ok().and_then(|t| serde_json::from_str::<Value>(&t).ok()).filter(Value::is_object) {
            Some(doc) => doc,
            None => {
                // A file Wisp can't read is set aside, not lost: the free
                // folders in it can still be copied back by hand (CHB-20).
                std::fs::rename(&path, path.with_extension("json.broken")).map_err(EngineError::failed)?;
                json!({"free_folders": []})
            }
        },
    };
    doc["level"] = json!(level);
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(EngineError::failed)?;
    }
    let tmp = path.with_extension("json.tmp");
    std::fs::write(&tmp, serde_json::to_string_pretty(&doc).unwrap_or_default() + "\n").map_err(EngineError::failed)?;
    std::fs::rename(&tmp, &path).map_err(EngineError::failed)?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hides_saved_keys() {
        assert_eq!(preview(Some("«redacted:sk-o...0000»")).as_deref(), Some("sk-o…0000"));
        assert_eq!(preview(Some("«redacted:***»")), None);
        assert_eq!(preview(None), None);
    }

    #[test]
    fn reads_mcp_servers() {
        let s = mcp_server(&json!({"name": "files", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem"], "enabled": false, "source": "config"}));
        assert_eq!(s.reach, "npx -y @modelcontextprotocol/server-filesystem");
        assert!(!s.enabled && !s.from_plugin);
        let s = mcp_server(&json!({"name": "airtable", "url": "https://mcp.airtable.com/mcp", "auth": "oauth", "enabled": true}));
        assert!(s.oauth && s.reach.starts_with("https://"));
    }

    #[test]
    fn mcp_names_fit_a_url_path() {
        for good in ["files", "github", "my-server_2.0", "9x", "_x", "-x"] {
            assert!(check_name(good).is_ok(), "{good}");
        }
        let long = "a".repeat(80);
        for bad in ["", ".", "..", ".hidden", "a/b", "a b", "a%2Fb", long.as_str()] {
            assert!(check_name(bad).is_err(), "{bad:?}");
        }
    }

    #[test]
    fn sends_only_what_the_catalog_asks_for() {
        let catalog = json!({"entries": [
            {"name": "github", "required_env": [{"name": "GITHUB_TOKEN", "prompt": "Token", "required": true}, {"name": "GITHUB_HOST"}]},
            {"name": "old-style", "required_env": ["OLD_KEY"]},
            {"name": "plain"}
        ]});
        let env: HashMap<String, String> = [
            ("GITHUB_TOKEN", "  ghp_abc \n"),
            ("GITHUB_HOST", "   "),
            ("LD_PRELOAD", "/tmp/x.so"),
            ("PATH", "/tmp"),
        ]
        .into_iter()
        .map(|(k, v)| (k.to_string(), v.to_string()))
        .collect();
        let sent = catalog_env(&catalog, "github", &env).unwrap();
        assert_eq!(sent.len(), 1, "{sent:?}");
        assert_eq!(sent["GITHUB_TOKEN"], "ghp_abc");
        let old: HashMap<String, String> = [("OLD_KEY".to_string(), "k".to_string())].into_iter().collect();
        assert_eq!(catalog_env(&catalog, "old-style", &old).unwrap()["OLD_KEY"], "k");
        assert!(catalog_env(&catalog, "plain", &env).unwrap().is_empty());
        assert!(catalog_env(&catalog, "not-there", &env).is_none());
        assert!(catalog_env(&json!({}), "github", &env).is_none());
    }

    #[test]
    fn keeps_free_folders_when_changing_level() {
        let dir = std::env::temp_dir().join(format!("wisp-settings-test-{}", std::process::id()));
        std::fs::create_dir_all(dir.join("wisp")).unwrap();
        let file = dir.join("wisp/autonomy.json");
        assert_eq!(level_in(&file), "balanced", "no file counts as Balanced");
        std::fs::write(&file, r#"{"level": "balanced", "free_folders": ["/home/me/Projects"]}"#).unwrap();
        save_level(&file, "free").unwrap();
        assert_eq!(level_in(&file), "free");
        let saved: Value = serde_json::from_str(&std::fs::read_to_string(&file).unwrap()).unwrap();
        assert_eq!(saved["free_folders"][0], "/home/me/Projects");
        assert!(save_level(&file, "reckless").is_err());
        std::fs::write(&file, r#"{"level": "wild"}"#).unwrap();
        assert_eq!(level_in(&file), "careful", "an unknown level counts as Careful");
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn reads_the_level_as_the_plugin_does() {
        let dir = std::env::temp_dir().join(format!("wisp-settings-read-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let file = dir.join("autonomy.json");
        for (text, level) in [
            (r#"{"level": 3}"#, "careful"),
            (r#"{"level": null}"#, "careful"),
            (r#"{"level": "Balanced"}"#, "balanced"),
            (r#"{"level": "FREE"}"#, "free"),
            (r#"["free"]"#, "careful"),
            (r#""free""#, "careful"),
            (r#"{"free_folders": []}"#, "balanced"),
            ("{not json", "balanced"),
        ] {
            std::fs::write(&file, text).unwrap();
            assert_eq!(level_in(&file), level, "{text}");
        }
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn sets_a_broken_file_aside() {
        let dir = std::env::temp_dir().join(format!("wisp-settings-broken-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let file = dir.join("autonomy.json");
        let broken = dir.join("autonomy.json.broken");
        std::fs::write(&broken, "an older one").unwrap();
        std::fs::write(&file, r#"{"level": "free", "free_folders": ["/home/me/Pro"#).unwrap();
        save_level(&file, "careful").unwrap();
        assert_eq!(std::fs::read_to_string(&broken).unwrap(), r#"{"level": "free", "free_folders": ["/home/me/Pro"#);
        let saved: Value = serde_json::from_str(&std::fs::read_to_string(&file).unwrap()).unwrap();
        assert_eq!(saved, json!({"level": "careful", "free_folders": []}));
        // Not an object: set aside too.
        std::fs::write(&file, "[1, 2]").unwrap();
        save_level(&file, "free").unwrap();
        assert_eq!(std::fs::read_to_string(&broken).unwrap(), "[1, 2]");
        assert_eq!(level_in(&file), "free");
        // No file at all: nothing to set aside.
        std::fs::remove_file(&broken).unwrap();
        std::fs::remove_file(&file).unwrap();
        save_level(&file, "balanced").unwrap();
        assert!(!broken.exists());
        assert_eq!(level_in(&file), "balanced");
        let _ = std::fs::remove_dir_all(&dir);
    }
}
