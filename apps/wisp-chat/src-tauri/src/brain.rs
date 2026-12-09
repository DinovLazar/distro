//! More of Will's settings from Hermes (D-4.04-9): a backup model, helpers
//! and pictures, all through Hermes's settings backend (`backend.rs`).
//!
//! - Backup model: Hermes's `fallback_providers`. When Will's model fails
//!   (no credit, down, rate limited) Hermes answers that turn with the
//!   backup and goes back to the main model on the next one. One backup,
//!   or none.
//! - Helpers: Hermes's `delegation` settings for the helpers Will starts
//!   with `delegate_task`: their model and effort (empty = the same as
//!   Will's), how many run at once and how many steps each may take. Their
//!   steps go through Wisp's safety rules like Will's own; Hermes's
//!   `subagent_auto_approve` stays off.
//! - Pictures: Hermes's `image_gen` tool. Pick who makes them (OpenAI with
//!   its key, ChatGPT sign-in, OpenRouter for Gemini's Nano Banana and
//!   others, or FAL), a key when one is needed, and the model. Off puts
//!   `image_gen` on `agent.disabled_toolsets`, so Will doesn't have the
//!   tool at all; the key and choices stay.

use serde::Serialize;
use serde_json::{json, Value};

use crate::backend;
use crate::engine::EngineError;

// --- Backup model and helpers ------------------------------------------------

#[derive(Serialize, Default, PartialEq, Debug)]
pub struct Route {
    provider: String,
    model: String,
}

#[derive(Serialize, Default, PartialEq, Debug)]
pub struct Helpers {
    /// Empty: the same as Will's.
    provider: String,
    model: String,
    effort: String,
    at_once: u64,
    steps: u64,
}

#[derive(Serialize, Default, PartialEq, Debug)]
pub struct Brain {
    backup: Option<Route>,
    helpers: Helpers,
    /// Hermes keeps more than one backup; this page shows the first.
    more_backups: bool,
}

fn text(v: &Value, k: &str) -> String {
    v.get(k).and_then(Value::as_str).unwrap_or("").trim().to_string()
}

fn brain_of(config: &Value) -> Brain {
    let chain = config.get("fallback_providers").and_then(Value::as_array).cloned().unwrap_or_default();
    let backup = chain
        .first()
        .map(|e| Route { provider: text(e, "provider"), model: text(e, "model") })
        .filter(|r| !r.provider.is_empty() && !r.model.is_empty());
    let d = config.get("delegation").cloned().unwrap_or(Value::Null);
    let num = |k: &str, default: u64| d.get(k).and_then(Value::as_u64).filter(|n| *n > 0).unwrap_or(default);
    Brain {
        more_backups: chain.len() > 1,
        backup,
        helpers: Helpers {
            provider: text(&d, "provider"),
            model: text(&d, "model"),
            effort: text(&d, "reasoning_effort"),
            at_once: num("max_concurrent_children", 10),
            steps: num("max_iterations", 250),
        },
    }
}

#[tauri::command]
pub async fn brain() -> Result<Brain, EngineError> {
    Ok(brain_of(&backend::get("/api/config").await?))
}

/// One backup model, or none (empty provider or model).
#[tauri::command]
pub async fn set_backup_model(provider: String, model: String) -> Result<(), EngineError> {
    let (provider, model) = (provider.trim().to_string(), model.trim().to_string());
    let chain = if provider.is_empty() || model.is_empty() {
        json!([])
    } else {
        json!([{"provider": provider, "model": model}])
    };
    backend::send(reqwest::Method::PUT, "/api/config", json!({"config": {"fallback_providers": chain}})).await?;
    Ok(())
}

const HELPER_EFFORTS: [&str; 6] = ["", "minimal", "low", "medium", "high", "xhigh"];

fn helpers_body(provider: &str, model: &str, effort: &str, at_once: u64, steps: u64) -> Result<Value, EngineError> {
    if !HELPER_EFFORTS.contains(&effort) {
        return Err(EngineError::Failed(format!("Unknown effort {effort}.")));
    }
    if !(1..=10).contains(&at_once) {
        return Err(EngineError::Failed("Helpers at once is 1 to 10.".into()));
    }
    if !(10..=1000).contains(&steps) {
        return Err(EngineError::Failed("Steps for each helper is 10 to 1,000.".into()));
    }
    // A model without its provider would be read with Will's provider.
    let (provider, model) = if provider.trim().is_empty() || model.trim().is_empty() {
        ("", "")
    } else {
        (provider.trim(), model.trim())
    };
    Ok(json!({"config": {"delegation": {
        "provider": provider,
        "model": model,
        "reasoning_effort": effort,
        "max_concurrent_children": at_once,
        "max_iterations": steps,
    }}}))
}

#[tauri::command]
pub async fn set_helpers(provider: String, model: String, effort: String, at_once: u64, steps: u64) -> Result<(), EngineError> {
    let body = helpers_body(&provider, &model, &effort, at_once, steps)?;
    backend::send(reqwest::Method::PUT, "/api/config", body).await?;
    Ok(())
}

// --- Pictures -------------------------------------------------------------------

/// Who can make pictures for Will, in the order the page shows them:
/// (Wisp's id, Hermes's provider row name, what the page says).
const PICTURE_MAKERS: [(&str, &str, &str); 4] = [
    ("chatgpt", "OpenAI (Codex auth)", "GPT Image with your ChatGPT sign-in, no key needed"),
    ("openai", "OpenAI", "GPT Image with an OpenAI API key"),
    ("openrouter", "OpenRouter (image)", "Gemini’s Nano Banana, GPT Image, FLUX and more, with an OpenRouter key"),
    ("fal", "FAL.ai", "Nano Banana Pro, GPT Image, FLUX and more, with a FAL key"),
];

/// Hermes's provider row name for one of Wisp's picture makers.
fn maker(id: &str) -> Result<&'static str, EngineError> {
    PICTURE_MAKERS
        .iter()
        .find(|(m, _, _)| *m == id)
        .map(|(_, row, _)| *row)
        .ok_or_else(|| EngineError::Failed(format!("Wisp doesn't know the picture maker {id}.")))
}

#[derive(Serialize, PartialEq, Debug)]
pub struct PictureMaker {
    id: String,
    name: String,
    about: String,
    /// "ready", "needs_keys" or "needs_auth" (ChatGPT: sign in under AI providers).
    status: String,
    /// The key it needs, if any.
    key: Option<String>,
    key_url: Option<String>,
    key_set: bool,
    active: bool,
}

#[derive(Serialize, PartialEq, Debug)]
pub struct Pictures {
    on: bool,
    makers: Vec<PictureMaker>,
    /// The model Hermes uses now, if a maker is picked.
    model: Option<String>,
}

fn pictures_of(config: &Value, settings: &Value) -> Pictures {
    let rows = config.get("providers").and_then(Value::as_array).cloned().unwrap_or_default();
    let makers = PICTURE_MAKERS
        .iter()
        .filter_map(|(id, row_name, about)| {
            let row = rows.iter().find(|r| r.get("name").and_then(Value::as_str) == Some(row_name))?;
            let env = row.get("env_vars").and_then(Value::as_array).and_then(|e| e.first());
            let name = match *id {
                "chatgpt" => "ChatGPT sign-in",
                "openai" => "OpenAI",
                "openrouter" => "OpenRouter",
                _ => "FAL",
            };
            Some(PictureMaker {
                id: id.to_string(),
                name: name.into(),
                about: about.to_string(),
                status: text(row, "status"),
                key: env.map(|e| text(e, "key")).filter(|k| !k.is_empty()),
                key_url: env.map(|e| text(e, "url")).filter(|u| !u.is_empty()),
                key_set: env.and_then(|e| e.get("is_set")).and_then(Value::as_bool).unwrap_or(false),
                active: row.get("is_active").and_then(Value::as_bool).unwrap_or(false),
            })
        })
        .collect::<Vec<_>>();
    let off = disabled_toolsets(settings).iter().any(|t| t == "image_gen");
    let picked = makers.iter().any(|m| m.active);
    Pictures {
        on: picked && !off,
        model: settings.pointer("/image_gen/model").and_then(Value::as_str).filter(|m| !m.is_empty()).map(str::to_string),
        makers,
    }
}

/// `agent.disabled_toolsets`, which Hermes reads as a list or as a string
/// holding one ("['memory']").
fn disabled_toolsets(settings: &Value) -> Vec<String> {
    match settings.pointer("/agent/disabled_toolsets") {
        Some(Value::Array(a)) => a.iter().filter_map(Value::as_str).map(str::to_string).collect(),
        Some(Value::String(s)) => s
            .trim_matches(|c| c == '[' || c == ']')
            .split(',')
            .map(|t| t.trim().trim_matches(|c| c == '\'' || c == '"').to_string())
            .filter(|t| !t.is_empty())
            .collect(),
        _ => Vec::new(),
    }
}

async fn set_pictures_off(off: bool) -> Result<(), EngineError> {
    let settings = backend::get("/api/config").await?;
    let mut list = disabled_toolsets(&settings);
    list.retain(|t| t != "image_gen");
    if off {
        list.push("image_gen".into());
    }
    backend::send(reqwest::Method::PUT, "/api/config", json!({"config": {"agent": {"disabled_toolsets": list}}})).await?;
    Ok(())
}

#[tauri::command]
pub async fn pictures() -> Result<Pictures, EngineError> {
    let (config, settings) = tokio::join!(
        backend::get("/api/tools/toolsets/image_gen/config"),
        backend::get("/api/config")
    );
    Ok(pictures_of(&config?, &settings?))
}

#[derive(Serialize)]
pub struct PictureModel {
    id: String,
    name: String,
}

#[derive(Serialize)]
pub struct PictureModels {
    models: Vec<PictureModel>,
    default: Option<String>,
}

#[tauri::command]
pub async fn picture_models(maker_id: String) -> Result<PictureModels, EngineError> {
    let row = maker(&maker_id)?;
    let path = format!("/api/tools/toolsets/image_gen/models?provider={}", urlencode(row));
    let data = backend::get(&path).await?;
    let models = data
        .get("models")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(|m| {
            let id = text(m, "id");
            let name = [text(m, "display"), text(m, "name")].into_iter().find(|n| !n.is_empty()).unwrap_or_else(|| id.clone());
            (!id.is_empty()).then_some(PictureModel { id, name })
        })
        .collect();
    Ok(PictureModels { models, default: data.get("default").and_then(Value::as_str).map(str::to_string) })
}

fn urlencode(s: &str) -> String {
    s.bytes()
        .map(|b| match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => (b as char).to_string(),
            _ => format!("%{b:02X}"),
        })
        .collect()
}

/// Use a picture maker: save its key first when one is given, then pick it
/// (and a model, when given) and turn pictures on.
#[tauri::command]
pub async fn use_picture_maker(maker_id: String, key: Option<String>, model: Option<String>) -> Result<(), EngineError> {
    let row = maker(&maker_id)?;
    if let Some(key) = key.map(|k| k.trim().to_string()).filter(|k| !k.is_empty()) {
        let config = backend::get("/api/tools/toolsets/image_gen/config").await?;
        let pictures = pictures_of(&config, &Value::Null);
        let env = pictures
            .makers
            .iter()
            .find(|m| m.id == maker_id)
            .and_then(|m| m.key.clone())
            .ok_or_else(|| EngineError::Failed("This one doesn't take a key.".into()))?;
        backend::send(reqwest::Method::PUT, "/api/tools/toolsets/image_gen/env", json!({"env": {env: key}})).await?;
    }
    backend::send(reqwest::Method::PUT, "/api/tools/toolsets/image_gen/provider", json!({"provider": row})).await?;
    if let Some(model) = model.map(|m| m.trim().to_string()).filter(|m| !m.is_empty()) {
        backend::send(reqwest::Method::PUT, "/api/tools/toolsets/image_gen/model", json!({"provider": row, "model": model}))
            .await?;
    }
    set_pictures_off(false).await
}

/// Turn pictures off or back on, keeping the maker, key and model.
#[tauri::command]
pub async fn set_pictures_on(on: bool) -> Result<(), EngineError> {
    set_pictures_off(!on).await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_the_backup_and_helpers() {
        let b = brain_of(&json!({
            "fallback_providers": [{"provider": "openrouter", "model": "anthropic/claude-sonnet-4"}, {"provider": "x", "model": "y"}],
            "delegation": {"provider": "", "model": "", "reasoning_effort": "low", "max_concurrent_children": 3, "max_iterations": 0}
        }));
        assert_eq!(b.backup, Some(Route { provider: "openrouter".into(), model: "anthropic/claude-sonnet-4".into() }));
        assert!(b.more_backups);
        assert_eq!(b.helpers, Helpers { provider: "".into(), model: "".into(), effort: "low".into(), at_once: 3, steps: 250 });
        let none = brain_of(&json!({}));
        assert_eq!(none.backup, None);
        assert_eq!(none.helpers.at_once, 10);
    }

    #[test]
    fn helpers_are_checked_and_a_model_never_goes_without_its_provider() {
        assert!(helpers_body("", "", "turbo", 3, 100).is_err());
        assert!(helpers_body("", "", "", 0, 100).is_err());
        assert!(helpers_body("", "", "", 11, 100).is_err());
        assert!(helpers_body("", "", "", 3, 5).is_err());
        let half = helpers_body("", "gpt-5", "", 3, 100).unwrap();
        assert_eq!(half.pointer("/config/delegation/model"), Some(&json!("")));
        let full = helpers_body("openrouter", "google/gemini-3-flash", "low", 5, 100).unwrap();
        assert_eq!(full.pointer("/config/delegation/provider"), Some(&json!("openrouter")));
        assert_eq!(full.pointer("/config/delegation/max_concurrent_children"), Some(&json!(5)));
    }

    #[test]
    fn reads_the_picture_makers_and_off() {
        let config = json!({"providers": [
            {"name": "FAL.ai", "status": "ready", "is_active": true, "env_vars": [{"key": "FAL_KEY", "url": "https://fal.ai/dashboard/keys", "is_set": true}]},
            {"name": "OpenAI (Codex auth)", "status": "needs_auth", "is_active": false, "env_vars": []},
            {"name": "Krea", "status": "needs_keys", "is_active": false, "env_vars": []}
        ]});
        let p = pictures_of(&config, &json!({"image_gen": {"model": "fal-ai/nano-banana-pro"}}));
        assert!(p.on);
        assert_eq!(p.model.as_deref(), Some("fal-ai/nano-banana-pro"));
        assert_eq!(p.makers.iter().map(|m| m.id.as_str()).collect::<Vec<_>>(), ["chatgpt", "fal"]);
        assert_eq!(p.makers[1].key.as_deref(), Some("FAL_KEY"));
        let off = pictures_of(&config, &json!({"agent": {"disabled_toolsets": "['image_gen']"}}));
        assert!(!off.on);
    }

    #[test]
    fn a_provider_name_goes_into_the_query_safely() {
        assert_eq!(urlencode("OpenAI (Codex auth)"), "OpenAI%20%28Codex%20auth%29");
    }
}
