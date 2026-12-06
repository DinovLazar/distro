//! Send to agent (D-5.01-5). On Wisp the prompt goes to Will in a new chat
//! in the background, the same way as a prompt from the Super bar, so it
//! gets a taskbar dot: the Wisp GNOME Shell extension's `Ask` method on the
//! D-Bus object the Wisp app already uses (D-3.02-3). Anywhere else, or if
//! the extension isn't running, the prompt is copied to the clipboard to
//! paste into any AI chat.

use serde::Serialize;
use tauri::AppHandle;
use tauri_plugin_clipboard_manager::ClipboardExt;
use zbus::Connection;

use crate::error::{Result, StoreError};
use crate::platform;

const DEST: &str = "org.gnome.Shell";
const PATH: &str = "/io/github/dinovlazar/Wisp/Chats";
const IFACE: &str = "io.github.dinovlazar.Wisp.Chats";

#[derive(Serialize, PartialEq, Debug)]
#[serde(rename_all = "kebab-case")]
pub enum Sent {
    /// Will got it in a new background chat.
    ToWill,
    /// Copied to the clipboard.
    Copied,
}

async fn ask_will(prompt: &str) -> bool {
    let Ok(conn) = Connection::session().await else { return false };
    let Ok(reply) = conn.call_method(Some(DEST), PATH, Some(IFACE), "Ask", &(prompt,)).await else { return false };
    reply.body().deserialize::<bool>().unwrap_or(false)
}

/// The prompt for each kind of thing (the product spec's wording for apps).
pub fn prompt(kind: &str, name: &str, id: &str) -> String {
    match kind {
        "skill" => format!("Add the skill \"{name}\" ({id}) from the skills hub, then tell me in two lines what it does."),
        "plugin" => format!("Install the plugin \"{name}\" ({id}) from Hermes's plugin catalog and turn it on."),
        "extension" => format!("Install the GNOME Shell extension \"{name}\" ({id}) from extensions.gnome.org."),
        _ => format!("install and download {name}"),
    }
}

#[tauri::command]
pub async fn send_to_agent(app: AppHandle, kind: String, name: String, id: String) -> Result<Sent> {
    let text = prompt(&kind, &name, &id);
    if platform::get().await.wisp && ask_will(&text).await {
        return Ok(Sent::ToWill);
    }
    app.clipboard().write_text(text).map_err(|e| StoreError::Failed(format!("Couldn't copy the prompt ({e}).")))?;
    Ok(Sent::Copied)
}

#[cfg(test)]
mod tests {
    #[test]
    fn prompts() {
        assert_eq!(super::prompt("app", "GIMP", "org.gimp.GIMP"), "install and download GIMP");
        assert!(super::prompt("skill", "pdf", "official/pdf").contains("official/pdf"));
    }
}
