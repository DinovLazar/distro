//! The Wisp app store (Phase 5.02): open-source apps from Flathub and the
//! distro's own packages, skills from the hubs Will uses, and add-ons, each
//! with Download and Send to agent (product-spec.md, Part 4; D-5.01-1 to 8,
//! D-5.02-1 to 5). Tauri 2 + Svelte like the Wisp app (D-5.01-2).
//! `appearance.rs` takes the Wisp theme the Wisp app picks (D-7.04-7).

mod addons;
mod agent;
mod appearance;
mod appstream;
mod apps;
mod error;
mod flathub;
mod flatpak;
mod hermes;
mod icons;
mod library;
mod links;
mod model;
mod net;
mod packagekit;
mod platform;
mod proc;
mod rpmostree;
mod skills;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    // Links and install files the store was started with (Phase 5.03),
    // made absolute so they still work once the window asks for them.
    let cwd = std::env::current_dir().unwrap_or_default();
    let startup: Vec<String> = std::env::args().skip(1).map(|a| links::absolute(&a, &cwd)).collect();
    tauri::Builder::default()
        // One store window: a link clicked while it is open goes to it.
        .plugin(tauri_plugin_single_instance::init(links::second_run))
        .manage(links::Startup(std::sync::Mutex::new(startup)))
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_clipboard_manager::init())
        .setup(|app| {
            appearance::watch(app.handle().clone());
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            appearance::appearance_get,
            appearance::appearance_set,
            platform::platform,
            apps::home,
            apps::category_apps,
            apps::search_apps,
            apps::app_details,
            apps::app_state,
            apps::install_app,
            apps::remove_app,
            apps::open_app,
            skills::skills_home,
            skills::search_skills,
            skills::skill_details,
            skills::skill_installed,
            skills::install_skill,
            skills::remove_skill,
            addons::addons_home,
            addons::search_addons,
            addons::extension_details,
            addons::extension_installed,
            addons::install_extension,
            addons::remove_extension,
            addons::plugin_details,
            addons::plugin_installed,
            addons::install_plugin,
            addons::remove_plugin,
            library::installed,
            library::updates,
            library::update_item,
            library::update_all,
            library::remove_item,
            agent::send_to_agent,
            links::startup_links,
            links::open_link,
            links::open_elsewhere,
        ])
        .run(tauri::generate_context!())
        .expect("the Wisp store failed to start");
}
