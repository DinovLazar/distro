//! Phone chat (Phase 4.04): talk to Will from an app on your phone. Hermes
//! Agent's gateway does the talking (D-4.01-2); this sets it up through the
//! settings backend (`backend.rs`, Hermes's `/api/messaging/*`).
//!
//! Telegram and WhatsApp get a guided QR setup, the others a short form
//! (D-4.04-2). Telegram offers both ways: the quick QR, where Hermes's
//! setup service (Nous Research) makes the bot, or a bot you make yourself
//! with BotFather and paste in (D-4.04-3).
//!
//! Every app needs at least one person on its allow list before it can be
//! turned on, and Hermes refuses everyone else (D-4.04-8, SEC-15;
//! `wisp-engine-setup` writes GATEWAY_ALLOW_ALL_USERS=false and
//! `unauthorized_dm_behavior: ignore`).

use std::collections::HashMap;

use serde::Serialize;
use serde_json::{json, Value};

use crate::backend;
use crate::engine::EngineError;

/// The apps on the page, in order, and the fields each one's form shows.
const APPS: [(&str, &[&str]); 5] = [
    ("telegram", &["TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_USERS"]),
    ("whatsapp", &["WHATSAPP_ALLOWED_USERS"]),
    ("signal", &["SIGNAL_HTTP_URL", "SIGNAL_ACCOUNT", "SIGNAL_ALLOWED_USERS"]),
    ("discord", &["DISCORD_BOT_TOKEN", "DISCORD_ALLOWED_USERS"]),
    ("slack", &["SLACK_BOT_TOKEN", "SLACK_APP_TOKEN", "SLACK_ALLOWED_USERS"]),
];

/// Who may talk to Will on each app (D-4.04-8). Hermes calls these lists
/// optional; Wisp won't turn an app on without one.
const ALLOW_KEYS: [(&str, &str); 5] = [
    ("telegram", "TELEGRAM_ALLOWED_USERS"),
    ("whatsapp", "WHATSAPP_ALLOWED_USERS"),
    ("signal", "SIGNAL_ALLOWED_USERS"),
    ("discord", "DISCORD_ALLOWED_USERS"),
    ("slack", "SLACK_ALLOWED_USERS"),
];

const NO_LIST: &str = "Add who may talk to Will first.";

fn fields_of(id: &str) -> &'static [&'static str] {
    APPS.iter().find(|(a, _)| *a == id).map(|(_, f)| *f).unwrap_or(&[])
}

fn allow_key(id: &str) -> Option<&'static str> {
    ALLOW_KEYS.iter().find(|(a, _)| *a == id).map(|(_, k)| *k)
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
    /// Set up, but nobody may talk to Will yet, so it can't be turned on
    /// (D-4.04-8).
    needs_allow_list: bool,
    /// WhatsApp only: "self-chat" or "bot"; None when not known.
    mode: Option<String>,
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

/// The app has someone on its allow list (D-4.04-8). A "*" lets everyone
/// in to Hermes, so a list with one doesn't count.
pub(crate) fn has_allow_list(card: &Value) -> bool {
    let id = text(card, "id");
    let Some(key) = allow_key(&id) else { return false };
    let row = card
        .get("env_vars")
        .and_then(Value::as_array)
        .and_then(|vars| vars.iter().find(|v| v.get("key").and_then(Value::as_str) == Some(key)));
    if row.and_then(|v| v.get("value")).and_then(Value::as_str).is_some_and(|v| v.contains('*')) {
        return false;
    }
    let set = row.and_then(|v| v.get("is_set")).and_then(Value::as_bool).unwrap_or(false);
    set || (id == "whatsapp"
        && card.pointer("/whatsapp_setup/allowed_users_set").and_then(Value::as_bool).unwrap_or(false))
}

pub(crate) fn app(p: &Value) -> PhoneApp {
    let id = text(p, "id");
    let wanted = fields_of(&id);
    let allow = allow_key(&id);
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
            let key = text(v, "key");
            // Hermes marks the allow list optional; Wisp needs it (D-4.04-8).
            let required = allow == Some(key.as_str()) || v.get("required").and_then(Value::as_bool).unwrap_or(false);
            Field {
                key,
                label: text(v, "prompt"),
                help: text(v, "description"),
                secret: v.get("is_password").and_then(Value::as_bool).unwrap_or(false),
                required,
                set: v.get("is_set").and_then(Value::as_bool).unwrap_or(false),
                preview,
                url: v.get("url").and_then(Value::as_str).filter(|u| !u.is_empty()).map(str::to_string),
            }
        })
        .collect();
    let state = state_of(p);
    let mode = if id == "whatsapp" {
        p.pointer("/whatsapp_setup/mode").and_then(Value::as_str).filter(|m| !m.is_empty()).map(str::to_string)
    } else {
        None
    };
    PhoneApp {
        name: text(p, "name"),
        problem: (state == "problem").then(|| text(p, "error_message")).filter(|m| !m.is_empty()),
        needs_allow_list: state != "not-set-up" && !has_allow_list(p),
        mode,
        state,
        fields,
        id,
    }
}

fn everyone() -> EngineError {
    EngineError::Failed("Add the people who may talk to Will one by one. “*” (everyone) isn’t allowed.".into())
}

/// An entry as the user typed it, cut short for a message.
fn shown(entry: &str) -> String {
    let mut shown: String = entry.chars().filter(|c| !c.is_control()).take(24).collect();
    if entry.chars().count() > 24 {
        shown.push('…');
    }
    shown
}

/// A phone number as its digits with the country code: spaces, dashes,
/// dots, brackets and the "+" go. None if what is left isn't 6 to 15 digits.
fn phone_digits(entry: &str) -> Option<String> {
    let digits: String = entry.chars().filter(|c| !matches!(c, ' ' | '+' | '-' | '(' | ')' | '.')).collect();
    ((6..=15).contains(&digits.len()) && digits.bytes().all(|b| b.is_ascii_digit())).then_some(digits)
}

fn not_a_number(entry: &str) -> EngineError {
    EngineError::Failed(format!(
        "“{}” isn’t a phone number. Use the country code, like +15557654321.",
        shown(entry)
    ))
}

/// An allow list as Hermes wants it (D-4.04-8): entries split on commas and
/// trimmed, at least one, and never everyone. WhatsApp's are phone numbers,
/// kept as the digits with the country code. Signal's are numbers too, kept
/// with their "+" the way Signal sends them, or Signal's own user IDs.
pub(crate) fn clean_allow_list(app: &str, raw: &str) -> Result<String, EngineError> {
    let mut list = Vec::new();
    for entry in raw.split(',').map(str::trim).filter(|e| !e.is_empty()) {
        // "*" is everyone to Hermes, and it reads a list that starts with
        // "[" as JSON, where "\u002a" is "*" too.
        if entry.chars().any(|c| matches!(c, '*' | '[' | ']' | '"' | '\\')) {
            return Err(everyone());
        }
        if app == "whatsapp" {
            list.push(phone_digits(entry).ok_or_else(|| not_a_number(entry))?);
        } else if app == "signal" && !entry.chars().any(|c| c.is_ascii_alphabetic()) {
            // No letters: a number, however it was typed ("+1 555 765 4321").
            let digits = phone_digits(entry).ok_or_else(|| not_a_number(entry))?;
            list.push(format!("+{digits}"));
        } else if entry.chars().any(|c| c.is_whitespace() || c.is_control()) {
            // Hermes splits the list on commas only, so "123 456" would be
            // one person nobody is.
            return Err(EngineError::Failed(format!(
                "“{}” has a space in it. Separate people with commas.",
                shown(entry)
            )));
        } else {
            list.push(entry.to_string());
        }
    }
    if list.is_empty() {
        return Err(EngineError::Failed(NO_LIST.into()));
    }
    Ok(list.join(","))
}

/// Whether the app has an allow list saved, as Hermes has it now.
async fn saved_allow_list(id: &str) -> Result<bool, EngineError> {
    let data = backend::get("/api/messaging/platforms").await?;
    Ok(data
        .get("platforms")
        .and_then(Value::as_array)
        .and_then(|all| all.iter().find(|p| p.get("id").and_then(Value::as_str) == Some(id)))
        .is_some_and(has_allow_list))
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

/// Turn an app that is set up on or off. On needs someone on its allow list
/// (D-4.04-8); off is never held back.
#[tauri::command]
pub async fn phone_set_enabled(id: String, enabled: bool) -> Result<Option<String>, EngineError> {
    check_app(&id)?;
    if enabled && !saved_allow_list(&id).await? {
        return Err(EngineError::Failed(NO_LIST.into()));
    }
    update(&id, json!({"enabled": enabled})).await
}

/// Save an app's form and turn it on. Empty fields keep what was saved,
/// but there must be an allow list, new or saved (D-4.04-8). WhatsApp's
/// form is only its allow list and leaves it as it is, on or off: it comes
/// on by linking (always a new QR code) or by its switch, never by saving,
/// so a forgotten link can't come back that way (CHB-27).
#[tauri::command]
pub async fn phone_save(id: String, values: HashMap<String, String>) -> Result<Option<String>, EngineError> {
    check_app(&id)?;
    let allowed = fields_of(&id);
    let mut env: HashMap<String, String> = values
        .into_iter()
        .filter(|(k, v)| allowed.contains(&k.as_str()) && !v.trim().is_empty())
        .map(|(k, v)| (k, v.trim().to_string()))
        .collect();
    let key = allow_key(&id).unwrap_or_default();
    let raw = env.get(key).cloned();
    match raw {
        Some(raw) => {
            env.insert(key.to_string(), clean_allow_list(&id, &raw)?);
        }
        None => {
            if !saved_allow_list(&id).await? {
                return Err(EngineError::Failed(NO_LIST.into()));
            }
        }
    }
    let body = if id == "whatsapp" { json!({"env": env}) } else { json!({"enabled": true, "env": env}) };
    update(&id, body).await
}

/// What Forget clears besides the form's fields. WhatsApp's link itself
/// stays on disk: Hermes v0.23.6 has no way to log the linked device out,
/// and a reset from here would start a new QR pairing. Clearing these makes
/// it not set up, so it comes back only by linking again, which always
/// starts afresh (`whatsapp_start`, CHB-27); the page asks you to log the
/// device out on the phone.
const FORGET_TOO: [(&str, &[&str]); 1] = [("whatsapp", &["WHATSAPP_ENABLED", "WHATSAPP_MODE", "WHATSAPP_DM_POLICY"])];

/// People let in by a pairing code: Hermes lets them in next to the allow
/// list, and they outlive a Forget unless they are taken off (SEC-15).
async fn revoke_pairings(id: &str) -> Result<(), EngineError> {
    let data = backend::get("/api/pairing").await?;
    let users: Vec<String> = data
        .get("approved")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter(|a| a.get("platform").and_then(Value::as_str) == Some(id))
        .filter_map(|a| a.get("user_id").and_then(Value::as_str).map(str::to_string))
        .collect();
    for user in users {
        backend::send(reqwest::Method::POST, "/api/pairing/revoke", json!({"platform": id, "user_id": user})).await?;
    }
    Ok(())
}

/// Turn an app off and forget what was saved for it, and who was let in.
#[tauri::command]
pub async fn phone_forget(id: String) -> Result<Option<String>, EngineError> {
    check_app(&id)?;
    let mut clear: Vec<&str> = fields_of(&id).to_vec();
    if let Some((_, more)) = FORGET_TOO.iter().find(|(a, _)| *a == id) {
        clear.extend_from_slice(more);
    }
    revoke_pairings(&id).await?;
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

/// The allow list is this one ID, so a blank or odd one would leave it
/// meaningless (CHB-17). Telegram user IDs are numbers.
fn check_telegram_id(id: &str) -> Result<(), EngineError> {
    if (1..=20).contains(&id.len()) && id.bytes().all(|b| b.is_ascii_digit()) {
        Ok(())
    } else {
        Err(EngineError::Failed("Telegram didn’t send a usable user ID. Start again.".into()))
    }
}

/// Save the new bot. Only you (the account that made it) may talk to Will.
#[tauri::command]
pub async fn telegram_quick_finish(pairing_id: String, owner_user_id: String) -> Result<Option<String>, EngineError> {
    check_pairing(&pairing_id)?;
    check_telegram_id(&owner_user_id)?;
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

/// Hermes's refusals when an old link is still busy, in Wisp's words.
fn whatsapp_refusal(e: EngineError) -> EngineError {
    match e {
        EngineError::Failed(m) if m.contains("bridge is still running") => {
            EngineError::Failed("WhatsApp is still switching off. Wait a minute, then try again.".into())
        }
        EngineError::Failed(m) if m.contains("WhatsApp is in use") => {
            EngineError::Failed("WhatsApp is still in use. Turn it off, wait a minute, then try again.".into())
        }
        e => e,
    }
}

/// Link Will to WhatsApp as a linked device: "self-chat" = your own number
/// (talk to Will in "Message yourself"), "bot" = a number of Will's own that
/// only the numbers in `allowed` may message (D-4.04-8). In self-chat Hermes
/// fills in your own number. The first time, Hermes downloads its WhatsApp
/// bridge (about a minute).
///
/// Every start is a new link (`reset_session`): with an old link on disk
/// Hermes reports "connected" without a QR code, so a forgotten WhatsApp
/// would come back silently (CHB-27). Hermes moves the old link aside and
/// never deletes keys.
#[tauri::command]
pub async fn whatsapp_start(mode: String, allowed: String) -> Result<WhatsAppState, EngineError> {
    let mode = whatsapp_mode(&mode)?;
    let allowed = if mode == "self-chat" {
        String::new()
    } else if !allowed.trim().is_empty() {
        clean_allow_list("whatsapp", &allowed)?
    } else if saved_allow_list("whatsapp").await? {
        // Blank keeps the list that is saved.
        String::new()
    } else {
        return Err(EngineError::Failed("Add the numbers that may message Will first.".into()));
    };
    let r = backend::send(
        reqwest::Method::POST,
        "/api/messaging/whatsapp/onboarding/start",
        json!({"mode": mode, "allowed_users": allowed, "reset_session": true}),
    )
    .await
    .map_err(whatsapp_refusal)?;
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
        assert!(a.fields[1].required, "Wisp needs the allow list Hermes calls optional (D-4.04-8)");
        assert!(!a.needs_allow_list, "not set up yet: nothing to say");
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

    fn message(r: Result<String, EngineError>) -> String {
        match r {
            Err(EngineError::Failed(m)) => m,
            other => panic!("expected a refusal, got {other:?}"),
        }
    }

    #[test]
    fn cleans_allow_lists() {
        assert_eq!(clean_allow_list("telegram", "123, 456").unwrap(), "123,456");
        assert_eq!(clean_allow_list("slack", " U01ABCDEF ,, ").unwrap(), "U01ABCDEF");
        for open in ["*", "1,*", "[\"\\u002a\"]"] {
            assert!(message(clean_allow_list("telegram", open)).contains("one by one"), "{open}");
        }
        // A space is its own mistake, said as such (SEC-15).
        assert_eq!(message(clean_allow_list("telegram", "123 456")), "“123 456” has a space in it. Separate people with commas.");
        assert!(message(clean_allow_list("slack", "a b")).contains("has a space"));
        assert_eq!(message(clean_allow_list("discord", " , ")), NO_LIST);
        // Signal: numbers however typed, kept with their "+"; its user IDs as they are.
        assert_eq!(
            clean_allow_list("signal", "+1 555 765 4321, 44 (7700) 900-123").unwrap(),
            "+15557654321,+447700900123"
        );
        let uuid = "1b0e2c3d-4f5a-6b7c-8d9e-0f1a2b3c4d5e";
        assert_eq!(clean_allow_list("signal", uuid).unwrap(), uuid);
        assert!(message(clean_allow_list("signal", "555 12")).contains("isn’t a phone number"));
        assert!(message(clean_allow_list("signal", "my friend")).contains("has a space"));
        assert_eq!(
            clean_allow_list("whatsapp", "+1 (555) 765-4321, +44 7700 900123").unwrap(),
            "15557654321,447700900123"
        );
        assert_eq!(message(clean_allow_list("whatsapp", "12")), "“12” isn’t a phone number. Use the country code, like +15557654321.");
        for bad in ["abc", "+1 555 765 4321 0000 0", "1555\t7654321"] {
            assert!(message(clean_allow_list("whatsapp", bad)).contains("isn’t a phone number"), "{bad}");
        }
        assert!(message(clean_allow_list("whatsapp", "*")).contains("one by one"));
    }

    #[test]
    fn needs_an_allow_list_to_turn_on() {
        let telegram = |set: bool, value: &str| {
            json!({"id": "telegram", "name": "Telegram", "configured": true, "enabled": false, "env_vars": [
                {"key": "TELEGRAM_BOT_TOKEN", "required": true, "is_set": true, "is_password": true},
                {"key": "TELEGRAM_ALLOWED_USERS", "required": false, "is_set": set, "value": value}]})
        };
        assert!(has_allow_list(&telegram(true, "123")));
        assert!(!app(&telegram(true, "123")).needs_allow_list);
        assert!(!has_allow_list(&telegram(false, "")));
        assert!(app(&telegram(false, "")).needs_allow_list);
        assert!(!has_allow_list(&telegram(true, "123,*")), "everyone is no list");

        // Only whatsapp_setup says so.
        let wa = json!({"id": "whatsapp", "name": "WhatsApp", "configured": true, "enabled": true, "state": "connected",
            "env_vars": [{"key": "WHATSAPP_MODE", "is_set": true}],
            "whatsapp_setup": {"mode": "bot", "allowed_users_set": true, "home_channel_set": false}});
        assert!(has_allow_list(&wa));
        let a = app(&wa);
        assert!(!a.needs_allow_list);
        assert_eq!(a.mode.as_deref(), Some("bot"));

        let unset = json!({"id": "whatsapp", "name": "WhatsApp", "configured": true, "enabled": false,
            "env_vars": [{"key": "WHATSAPP_ALLOWED_USERS", "required": false, "is_set": false, "value": ""}],
            "whatsapp_setup": {"mode": "", "allowed_users_set": false}});
        let a = app(&unset);
        assert!(a.needs_allow_list);
        assert_eq!(a.mode, None);
        assert!(a.fields[0].required);

        let fresh = json!({"id": "whatsapp", "configured": false, "enabled": false, "whatsapp_setup": {"mode": "self-chat"}});
        assert!(!has_allow_list(&fresh));
        let a = app(&fresh);
        assert!(!a.needs_allow_list, "not set up yet: nothing to say");
        assert_eq!(a.mode.as_deref(), Some("self-chat"));
        assert_eq!(app(&json!({"id": "discord", "configured": true, "enabled": false})).mode, None);
    }

    #[test]
    fn checks_telegrams_user_id() {
        assert!(check_telegram_id("123456789").is_ok());
        for bad in ["", "12a", "-5", " 1", "123456789012345678901"] {
            assert!(check_telegram_id(bad).is_err(), "{bad}");
        }
    }

    #[test]
    fn words_for_a_busy_whatsapp() {
        let say = |m: &str| match whatsapp_refusal(EngineError::Failed(m.into())) {
            EngineError::Failed(m) => m,
            _ => unreachable!(),
        };
        assert_eq!(say("The WhatsApp bridge is still running. Stop it before re-pairing."),
                   "WhatsApp is still switching off. Wait a minute, then try again.");
        assert!(say("WhatsApp is in use. Disable WhatsApp and restart the gateway, then try re-pairing again.").starts_with("WhatsApp is still in use."));
        assert_eq!(say("bad mode"), "bad mode");
    }
}
