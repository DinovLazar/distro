//! Wisp's themes (D-7.04-7): Wisp Paper, Wisp Night, Forest and Dusk.
//!
//! The choice is one small file shared by the Wisp app, Wisp Store and the
//! Wisp shell extension (the Super bar, the chat widget and Will's
//! questions): `~/.config/wisp/appearance.json`, `{"theme": "follow"}` by
//! default. "follow" means Wisp Paper while GNOME's Settings > Appearance is
//! Light and Wisp Night while it is Dark; GNOME's choice is read through the
//! desktop portal's `color-scheme`. The window gets the theme as
//! `data-wisp-theme` on `<html>` (none for Paper), and a `wisp-appearance`
//! event whenever the file or GNOME's style changes.
//!
//! This file is the same in apps/wisp-chat and apps/wisp-store
//! (tests/test_wisp_themes.py checks that the two copies match).

use std::path::PathBuf;
use std::time::{Duration, SystemTime};

use serde::Serialize;
use tauri::{AppHandle, Emitter, Runtime};

/// The themes, in the order the picker shows them. "follow" is not a theme
/// but the default choice.
pub const THEMES: [&str; 4] = ["paper", "night", "forest", "dusk"];
const FOLLOW: &str = "follow";
const EVENT: &str = "wisp-appearance";

#[derive(Serialize, Clone, Debug, PartialEq)]
pub struct Appearance {
    /// What the user picked: "follow" or one of THEMES.
    pub setting: String,
    /// The theme to show now: one of THEMES.
    pub theme: String,
    /// Whether GNOME is set to Dark.
    pub system_dark: bool,
}

fn config_path() -> PathBuf {
    let config = std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default().join(".config"));
    config.join("wisp").join("appearance.json")
}

/// The choice in a file's text: anything unreadable or unknown is "follow".
pub fn parse_setting(text: &str) -> String {
    serde_json::from_str::<serde_json::Value>(text)
        .ok()
        .and_then(|v| v.get("theme").and_then(|t| t.as_str()).map(str::to_string))
        .filter(|t| t == FOLLOW || THEMES.contains(&t.as_str()))
        .unwrap_or_else(|| FOLLOW.to_string())
}

/// The theme to show for a choice and GNOME's style.
pub fn resolve(setting: &str, system_dark: bool) -> String {
    if THEMES.contains(&setting) {
        setting.to_string()
    } else if system_dark {
        "night".to_string()
    } else {
        "paper".to_string()
    }
}

fn read_setting() -> String {
    std::fs::read_to_string(config_path()).map(|t| parse_setting(&t)).unwrap_or_else(|_| FOLLOW.to_string())
}

fn modified() -> Option<SystemTime> {
    std::fs::metadata(config_path()).and_then(|m| m.modified()).ok()
}

const PORTAL: &str = "org.freedesktop.portal.Desktop";
const PORTAL_PATH: &str = "/org/freedesktop/portal/desktop";
const SETTINGS: &str = "org.freedesktop.portal.Settings";

/// The portal's colour-scheme value: 1 is "prefer dark".
fn is_dark(value: &zbus::zvariant::Value<'_>) -> bool {
    match value {
        zbus::zvariant::Value::U32(n) => *n == 1,
        zbus::zvariant::Value::Value(inner) => is_dark(inner),
        _ => false,
    }
}

/// Whether GNOME is set to Dark. False without the portal.
async fn system_dark(conn: &zbus::Connection) -> bool {
    let args = ("org.freedesktop.appearance", "color-scheme");
    for method in ["ReadOne", "Read"] {
        if let Ok(reply) = conn.call_method(Some(PORTAL), PORTAL_PATH, Some(SETTINGS), method, &args).await {
            if let Ok(value) = reply.body().deserialize::<zbus::zvariant::OwnedValue>() {
                return is_dark(&value);
            }
        }
    }
    false
}

async fn current() -> Appearance {
    let setting = read_setting();
    let system_dark = match zbus::Connection::session().await {
        Ok(conn) => system_dark(&conn).await,
        Err(_) => false,
    };
    Appearance { theme: resolve(&setting, system_dark), setting, system_dark }
}

#[tauri::command]
pub async fn appearance_get() -> Appearance {
    current().await
}

/// Save the choice ("follow" or a theme) for every Wisp window and the
/// shell. The watcher in each app tells its windows.
#[tauri::command]
pub async fn appearance_set(setting: String) -> Result<Appearance, String> {
    if setting != FOLLOW && !THEMES.contains(&setting.as_str()) {
        return Err(format!("unknown theme {setting}"));
    }
    let path = config_path();
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    }
    // Write next to it and rename, so the shell never reads half a file.
    let tmp = path.with_extension("json.tmp");
    let text = serde_json::json!({ "theme": setting }).to_string() + "\n";
    std::fs::write(&tmp, text).map_err(|e| e.to_string())?;
    std::fs::rename(&tmp, &path).map_err(|e| e.to_string())?;
    Ok(current().await)
}

/// Tell the windows when the choice or GNOME's style changes: the portal
/// signals the style, and the file is looked at every 2 seconds (cheap: one
/// stat).
pub fn watch<R: Runtime>(app: AppHandle<R>) {
    tauri::async_runtime::spawn(async move {
        let mut last = current().await;
        let mut stamp = modified();
        let conn = zbus::Connection::session().await.ok();
        let mut changes = match &conn {
            Some(conn) => match zbus::Proxy::new(conn, PORTAL, PORTAL_PATH, SETTINGS).await {
                Ok(proxy) => proxy.receive_signal("SettingChanged").await.ok(),
                Err(_) => None,
            },
            None => None,
        };
        loop {
            let tick = tokio::time::sleep(Duration::from_secs(2));
            tokio::pin!(tick);
            match changes.as_mut() {
                Some(stream) => {
                    use futures_util::StreamExt;
                    tokio::select! {
                        _ = &mut tick => {}
                        _ = stream.next() => {}
                    }
                }
                None => tick.await,
            }
            let now_stamp = modified();
            let setting = if now_stamp != stamp { read_setting() } else { last.setting.clone() };
            stamp = now_stamp;
            let system_dark = match &conn {
                Some(conn) => system_dark(conn).await,
                None => false,
            };
            let next = Appearance { theme: resolve(&setting, system_dark), setting, system_dark };
            if next != last {
                let _ = app.emit(EVENT, next.clone());
                last = next;
            }
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn follow_is_the_default() {
        assert_eq!(parse_setting(""), "follow");
        assert_eq!(parse_setting("not json"), "follow");
        assert_eq!(parse_setting("{\"theme\": \"neon\"}"), "follow");
        assert_eq!(parse_setting("{\"theme\": 3}"), "follow");
    }

    #[test]
    fn a_picked_theme_is_read() {
        for t in THEMES {
            assert_eq!(parse_setting(&format!("{{\"theme\": \"{t}\"}}")), t);
        }
    }

    #[test]
    fn follow_takes_gnomes_style() {
        assert_eq!(resolve("follow", false), "paper");
        assert_eq!(resolve("follow", true), "night");
    }

    #[test]
    fn a_picked_theme_ignores_gnomes_style() {
        assert_eq!(resolve("forest", true), "forest");
        assert_eq!(resolve("dusk", false), "dusk");
    }

    #[test]
    fn portal_values() {
        use zbus::zvariant::Value;
        assert!(is_dark(&Value::U32(1)));
        assert!(!is_dark(&Value::U32(0)));
        assert!(!is_dark(&Value::U32(2)));
        assert!(is_dark(&Value::Value(Box::new(Value::U32(1)))));
    }
}
