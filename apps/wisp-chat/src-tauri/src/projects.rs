//! Projects (Phase 4.02): a project is a folder with its chats (D-4.02-1).
//!
//! Each project has a name, its own folder (a new one in `~/Projects` for
//! now, until the projects folder of Phase 6.02 is settled, Q23), the
//! user's notes for Will, and the chats in it. Hermes keeps the chats
//! themselves; this file only says which chats belong to which project.
//! The list lives in `~/.config/wisp/projects.json`.
//!
//! When a chat in a project talks to Will, `instructions_for` tells Will
//! the project's name, folder and notes (`engine::send_message`).

use std::path::PathBuf;
use std::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};

use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize, Clone)]
pub struct Project {
    pub id: String,
    pub name: String,
    /// The project's folder, where Will keeps its documents and code.
    pub folder: String,
    /// What the user wants Will to know in every chat of the project.
    #[serde(default)]
    pub notes: String,
    /// The chats in the project (Hermes session ids), newest first.
    #[serde(default)]
    pub chats: Vec<String>,
    /// Seconds since 1970.
    pub created: u64,
}

#[derive(Serialize, Deserialize, Default)]
struct Store {
    #[serde(default)]
    projects: Vec<Project>,
}

/// One change at a time: two quick clicks must not lose an update.
static LOCK: Mutex<()> = Mutex::new(());

fn home() -> PathBuf {
    std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default()
}

fn store_path() -> PathBuf {
    let config = std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| home().join(".config"));
    config.join("wisp").join("projects.json")
}

/// Where new project folders go. `WISP_PROJECTS_DIR` overrides it (tests).
fn projects_root() -> PathBuf {
    std::env::var_os("WISP_PROJECTS_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|| home().join("Projects"))
}

fn load() -> Store {
    std::fs::read_to_string(store_path())
        .ok()
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or_default()
}

fn save(store: &Store) -> Result<(), String> {
    let path = store_path();
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(|e| format!("Couldn’t save your projects ({e})."))?;
    }
    let text = serde_json::to_string_pretty(store).map_err(|e| e.to_string())?;
    // Write beside it, then swap, so a crash never leaves half a file.
    let tmp = path.with_extension("json.tmp");
    std::fs::write(&tmp, text).map_err(|e| format!("Couldn’t save your projects ({e})."))?;
    std::fs::rename(&tmp, &path).map_err(|e| format!("Couldn’t save your projects ({e})."))
}

/// Load, change and save the list under the lock.
fn change<T>(f: impl FnOnce(&mut Store) -> Result<T, String>) -> Result<T, String> {
    let _guard = LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let mut store = load();
    let out = f(&mut store)?;
    save(&store)?;
    Ok(out)
}

fn clean_name(name: &str) -> Result<String, String> {
    let name: String = name.split_whitespace().collect::<Vec<_>>().join(" ");
    if name.is_empty() {
        return Err("Give the project a name.".into());
    }
    Ok(name.chars().take(80).collect())
}

/// A folder name from the project's name: no slashes, no hidden dot.
fn folder_name(name: &str) -> String {
    let safe: String = name
        .chars()
        .map(|c| if c == '/' || c == '\\' || c.is_control() { '-' } else { c })
        .collect();
    let safe = safe.trim().trim_start_matches('.').trim().to_string();
    if safe.is_empty() { "Project".into() } else { safe }
}

fn find<'a>(store: &'a mut Store, id: &str) -> Result<&'a mut Project, String> {
    store
        .projects
        .iter_mut()
        .find(|p| p.id == id)
        .ok_or_else(|| "That project is gone.".to_string())
}

/// Every project, newest first.
#[tauri::command]
pub fn list_projects() -> Vec<Project> {
    let mut projects = load().projects;
    projects.sort_by(|a, b| b.created.cmp(&a.created));
    projects
}

/// A new project with a new, empty folder of its own: `~/Projects/<name>`,
/// or `<name> 2` and so on if that folder is already there.
#[tauri::command]
pub fn create_project(name: String) -> Result<Project, String> {
    let name = clean_name(&name)?;
    change(|store| {
        let root = projects_root();
        let base = folder_name(&name);
        let mut folder = root.join(&base);
        let mut n = 2;
        while folder.exists() {
            folder = root.join(format!("{base} {n}"));
            n += 1;
        }
        std::fs::create_dir_all(&folder)
            .map_err(|e| format!("Couldn’t make the project’s folder ({e})."))?;
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default();
        let project = Project {
            id: format!("project-{}-{:06x}", now.as_secs(), now.subsec_nanos() & 0xff_ffff),
            name,
            folder: folder.to_string_lossy().to_string(),
            notes: String::new(),
            chats: Vec::new(),
            created: now.as_secs(),
        };
        store.projects.push(project.clone());
        Ok(project)
    })
}

/// A new name. The folder keeps its name: Will and other apps may use it.
#[tauri::command]
pub fn rename_project(id: String, name: String) -> Result<Project, String> {
    let name = clean_name(&name)?;
    change(|store| {
        let p = find(store, &id)?;
        p.name = name;
        Ok(p.clone())
    })
}

#[tauri::command]
pub fn set_project_notes(id: String, notes: String) -> Result<(), String> {
    change(|store| {
        find(store, &id)?.notes = notes.trim_end().to_string();
        Ok(())
    })
}

/// Take the project away. Its chats stay in the chat list and its folder
/// stays on disk, with everything in it.
#[tauri::command]
pub fn delete_project(id: String) -> Result<(), String> {
    change(|store| {
        store.projects.retain(|p| p.id != id);
        Ok(())
    })
}

/// Show the project's folder in Files. Only a project's own folder can be
/// opened this way, so the window needs no wider permission.
#[tauri::command]
pub fn open_project_folder(id: String) -> Result<(), String> {
    let store = load();
    let p = store.projects.iter().find(|p| p.id == id).ok_or("That project is gone.")?;
    std::fs::create_dir_all(&p.folder).map_err(|e| format!("Couldn’t find the project’s folder ({e})."))?;
    tauri_plugin_opener::open_path(&p.folder, None::<&str>).map_err(|e| format!("Couldn’t open the folder ({e})."))
}

/// Put a chat in a project, or (`project` None) in no project. A chat is in
/// one project at most.
#[tauri::command]
pub fn move_chat(chat: String, project: Option<String>) -> Result<(), String> {
    change(|store| {
        if let Some(id) = &project {
            find(store, id)?;
        }
        for p in store.projects.iter_mut() {
            p.chats.retain(|c| c != &chat);
            if Some(&p.id) == project.as_ref() {
                p.chats.insert(0, chat.clone());
            }
        }
        Ok(())
    })
}

/// A deleted chat leaves its project too.
pub fn forget_chat(chat: &str) {
    let _ = change(|store| {
        for p in store.projects.iter_mut() {
            p.chats.retain(|c| c != chat);
        }
        Ok(())
    });
}

/// What Will is told in a chat that belongs to a project, or None.
pub fn instructions_for(chat: &str) -> Option<String> {
    let store = load();
    let p = store.projects.iter().find(|p| p.chats.iter().any(|c| c == chat))?;
    let mut text = format!(
        "This chat is part of the user's project \"{}\". The project's folder is {}. \
         Work in that folder and keep the project's documents and code there, \
         unless the user asks for something else.",
        p.name, p.folder
    );
    if !p.notes.trim().is_empty() {
        text.push_str("\n\nThe user's notes for this project:\n");
        text.push_str(p.notes.trim());
    }
    Some(text)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn folder_names_are_safe() {
        assert_eq!(folder_name("Trip to Rome"), "Trip to Rome");
        assert_eq!(folder_name("a/b\\c"), "a-b-c");
        assert_eq!(folder_name("..hidden"), "hidden");
        assert_eq!(folder_name("  "), "Project");
        assert_eq!(folder_name("."), "Project");
    }

    #[test]
    fn names_are_tidied() {
        assert_eq!(clean_name("  My   site \n").unwrap(), "My site");
        assert!(clean_name("   ").is_err());
        assert_eq!(clean_name(&"x".repeat(200)).unwrap().len(), 80);
    }

    // One test touches the disk, so the environment is set once.
    #[test]
    fn projects_round_trip() {
        let dir = std::env::temp_dir().join(format!("wisp-projects-test-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::env::set_var("XDG_CONFIG_HOME", dir.join("config"));
        std::env::set_var("WISP_PROJECTS_DIR", dir.join("Projects"));

        let a = create_project("Garden".into()).unwrap();
        let b = create_project("Garden".into()).unwrap();
        assert!(a.folder.ends_with("Projects/Garden"));
        assert!(b.folder.ends_with("Projects/Garden 2"));
        assert!(std::path::Path::new(&b.folder).is_dir());

        move_chat("chat-1".into(), Some(a.id.clone())).unwrap();
        move_chat("chat-2".into(), Some(a.id.clone())).unwrap();
        assert_eq!(list_projects().iter().find(|p| p.id == a.id).unwrap().chats, ["chat-2", "chat-1"]);
        move_chat("chat-1".into(), Some(b.id.clone())).unwrap();
        let all = list_projects();
        assert_eq!(all.iter().find(|p| p.id == a.id).unwrap().chats, ["chat-2"]);
        assert_eq!(all.iter().find(|p| p.id == b.id).unwrap().chats, ["chat-1"]);
        assert!(move_chat("chat-1".into(), Some("nope".into())).is_err());

        set_project_notes(a.id.clone(), "Use metric units.\n".into()).unwrap();
        let said = instructions_for("chat-2").unwrap();
        assert!(said.contains("\"Garden\"") && said.contains("Use metric units.") && said.contains(&a.folder));
        assert!(instructions_for("chat-9").is_none());

        rename_project(a.id.clone(), "Back garden".into()).unwrap();
        assert!(instructions_for("chat-2").unwrap().contains("\"Back garden\""));

        forget_chat("chat-2");
        assert!(instructions_for("chat-2").is_none());
        move_chat("chat-1".into(), None).unwrap();
        assert!(instructions_for("chat-1").is_none());

        delete_project(a.id.clone()).unwrap();
        assert_eq!(list_projects().len(), 1);
        assert!(std::path::Path::new(&a.folder).is_dir(), "the folder stays");
        let _ = std::fs::remove_dir_all(&dir);
    }
}
