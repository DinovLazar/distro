//! Phone chat (Phase 4.04): talk to Will from an app on your phone. Hermes
//! Agent's gateway does the talking (D-4.01-2); this sets it up through the
//! settings backend (`backend.rs`, Hermes's `/api/messaging/*`).
//!
//! Telegram and WhatsApp get a guided QR setup, the others a short form
//! (D-4.04-2). Telegram offers both ways: the quick QR, where Hermes's
//! setup service (Nous Research) makes the bot, or a bot you make yourself
//! with BotFather and paste in (D-4.04-3).

use std::collections::HashMap;

use serde::Serialize;
use serde_json::{json, Value};

use crate::backend;
use crate::engine::EngineError;

/// The apps on the page, in order, and the fields each one's form shows.
const APPS: [(&str, &[&str]); 5] = [
    ("telegram", &["TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_USERS"]),
    ("whatsapp", &[]),
    ("signal", &["SIGNAL_HTTP_URL", "SIGNAL_ACCOUNT", "SIGNAL_ALLOWED_USERS"]),
    ("discord", &["DISCORD_BOT_TOKEN", "DISCORD_ALLOWED_USERS"]),
    ("slack", &["SLACK_BOT_TOKEN", "SLACK_APP_TOKEN", "SLACK_ALLOWED_USERS"]),
];

fn fields_of(id: &str) -> &'static [&'static str] {
    APPS.iter().find(|(a, _)| *a == id).map(|(_, f)| *f).unwrap_or(&[])
}

fn check_app(id: &str) -> Result<(), EngineError> {
    if APPS.iter().any(|(a, _)| *a == id) {
        Ok(())
    } else {
        Err(EngineError::Failed(format!("Wisp doesn't set up {id}.")))
    }
}

#[derive(Serialize)]
pub struct Field {
    key: String,
    label: String,
    help: String,
    secret: bool,
    required: bool,
    /// A value is saved already.
    set: bool,
    /// The saved value, with secrets hidden ("123…abc").
    preview: Option<String>,
    /// Where to get it.
    url: Option<String>,
}

#[derive(Serialize)]
pub struct PhoneApp {
    id: String,
    name: String,
    /// "on", "connecting", "problem", "off" or "not-set-up".
    state: &'static str,
    /// What went wrong, in Hermes's words.
    problem: Option<String>,
    fields: Vec<Field>,
}

fn text(v: &Value, k: &str) -> String {
    v.get(k).and_then(Value::as_str).unwrap_or("").to_string()
}

pub(crate) fn state_of(p: &Value) -> &'static str {
    let flag = |k: &str| p.get(k).and_then(Value::as_bool).unwrap_or(false);
    if !flag("configured") {
        return "not-set-up";
    }
    if !flag("enabled") {
        return "off";
    }
    match p.get("state").and_then(Value::as_str).unwrap_or("") {
        "connected" | "shared" => "on",
        "error" | "failed" | "fatal" => "problem",
        _ if p.get("error_message").is_some_and(|e| !e.is_null()) => "problem",
        _ => "connecting",
    }
}

pub(crate) fn app(p: &Value) -> PhoneApp {
    let id = text(p, "id");
    let wanted = fields_of(&id);
    let vars = p.get("env_vars").and_then(Value::as_array).cloned().unwrap_or_default();
    let fields = wanted
        .iter()
        .filter_map(|key| vars.iter().find(|v| v.get("key").and_then(Value::as_str) == Some(key)))
        .map(|v| {
            // Hermes hides saved values as "«redacted:2841...6496»".
            let preview = v
                .get("redacted_value")
                .or_else(|| v.get("value"))
                .and_then(Value::as_str)
                .filter(|s| !s.is_empty())
                .and_then(|s| crate::settings::preview(Some(s)));
            Field {
                key: text(v, "key"),
                label: text(v, "prompt"),
                help: text(v, "description"),
                secret: v.get("is_password").and_then(Value::as_bool).unwrap_or(false),
                required: v.get("required").and_then(Value::as_bool).unwrap_or(false),
                set: v.get("is_set").and_then(Value::as_bool).unwrap_or(false),
                preview,
                url: v.get("url").and_then(Value::as_str).filter(|u| !u.is_empty()).map(str::to_string),
            }
        })
        .collect();
    let state = state_of(p);
    PhoneApp {
        name: text(p, "name"),
        problem: (state == "problem").then(|| text(p, "error_message")).filter(|m| !m.is_empty()),
        state,
        fields,
        id,
    }
}

/// The phone apps Wisp sets up, and where each one stands.
#[tauri::command]
pub async fn phone_apps() -> Result<Vec<PhoneApp>, EngineError> {
    let data = backend::get("/api/messaging/platforms").await?;
    let all = data.get("platforms").and_then(Value::as_array).cloned().unwrap_or_default();
    Ok(APPS
        .iter()
        .filter_map(|(id, _)| all.iter().find(|p| p.get("id").and_then(Value::as_str) == Some(id)))
        .map(app)
        .collect())
}

/// Save a change to one app; if the running engine could not take it live,
/// restart the engine so it does, once Will is free: a restart in the middle
/// of a task would cut it off (CHB-07). Some(note) when the change waits for
/// Will: it is saved, so that is not a failure.
async fn update(id: &str, body: Value) -> Result<Option<String>, EngineError> {
    let answer = backend::send(reqwest::Method::PUT, &format!("/api/messaging/platforms/{id}"), body).await?;
    if answer.get("hot_served").and_then(Value::as_bool).unwrap_or(false) {
        return Ok(None);
    }
    backend::restart_when_free().await
}

/// Turn an app that is set up on or off.
#[tauri::command]
pub async fn phone_set_enabled(id: String, enabled: bool) -> Result<Option<String>, EngineError> {
    check_app(&id)?;
    update(&id, json!({"enabled": enabled})).await
}

/// Save an app's form and turn it on. Empty fields keep what was saved.
#[tauri::command]
pub async fn phone_save(id: String, values: HashMap<String, String>) -> Result<Option<String>, EngineError> {
    check_app(&id)?;
    let allowed = fields_of(&id);
    let env: HashMap<&String, String> = values
        .iter()
        .filter(|(k, v)| allowed.contains(&k.as_str()) && !v.trim().is_empty())
        .map(|(k, v)| (k, v.trim().to_string()))
        .collect();
    update(&id, json!({"enabled": true, "env": env})).await
}

/// Turn an app off and forget what was saved for it.
#[tauri::command]
pub async fn phone_forget(id: String) -> Result<Option<String>, EngineError> {
    check_app(&id)?;
    let mut clear: Vec<&str> = fields_of(&id).to_vec();
    if id == "whatsapp" {
        clear = vec!["WHATSAPP_ALLOWED_USERS"];
    }
    update(&id, json!({"enabled": false, "clear_env": clear})).await
}

#[cfg(test)]
impl QuickStart {
    pub(crate) fn pairing_id_len(&self) -> usize {
        self.pairing_id.len()
    }
}

#[cfg(test)]
impl WhatsAppState {
    pub(crate) fn has_qr(&self) -> bool {
        self.qr_svg.is_some()
    }
    pub(crate) fn status(&self) -> &str {
        &self.status
    }
    pub(crate) fn pairing_id(&self) -> &str {
        &self.pairing_id
    }
}

// --- Telegram, quick setup ---------------------------------------------------

#[derive(Serialize)]
pub struct QuickStart {
    pairing_id: String,
    /// Opens the setup in Telegram on this PC.
    link: String,
    /// The same link as a QR code for the phone.
    qr_svg: Option<String>,
    expires_at: String,
}

/// Start Telegram's quick setup: Hermes's setup service makes a bot for
/// Will once you open the link (or scan the code) and press Start.
#[tauri::command]
pub async fn telegram_quick_start() -> Result<QuickStart, EngineError> {
    let r = backend::send(
        reqwest::Method::POST,
        "/api/messaging/telegram/onboarding/start",
        json!({"bot_name": "Will (Wisp)"}),
    )
    .await?;
    let link = text(&r, "deep_link");
    let qr = r.get("qr_payload").and_then(Value::as_str).filter(|q| !q.is_empty()).unwrap_or(&link);
    Ok(QuickStart {
        pairing_id: text(&r, "pairing_id"),
        qr_svg: backend::qr_svg(qr),
        link: link.clone(),
        expires_at: text(&r, "expires_at"),
    })
}

#[derive(Serialize)]
pub struct QuickState {
    /// "waiting" or "ready".
    status: String,
    bot_username: Option<String>,
    /// Your Telegram account, the one that pressed Start.
    owner_user_id: Option<String>,
}

fn check_pairing(id: &str) -> Result<(), EngineError> {
    if !id.is_empty() && id.len() < 128 && id.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_') {
        Ok(())
    } else {
        Err(EngineError::Failed("That setup is no longer there. Start again.".into()))
    }
}

#[tauri::command]
pub async fn telegram_quick_poll(pairing_id: String) -> Result<QuickState, EngineError> {
    check_pairing(&pairing_id)?;
    let r = backend::get(&format!("/api/messaging/telegram/onboarding/{pairing_id}")).await?;
    let opt = |k: &str| r.get(k).and_then(|v| v.as_str().map(str::to_string).or_else(|| v.as_i64().map(|n| n.to_string())));
    Ok(QuickState {
        status: text(&r, "status"),
        bot_username: opt("bot_username"),
        owner_user_id: opt("owner_user_id"),
    })
}

/// Save the new bot. Only you (the account that made it) may talk to Will.
#[tauri::command]
pub async fn telegram_quick_finish(pairing_id: String, owner_user_id: String) -> Result<Option<String>, EngineError> {
    check_pairing(&pairing_id)?;
    let answer = backend::send(
        reqwest::Method::POST,
        &format!("/api/messaging/telegram/onboarding/{pairing_id}/apply"),
        json!({"allowed_user_ids": [owner_user_id]}),
    )
    .await?;
    backend::settle_restart(&answer).await
}

// --- WhatsApp ----------------------------------------------------------------

#[derive(Serialize)]
pub struct WhatsAppState {
    pairing_id: String,
    /// "installing" (first time: the WhatsApp bridge), "starting", "waiting"
    /// (scan the code), "connected", "error" or "expired".
    status: String,
    qr_svg: Option<String>,
    account_name: Option<String>,
    account_phone: Option<String>,
    pub(crate) problem: Option<String>,
}

fn whatsapp_state(r: &Value) -> WhatsAppState {
    let opt = |k: &str| r.get(k).and_then(Value::as_str).filter(|s| !s.is_empty()).map(str::to_string);
    WhatsAppState {
        pairing_id: text(r, "pairing_id"),
        status: text(r, "status"),
        qr_svg: opt("qr_payload").and_then(|q| backend::qr_svg(&q)),
        account_name: opt("account_name"),
        account_phone: opt("account_phone"),
        problem: opt("error"),
    }
}

fn whatsapp_mode(mode: &str) -> Result<&'static str, EngineError> {
    match mode {
        "self-chat" => Ok("self-chat"),
        "bot" => Ok("bot"),
        _ => Err(EngineError::Failed("Pick how Will uses WhatsApp.".into())),
    }
}

/// Link Will to WhatsApp as a linked device: "self-chat" = your own number
/// (talk to Will in "Message yourself"), "bot" = a number of Will's own.
/// The first time, Hermes downloads its WhatsApp bridge (about a minute).
#[tauri::command]
pub async fn whatsapp_start(mode: String, again: bool) -> Result<WhatsAppState, EngineError> {
    let mode = whatsapp_mode(&mode)?;
    let r = backend::send(
        reqwest::Method::POST,
        "/api/messaging/whatsapp/onboarding/start",
        json!({"mode": mode, "allowed_users": "", "reset_session": again}),
    )
    .await?;
    Ok(whatsapp_state(&r))
}

#[tauri::command]
pub async fn whatsapp_poll(pairing_id: String) -> Result<WhatsAppState, EngineError> {
    check_pairing(&pairing_id)?;
    let r = backend::get(&format!("/api/messaging/whatsapp/onboarding/{pairing_id}")).await?;
    Ok(whatsapp_state(&r))
}

#[tauri::command]
pub async fn whatsapp_finish(pairing_id: String, mode: String) -> Result<Option<String>, EngineError> {
    check_pairing(&pairing_id)?;
    let mode = whatsapp_mode(&mode)?;
    let answer = backend::send(
        reqwest::Method::POST,
        &format!("/api/messaging/whatsapp/onboarding/{pairing_id}/apply"),
        json!({"mode": mode}),
    )
    .await?;
    backend::settle_restart(&answer).await
}

/// Stop a QR setup that is still waiting.
#[tauri::command]
pub async fn phone_cancel_setup(app: String, pairing_id: String) -> Result<(), EngineError> {
    check_pairing(&pairing_id)?;
    let path = match app.as_str() {
        "telegram" => format!("/api/messaging/telegram/onboarding/{pairing_id}"),
        "whatsapp" => format!("/api/messaging/whatsapp/onboarding/{pairing_id}"),
        _ => return Ok(()),
    };
    backend::call(reqwest::Method::DELETE, &path, None, std::time::Duration::from_secs(20)).await?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_hermes_platform_cards() {
        // Trimmed from `GET /api/messaging/platforms` (Hermes 0.23.6, cloud test).
        let p = json!({"id": "telegram", "name": "Telegram", "enabled": false, "configured": false, "state": "disabled",
            "error_message": null, "env_vars": [
              {"key": "TELEGRAM_BOT_TOKEN", "required": true, "is_set": false, "redacted_value": null, "value": null,
               "description": "Complete Telegram bot token created by @BotFather", "prompt": "Telegram bot token",
               "url": "https://t.me/BotFather", "is_password": true, "advanced": false},
              {"key": "TELEGRAM_ALLOWED_USERS", "required": false, "is_set": false, "redacted_value": null, "value": "",
               "description": "Optional comma-separated numeric Telegram user IDs", "prompt": "Allowed Telegram user IDs (comma-separated)",
               "url": "https://t.me/userinfobot", "is_password": false, "advanced": false},
              {"key": "TELEGRAM_WEBHOOK_SECRET", "required": false, "is_set": false, "prompt": "Webhook secret", "is_password": true}
            ]});
        let a = app(&p);
        assert_eq!(a.state, "not-set-up");
        assert_eq!(a.fields.len(), 2, "the webhook secret is left out");
        assert!(a.fields[0].secret && a.fields[0].required);
        assert_eq!(a.fields[1].preview, None);
    }

    #[test]
    fn maps_states() {
        let s = |v: Value| state_of(&v);
        assert_eq!(s(json!({"configured": true, "enabled": false})), "off");
        assert_eq!(s(json!({"configured": true, "enabled": true, "state": "connected"})), "on");
        assert_eq!(s(json!({"configured": true, "enabled": true, "state": "retrying"})), "connecting");
        assert_eq!(s(json!({"configured": true, "enabled": true, "state": "error", "error_message": "bad token"})), "problem");
    }

    #[test]
    fn refuses_odd_pairing_ids_and_apps() {
        assert!(check_pairing("abc-123_X").is_ok());
        assert!(check_pairing("../x").is_err());
        assert!(check_app("irc").is_err());
    }
}
