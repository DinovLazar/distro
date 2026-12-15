//! Wisp chat-view (Phase 3.01): one clean chat with Will.
//!
//! The window is the web UI in `../src`; this side talks to Will's engine
//! (`engine.rs`), records voice messages (`voice.rs`), looks at the files
//! the user attaches and keeps the taskbar dots in step (`link.rs`,
//! linked chats, Phase 3.02) and keeps the list of projects
//! (`projects.rs`, Phase 4.02). The harness pages Crons, Skills and
//! Plugins (Phase 4.03) are `crons.rs`, `skills.rs` and `plugins.rs`; the
//! last two run Hermes's own command line (`hermes.rs`). Settings, Usage,
//! Activity and Phone chat (Phase 4.04) are `settings.rs`, `usage.rs`,
//! `activity.rs` and `phone.rs`; all but Activity go through Hermes's
//! settings backend, `hermes serve`, started when needed (`backend.rs`).
//! Memory (Phase 4.05) is `memory.rs`: the switch through that backend,
//! Will's two notebooks read and changed on disk. Self-building (Phase
//! 4.06) is `selfbuild.rs`: Will's workshop through `wisp-workshop`, his
//! learning loop through the same backend. `safety.rs` says whether Will's
//! safety rules are on and turns them back on (D-4.03-7). `taught.rs` keeps
//! the Undo for the skill Will saves when taught a recording (D-4.07-5).
//! `appearance.rs` picks the theme, shared with Wisp Store and the shell
//! (D-7.04-7).
//! The first-run setup and Meet Will (Phase 7.06) are `onboarding.rs`.

mod activity;
mod appearance;
mod backend;
mod brain;
mod crons;
mod engine;
mod hermes;
mod link;
mod memory;
mod onboarding;
mod phone;
mod plugins;
mod projects;
mod recordings;
mod safety;
mod selfbuild;
mod settings;
mod skills;
mod taught;
mod updates;
mod usage;
mod voice;
mod wake;

#[cfg(test)]
mod harness_tests;
#[cfg(test)]
mod live_tests;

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

#[derive(Serialize, Default)]
struct Launch {
    /// `--chat <id>`: open this chat.
    chat: Option<String>,
    /// `--run <id>`: Will is still on this run in it; follow it live.
    run: Option<String>,
    /// `--all`: open in extended-view, whose left panel lists every chat
    /// (D-3.03-1; "Show all chats" in the taskbar widget).
    list: bool,
    /// `--recording <id>`: a skill recording just stopped; open it on the
    /// Skills page to check (Phase 4.07).
    recording: Option<String>,
    /// `--setup`: Wisp's first-run setup, full screen (Phase 7.06).
    setup: bool,
    /// `--intro`: Meet Will, the introduction chat (D-7.06-6).
    intro: bool,
    /// `--intro-chat <id>`: with `--intro`, the chat id to use, from the
    /// desktop tour, whose dot already shows (D-7.06-8).
    intro_chat: Option<String>,
    /// `--hello <text>`: with `--intro`, the first message, typed in the
    /// Super bar during the tour.
    hello: Option<String>,
}

fn flag_value(args: &[String], name: &str) -> Option<String> {
    let eq = format!("{name}=");
    args.iter()
        .position(|a| a == name)
        .and_then(|i| args.get(i + 1).cloned())
        .or_else(|| args.iter().find_map(|a| a.strip_prefix(&eq).map(str::to_string)))
        .filter(|v| !v.is_empty() && !v.starts_with("--"))
}

/// What to show first. Plain `wisp-chat` starts a new chat; the taskbar
/// widget opens `wisp-chat --chat <id> [--run <id>]` or `wisp-chat --all`.
#[tauri::command]
fn launch() -> Launch {
    let args: Vec<String> = std::env::args().skip(1).collect();
    Launch {
        chat: flag_value(&args, "--chat"),
        run: flag_value(&args, "--run"),
        list: args.iter().any(|a| a == "--all"),
        recording: flag_value(&args, "--recording"),
        setup: args.iter().any(|a| a == "--setup"),
        intro: args.iter().any(|a| a == "--intro"),
        intro_chat: flag_value(&args, "--intro-chat").filter(|v| valid_chat_id(v)),
        hello: flag_value(&args, "--hello").map(|v| v.chars().take(500).collect()),
    }
}

/// A chat id from the shell: letters, digits, `-` and `_` only.
fn valid_chat_id(id: &str) -> bool {
    !id.is_empty() && id.len() <= 80 && id.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_')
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

/// Wisp's own pages: `tauri://localhost` (Wisp is Linux only; the
/// `http://tauri.localhost` other systems use would let any local program
/// on a port serve a page here), and the Vite dev server (`devUrl`) in
/// debug builds only.
fn app_url(url: &tauri::Url) -> bool {
    match (url.scheme(), url.host_str()) {
        ("tauri", Some("localhost")) => true,
        ("http", Some("localhost" | "127.0.0.1")) => cfg!(debug_assertions) && url.port() == Some(1420),
        _ => false,
    }
}

/// The window never leaves Wisp (CHF-01, SEC-10): a form or a stray link in
/// an answer can't turn it into someone else's page. A refused navigation
/// just does nothing; links in answers open in the browser through the
/// opener (WillMessage).
fn stay_in_app<R: tauri::Runtime>() -> tauri::plugin::TauriPlugin<R> {
    tauri::plugin::Builder::new("wisp-stay-in-app")
        .on_navigation(|_webview, url| app_url(url))
        .build()
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(stay_in_app())
        .setup(|app| {
            appearance::watch(app.handle().clone());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            describe_paths,
            appearance::appearance_get,
            appearance::appearance_set,
            launch,
            new_chat_id,
            engine::engine_status,
            engine::send_message,
            engine::answer_approval,
            engine::stop_run,
            engine::chat_title,
            engine::load_chat,
            engine::image_preview,
            engine::model_options,
            engine::run_status,
            engine::follow_run,
            engine::unfollow_runs,
            engine::list_chats,
            engine::rename_chat,
            engine::pin_chat,
            engine::delete_chat,
            engine::undo_last_turn,
            engine::chat_automation,
            engine::chats_by_id,
            projects::list_projects,
            projects::create_project,
            projects::rename_project,
            projects::set_project_notes,
            projects::delete_project,
            projects::move_chat,
            projects::open_project_folder,
            projects::projects_folder,
            projects::will_makes_projects,
            projects::set_will_makes_projects,
            crons::list_jobs,
            crons::create_job,
            crons::job_action,
            crons::job_send_to,
            crons::delete_job,
            crons::job_runs,
            skills::list_skills,
            skills::set_skill_enabled,
            skills::search_skills,
            skills::install_skill,
            skills::remove_skill,
            plugins::list_plugins,
            plugins::set_plugin_enabled,
            plugins::search_plugins,
            plugins::install_plugin,
            plugins::remove_plugin,
            usage::usage,
            usage::plan_limits,
            activity::activity,
            phone::phone_apps,
            phone::phone_set_enabled,
            phone::phone_save,
            phone::phone_forget,
            phone::telegram_quick_start,
            phone::telegram_quick_poll,
            phone::telegram_quick_finish,
            phone::whatsapp_start,
            phone::whatsapp_poll,
            phone::whatsapp_finish,
            phone::phone_cancel_setup,
            settings::providers,
            settings::save_key,
            settings::remove_key,
            settings::web_search,
            settings::save_search_key,
            settings::remove_search_key,
            settings::chatgpt_sign_in,
            settings::chatgpt_sign_in_status,
            settings::chatgpt_sign_out,
            settings::claude_plan_remove,
            settings::add_local_model,
            settings::remove_local_model,
            settings::default_model,
            settings::set_default_model,
            settings::set_default_effort,
            brain::brain,
            brain::set_backup_model,
            brain::set_helpers,
            brain::pictures,
            brain::picture_models,
            brain::use_picture_maker,
            brain::set_pictures_on,
            wake::wake,
            wake::set_wake,
            settings::mcp_servers,
            settings::set_mcp_enabled,
            settings::remove_mcp,
            settings::mcp_sign_in,
            settings::mcp_catalog,
            settings::add_mcp_from_catalog,
            settings::add_mcp,
            settings::autonomy_level,
            settings::set_autonomy_level,
            memory::memory,
            memory::memory_on,
            memory::set_memory,
            memory::add_memory,
            memory::change_memory,
            memory::forget_memory,
            memory::forget_all_memory,
            memory::recent_work,
            memory::open_recent_work,
            recordings::recording_start,
            recordings::recording_state,
            recordings::recording_stop,
            recordings::list_recordings,
            recordings::get_recording,
            recordings::transcribe_recording,
            recordings::rename_recording,
            recordings::set_step_left_out,
            recordings::delete_recording,
            recordings::teach_recording,
            recordings::recording_taught,
            taught::prepare_skill_undo,
            taught::bind_skill_undo,
            taught::taught_skill,
            taught::undo_taught_skill,
            taught::open_taught_skill,
            selfbuild::self_building,
            selfbuild::set_self_building,
            selfbuild::set_learning,
            selfbuild::undo_build,
            selfbuild::open_workshop,
            safety::safety_status,
            safety::fix_safety_rules,
            updates::wisp_build,
            updates::go_back_preview,
            updates::go_back,
            updates::restart_now,
            link::shell_started,
            link::shell_viewing,
            link::shell_active_run,
            link::shell_focus_chat,
            link::shell_states,
            link::shell_start_tour,
            link::shell_practice,
            link::shell_practice_answer,
            link::shell_extend,
            voice::voice_start,
            voice::voice_stop,
            voice::voice_cancel,
            onboarding::onboarding_start,
            onboarding::onboarding_progress,
            onboarding::onboarding_mark,
            onboarding::onboarding_set_intro_chat,
            onboarding::onboarding_open,
            onboarding::time_zones,
            onboarding::set_time_zone,
            onboarding::set_automatic_time_zone,
            onboarding::wifi_networks,
            onboarding::wifi_connect,
            onboarding::open_wifi_settings,
            onboarding::set_look,
            onboarding::intro_save_style,
            onboarding::intro_save_about,
            onboarding::intro_save_uses,
            onboarding::intro_texts,
        ])
        .build(tauri::generate_context!())
        .expect("error while running Wisp chat")
        .run(|_app, event| {
            // A voice message still recording stops with the app (CHB-02).
            if let tauri::RunEvent::Exit = event {
                voice::stop_now();
            }
        });
}

#[cfg(test)]
mod nav_tests {
    use super::app_url;

    /// None when the string isn't a URL at all (nothing to navigate to).
    fn allowed(s: &str) -> Option<bool> {
        tauri::Url::parse(s).ok().map(|u| app_url(&u))
    }

    #[test]
    fn the_app_itself_is_allowed() {
        assert_eq!(allowed("tauri://localhost/index.html"), Some(true));
    }

    #[test]
    fn the_dev_server_only_in_debug_builds() {
        assert_eq!(allowed("http://localhost:1420/"), Some(cfg!(debug_assertions)));
        assert_eq!(allowed("http://127.0.0.1:1420/"), Some(cfg!(debug_assertions)));
        assert_eq!(allowed("http://localhost:8080/"), Some(false));
        assert_eq!(allowed("https://localhost:1420/"), Some(false));
    }

    #[test]
    fn anything_else_is_refused() {
        for s in [
            "https://evil.example/",
            "http://tauri.localhost/",
            "http://tauri.localhost:8080/",
            "https://tauri.localhost/",
            "http://tauri.localhost.evil.example/",
            "tauri://evil.example/",
            "file:///etc/passwd",
            "data:text/html,x",
            "javascript:alert(1)",
            "about:blank",
        ] {
            if let Some(ok) = allowed(s) {
                assert!(!ok, "{s} must be refused");
            }
        }
    }
}
