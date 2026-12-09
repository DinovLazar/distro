//! Linked chats (Phase 3.02): this app and the taskbar dots share chats.
//!
//! The Wisp GNOME Shell extension puts a small D-Bus object on the session
//! bus (see its `link.js`). The app tells it which runs it starts, so they
//! get dots too (D-3.02-2), and which chat each window shows, so an answer
//! on screen counts as seen and a click in the widget can bring the right
//! window forward. Outside GNOME, or without the extension, every call here
//! quietly does nothing.

use std::sync::OnceLock;

use tokio::sync::Mutex;
use zbus::Connection;

const DEST: &str = "org.gnome.Shell";
const PATH: &str = "/io/github/dinovlazar/Wisp/Chats";
const IFACE: &str = "io.github.dinovlazar.Wisp.Chats";

static BUS: OnceLock<Mutex<Option<Connection>>> = OnceLock::new();

async fn bus() -> Option<Connection> {
    let slot = BUS.get_or_init(|| Mutex::new(None));
    let mut slot = slot.lock().await;
    if slot.is_none() {
        *slot = Connection::session().await.ok();
    }
    slot.clone()
}

async fn call<B, R>(method: &str, body: &B) -> Option<R>
where
    B: serde::Serialize + zbus::zvariant::DynamicType,
    R: for<'d> zbus::zvariant::DynamicDeserialize<'d>,
{
    let conn = bus().await?;
    let reply = conn.call_method(Some(DEST), PATH, Some(IFACE), method, body).await.ok()?;
    reply.body().deserialize::<R>().ok()
}

/// A run started here: give it a dot.
#[tauri::command]
pub async fn shell_started(session: String, run: String, title: String) {
    let _: Option<()> = call("Started", &(session, run, title)).await;
}

/// What this window shows ("" for a new chat, or a chat id) and
/// whether it has the keyboard.
#[tauri::command]
pub async fn shell_viewing(view: String, focused: bool) {
    let _: Option<()> = call("Viewing", &(view, std::process::id(), focused)).await;
}

/// The run Will is still on in this chat, if the dots know one.
#[tauri::command]
pub async fn shell_active_run(session: String) -> Option<String> {
    let run: String = call("ActiveRun", &(session,)).await?;
    (!run.is_empty()).then_some(run)
}

/// Bring the window that shows this chat forward. False if none does.
#[tauri::command]
pub async fn shell_focus_chat(session: String) -> bool {
    call("FocusChat", &(session,)).await.unwrap_or(false)
}

/// The switch button (Phase 3.03): ask the shell to grow this window by
/// `side` CSS px on both sides for extended-view's panels (`on`), or to give
/// that room back. `width` is the window's own width in CSS px (0 if
/// unknown), so the shell can turn CSS px into screen px at any display
/// scale (GAP2-07). False without the extension, or before the window is on
/// screen; the app then resizes the window itself.
#[tauri::command]
pub async fn shell_extend(on: bool, side: i32, width: i32) -> bool {
    call("Extend", &(std::process::id(), on, side, width)).await.unwrap_or(false)
}

/// The state of every chat with a dot: [{session, state}], as JSON.
#[tauri::command]
pub async fn shell_states() -> String {
    call("States", &()).await.unwrap_or_else(|| "[]".to_string())
}

/// Skill recording (Phase 4.07): start one; this window steps aside until
/// it stops. "" if one already runs; None without the extension.
pub async fn shell_start_recording() -> Option<String> {
    call("StartRecording", &(std::process::id(),)).await
}

/// {state, id, seconds, steps} as JSON; None without the extension.
pub async fn shell_recording_state() -> Option<String> {
    call("RecordingState", &()).await
}

pub async fn shell_stop_recording() -> bool {
    call("StopRecording", &()).await.unwrap_or(false)
}

/// The desktop tour after setup (D-7.06-8): the shell walks the user
/// through Super, the bar and the dots, and Meet Will opens from the bar.
/// `will` is false when no AI is connected. False without the extension.
#[tauri::command]
pub async fn shell_start_tour(will: bool) -> bool {
    call("StartTour", &(will,)).await.unwrap_or(false)
}

/// Meet Will's practice question (D-7.06-9): an allow/deny popup under the
/// dots, in this chat, that changes nothing. False without the extension.
#[tauri::command]
pub async fn shell_practice(session: String) -> bool {
    call("Practice", &(session,)).await.unwrap_or(false)
}

/// "waiting", "allow", "deny" or "gone" for the practice question.
#[tauri::command]
pub async fn shell_practice_answer(session: String) -> String {
    call("PracticeAnswer", &(session,)).await.unwrap_or_else(|| "gone".to_string())
}
