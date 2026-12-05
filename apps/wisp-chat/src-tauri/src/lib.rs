//! Wisp chat-view (Phase 3.01): one clean chat with Will.
//!
//! The window is the web UI in `../src`; this side talks to Will's engine
//! (`engine.rs`), records voice messages (`voice.rs`) and looks at the files
//! the user attaches.

mod engine;
mod voice;

use serde::Serialize;

#[derive(Serialize)]
struct Attachment {
    path: String,
    name: String,
    /// "folder", "image" or "file"
    kind: &'static str,
}

const IMAGE_EXTENSIONS: [&str; 6] = ["png", "jpg", "jpeg", "gif", "webp", "bmp"];

/// What each dropped or picked path is, for the chips over the composer.
#[tauri::command]
fn describe_paths(paths: Vec<String>) -> Vec<Attachment> {
    paths
        .into_iter()
        .filter_map(|path| {
            let p = std::path::Path::new(&path);
            let meta = std::fs::metadata(p).ok()?;
            let name = p.file_name()?.to_string_lossy().to_string();
            let ext = p.extension().map(|e| e.to_string_lossy().to_ascii_lowercase()).unwrap_or_default();
            let kind = if meta.is_dir() {
                "folder"
            } else if IMAGE_EXTENSIONS.contains(&ext.as_str()) {
                "image"
            } else {
                "file"
            };
            Some(Attachment { path, name, kind })
        })
        .collect()
}

/// The chat to open: `wisp-chat --chat <id>` opens an earlier chat,
/// plain `wisp-chat` starts a new one.
#[tauri::command]
fn initial_chat() -> Option<String> {
    let args: Vec<String> = std::env::args().collect();
    args.iter()
        .position(|a| a == "--chat")
        .and_then(|i| args.get(i + 1).cloned())
        .or_else(|| args.iter().find_map(|a| a.strip_prefix("--chat=").map(str::to_string)))
}

/// A fresh chat id. Hermes keeps each chat under this id, so every Wisp
/// surface can find it later (linked chats, Phase 3.02).
#[tauri::command]
fn new_chat_id() -> String {
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap_or_default();
    format!("wisp-{}-{:06x}", now.as_secs(), now.subsec_nanos() & 0xff_ffff)
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .invoke_handler(tauri::generate_handler![
            describe_paths,
            initial_chat,
            new_chat_id,
            engine::engine_status,
            engine::send_message,
            engine::answer_approval,
            engine::stop_run,
            engine::chat_title,
            engine::load_chat,
            engine::image_preview,
            engine::model_options,
            voice::voice_start,
            voice::voice_stop,
            voice::voice_cancel,
        ])
        .run(tauri::generate_context!())
        .expect("error while running Wisp chat");
}
