//! Projects (Phase 4.02): a project is a folder with its chats (D-4.02-1).
//!
//! Each project has a name, its own folder (a new one in the projects
//! folder, `~/Projects`, or one the user picks: Phase 6.02, D-6.02-1 and
//! D-6.02-3), the user's notes for Will, and the chats in it. Hermes keeps
//! the chats themselves; this file only says which chats belong to which
//! project. The list lives in `~/.config/wisp/projects.json`.
//!
//! Will can make a project too (the `wisp-projects` Hermes plugin, D-6.02-2)
//! when a chat turns into new work, unless the user switched that off in
//! Settings (`~/.config/wisp/projects-folder.json`). The plugin writes the
//! same file under the same `projects.json.lock`, with the same version, and
//! marks its projects `"made_by": "will"` (kept here in `extra`).
//!
//! When a chat in a project talks to Will, `instructions_for` tells Will
//! the project's name, folder and notes (`engine::send_message`).
//!
//! Since Phase 6.03 (D-6.03-3) the notes live in the project's own folder,
//! in a hidden `.will/Instructions.md`, next to `.will/Current.md` (what was
//! done in the project lately, written by the `wisp-recent` Hermes plugin).
//! The notes box reads and writes that file; `notes` in projects.json is
//! still written too, so an older Wisp after going back keeps them, and is
//! what a project without the file shows. A project in a git repository
//! gets `.will/` in `.git/info/exclude`.

use std::fs::{File, OpenOptions};
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::io::AsRawFd;
use std::path::{Path, PathBuf};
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
    /// Seconds since 1970. A project without it (a hand edit) still loads.
    #[serde(default)]
    pub created: u64,
    /// Whatever a newer Wisp keeps on a project, saved back as it was, so
    /// an older Wisp (after a rollback) never drops it (GAP1-10).
    #[serde(flatten)]
    pub extra: serde_json::Map<String, serde_json::Value>,
}

/// The projects.json this Wisp writes (GAP1-10). /var/home is shared by
/// every deployment, so a file from a newer Wisp still shows here, but this
/// one never saves over it.
const STORE_VERSION: u32 = 1;
const NEWER_STORE: &str = "Your projects were saved by a newer Wisp. Update Wisp to change them.";

#[derive(Serialize, Deserialize, Default)]
struct Store {
    /// 0 in files from before there was a version.
    #[serde(default)]
    version: u32,
    #[serde(default)]
    projects: Vec<Project>,
    /// Whatever a newer Wisp keeps beside the list, saved back as it was.
    #[serde(flatten)]
    extra: serde_json::Map<String, serde_json::Value>,
}

/// One change at a time: two quick clicks must not lose an update. Each
/// Wisp window is its own process (D-3.02-3), so `change` also takes a file
/// lock that the other windows see.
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

/// The list, or why it can't be had. A missing file is an empty list; one
/// that can't be read or parsed is an error, so a change never saves over
/// it (CHB-05).
fn load() -> Result<Store, String> {
    let path = store_path();
    let text = match std::fs::read_to_string(&path) {
        Ok(t) => t,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(Store::default()),
        Err(e) => return Err(format!("Couldn’t read your projects ({e}).")),
    };
    serde_json::from_str(&text).map_err(|e| {
        // A newer Wisp's file that this one can't read isn't broken.
        if from_newer(&text) {
            return "Your projects were saved by a newer Wisp. Update Wisp to see them.".to_string();
        }
        keep_broken(&path, &text);
        format!("Your projects file can’t be read, so Wisp left it as it is ({e}).")
    })
}

/// Whether a projects file says a newer Wisp wrote it, read loosely so it
/// works on a file the Store can't read.
fn from_newer(text: &str) -> bool {
    serde_json::from_str::<serde_json::Value>(text)
        .ok()
        .and_then(|v| v.get("version")?.as_u64())
        .is_some_and(|v| v > u64::from(STORE_VERSION))
}

/// A copy of a projects file that didn't parse, `projects.json.broken-<secs>`,
/// made once however often it is read.
fn keep_broken(path: &Path, text: &str) {
    let Some(dir) = path.parent() else { return };
    let name = path.file_name().unwrap_or_default().to_string_lossy().to_string();
    let prefix = format!("{name}.broken-");
    let kept = std::fs::read_dir(dir).into_iter().flatten().flatten().any(|e| {
        e.file_name().to_string_lossy().starts_with(&prefix) && std::fs::read_to_string(e.path()).is_ok_and(|t| t == text)
    });
    if !kept {
        let secs = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs();
        let _ = std::fs::copy(path, dir.join(format!("{prefix}{secs}")));
    }
}

/// An exclusive flock on `projects.json.lock`, held until the returned file
/// is dropped, so two windows never change the list at once.
fn lock_store(path: &Path) -> Result<File, String> {
    let fail = |e: std::io::Error| format!("Couldn’t save your projects ({e}).");
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(fail)?;
    }
    let mut name = path.as_os_str().to_owned();
    name.push(".lock");
    let f = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW)
        .open(PathBuf::from(name))
        .map_err(fail)?;
    loop {
        // SAFETY: a plain flock on a file descriptor we own; it is released
        // when the file closes.
        if unsafe { libc::flock(f.as_raw_fd(), libc::LOCK_EX) } == 0 {
            return Ok(f);
        }
        // A signal that arrives while it waits is no failure: wait again.
        let e = std::io::Error::last_os_error();
        if e.kind() != std::io::ErrorKind::Interrupted {
            return Err(fail(e));
        }
    }
}

fn save(store: &Store) -> Result<(), String> {
    let path = store_path();
    let fail = |e: std::io::Error| format!("Couldn’t save your projects ({e}).");
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(fail)?;
    }
    let text = serde_json::to_string_pretty(store).map_err(|e| e.to_string())?;
    // Write beside it, then swap, so a crash never leaves half a file. The
    // temp file is this process's own, and on disk before the swap.
    let tmp = path.with_extension(format!("json.{}.tmp", std::process::id()));
    let written = File::create(&tmp).and_then(|mut f| {
        f.write_all(text.as_bytes())?;
        f.sync_all()
    });
    written.and_then(|()| std::fs::rename(&tmp, &path)).map_err(|e| {
        let _ = std::fs::remove_file(&tmp);
        fail(e)
    })
}

/// Load, change and save the list under the locks. It may wait for another
/// window and for the disk, so the commands that use it run off the main
/// thread (`command(async)`), where a wait can't freeze the window.
///
/// A list a newer Wisp saved is refused before anything happens (no new
/// folder either): this Wisp may not know all it holds (GAP1-10).
fn change<T>(f: impl FnOnce(&mut Store) -> Result<T, String>) -> Result<T, String> {
    let _guard = LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let _file = lock_store(&store_path())?;
    let mut store = load()?;
    if store.version > STORE_VERSION {
        return Err(NEWER_STORE.into());
    }
    let out = f(&mut store)?;
    store.version = STORE_VERSION;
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

/// Every project, newest first. A file that can't be read is an error, not
/// an empty list, so the window can say so.
#[tauri::command]
pub fn list_projects() -> Result<Vec<Project>, String> {
    let mut projects = load()?.projects;
    for p in projects.iter_mut() {
        if let Some(notes) = file_notes(Path::new(&p.folder)) {
            p.notes = notes;
        }
    }
    projects.sort_by(|a, b| b.created.cmp(&a.created));
    Ok(projects)
}

/// The projects folder, as the app shows it ("~/Projects").
#[tauri::command]
pub fn projects_folder() -> String {
    short(&projects_root())
}

fn short(path: &Path) -> String {
    let home = home();
    match path.strip_prefix(&home) {
        Ok(rest) if !home.as_os_str().is_empty() => {
            if rest.as_os_str().is_empty() { "~".into() } else { format!("~/{}", rest.display()) }
        }
        _ => path.display().to_string(),
    }
}

/// A folder the user picked for a project instead of a new one in the
/// projects folder (D-6.02-3). Not the whole home folder or `/`.
fn chosen_folder(text: &str) -> Result<PathBuf, String> {
    let p = PathBuf::from(text.trim());
    if !p.is_absolute() {
        return Err("Pick a folder for the project.".into());
    }
    if p == Path::new("/") || p == home() {
        return Err("Pick a folder for the project, not the whole home folder.".into());
    }
    if p.exists() && !p.is_dir() {
        return Err("That is a file, not a folder.".into());
    }
    Ok(p)
}

/// A new project with a new, empty folder of its own in the projects folder,
/// `~/Projects/<name>` (or `<name> 2` and so on if that is taken), or with a
/// folder the user picked (`folder`, D-6.02-3).
#[tauri::command(async)]
pub fn create_project(name: String, folder: Option<String>) -> Result<Project, String> {
    let name = clean_name(&name)?;
    let chosen = match folder.as_deref().map(str::trim) {
        Some(f) if !f.is_empty() => Some(chosen_folder(f)?),
        _ => None,
    };
    change(|store| {
        let folder = match chosen {
            Some(f) => f,
            None => {
                let root = projects_root();
                let base = folder_name(&name);
                let mut folder = root.join(&base);
                let mut n = 2;
                while folder.exists() {
                    folder = root.join(format!("{base} {n}"));
                    n += 1;
                }
                folder
            }
        };
        std::fs::create_dir_all(&folder)
            .map_err(|e| format!("Couldn’t make the project’s folder ({e})."))?;
        if let Err(e) = will_folder(&folder) {
            eprintln!("wisp: couldn't make .will in {}: {e}", folder.display());
        }
        let now = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default();
        let project = Project {
            id: format!("project-{}-{:06x}", now.as_secs(), now.subsec_nanos() & 0xff_ffff),
            name,
            folder: folder.to_string_lossy().to_string(),
            notes: String::new(),
            chats: Vec::new(),
            created: now.as_secs(),
            extra: Default::default(),
        };
        store.projects.push(project.clone());
        Ok(project)
    })
}

fn switch_path() -> PathBuf {
    store_path().with_file_name("projects-folder.json")
}

/// Whether Will makes a project on his own when a chat turns into new work
/// (D-6.02-2, D-6.02-3). On unless the user switched it off.
#[tauri::command]
pub fn will_makes_projects() -> bool {
    std::fs::read_to_string(switch_path())
        .ok()
        .and_then(|t| serde_json::from_str::<serde_json::Value>(&t).ok())
        .and_then(|v| v.get("on").and_then(|o| o.as_bool()))
        .unwrap_or(true)
}

#[tauri::command]
pub fn set_will_makes_projects(on: bool) -> Result<(), String> {
    let path = switch_path();
    let fail = |e: std::io::Error| format!("Couldn’t save that ({e}).");
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(fail)?;
    }
    let tmp = path.with_extension(format!("json.{}.tmp", std::process::id()));
    std::fs::write(&tmp, serde_json::json!({ "on": on }).to_string() + "\n").map_err(fail)?;
    std::fs::rename(&tmp, &path).map_err(|e| {
        let _ = std::fs::remove_file(&tmp);
        fail(e)
    })
}

/// A new name. The folder keeps its name: Will and other apps may use it.
#[tauri::command(async)]
pub fn rename_project(id: String, name: String) -> Result<Project, String> {
    let name = clean_name(&name)?;
    change(|store| {
        let p = find(store, &id)?;
        p.name = name;
        Ok(p.clone())
    })
}

/// The notes go into the project's `.will/Instructions.md` (D-6.03-3) and,
/// for an older Wisp, into projects.json too.
#[tauri::command(async)]
pub fn set_project_notes(id: String, notes: String) -> Result<(), String> {
    let notes = notes.trim_end().to_string();
    change(|store| {
        let p = find(store, &id)?;
        let folder = PathBuf::from(&p.folder);
        if folder.is_dir() {
            write_notes(&folder, &notes).map_err(|e| format!("Couldn’t save the notes ({e})."))?;
        }
        p.notes = notes;
        Ok(())
    })
}

// --- The project's .will folder (Phase 6.03) ---------------------------------

/// The same starter as `wisp-agent-folder` and the `wisp-projects` plugin.
const INSTRUCTIONS_STARTER: &str = "# Instructions for Will in this project

<!--
Write what Will should know or always do in this project: what it is for,
how you like it done, what to leave alone. Will reads this file in every
chat of the project. The notes box on the project's page in the Wisp app
edits this file too. Text between these comment marks is ignored.
-->
";

fn instructions_path(folder: &Path) -> PathBuf {
    folder.join(".will").join("Instructions.md")
}

/// `.will` with a starter Instructions.md, kept out of git commits.
fn will_folder(folder: &Path) -> std::io::Result<()> {
    let will = folder.join(".will");
    if will.is_symlink() || (will.exists() && !will.is_dir()) {
        return Ok(());
    }
    std::fs::create_dir_all(&will)?;
    let file = instructions_path(folder);
    if !file.exists() && !file.is_symlink() {
        std::fs::write(&file, INSTRUCTIONS_STARTER)?;
    }
    let git = folder.join(".git");
    if git.is_dir() && !git.is_symlink() {
        let exclude = git.join("info").join("exclude");
        let have = std::fs::read_to_string(&exclude).unwrap_or_default();
        let listed = have.lines().any(|l| matches!(l.trim(), ".will" | ".will/" | "/.will" | "/.will/"));
        if !listed {
            std::fs::create_dir_all(git.join("info"))?;
            let mut f = OpenOptions::new().create(true).append(true).open(&exclude)?;
            if !have.is_empty() && !have.ends_with('\n') {
                f.write_all(b"\n")?;
            }
            f.write_all(b"# Wisp: Will's notes for this project\n.will/\n")?;
        }
    }
    Ok(())
}

/// The notes as the box shows them: the file without its `<!-- -->`
/// comments and without the starter's title. None when there is no file.
fn file_notes(folder: &Path) -> Option<String> {
    let file = instructions_path(folder);
    if file.is_symlink() {
        return None;
    }
    let text = std::fs::read_to_string(file).ok()?;
    Some(notes_of(&text))
}

fn notes_of(text: &str) -> String {
    let mut out = String::new();
    let mut rest = text;
    while let Some(start) = rest.find("<!--") {
        out.push_str(&rest[..start]);
        rest = match rest[start..].find("-->") {
            Some(end) => &rest[start + end + 3..],
            None => "",
        };
    }
    out.push_str(rest);
    let out = out.trim();
    let title = INSTRUCTIONS_STARTER.lines().next().unwrap_or_default();
    out.strip_prefix(title).unwrap_or(out).trim().to_string()
}

/// The starter with the notes under it, swapped in whole.
fn write_notes(folder: &Path, notes: &str) -> std::io::Result<()> {
    will_folder(folder)?;
    let file = instructions_path(folder);
    if file.is_symlink() {
        return Err(std::io::Error::other("Instructions.md is a link"));
    }
    let mut text = INSTRUCTIONS_STARTER.to_string();
    if !notes.trim().is_empty() {
        text.push('\n');
        text.push_str(notes.trim());
        text.push('\n');
    }
    let tmp = file.with_file_name(format!(".Instructions.md.{}.tmp", std::process::id()));
    std::fs::write(&tmp, text)?;
    std::fs::rename(&tmp, &file).inspect_err(|_| {
        let _ = std::fs::remove_file(&tmp);
    })
}

/// Take the project away. Its chats stay in the chat list and its folder
/// stays on disk, with everything in it.
#[tauri::command(async)]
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
    let store = load()?;
    let p = store.projects.iter().find(|p| p.id == id).ok_or("That project is gone.")?;
    std::fs::create_dir_all(&p.folder).map_err(|e| format!("Couldn’t find the project’s folder ({e})."))?;
    tauri_plugin_opener::open_path(&p.folder, None::<&str>).map_err(|e| format!("Couldn’t open the folder ({e})."))
}

/// Put a chat in a project, or (`project` None) in no project. A chat is in
/// one project at most.
#[tauri::command(async)]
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

/// What Will is told in a chat that belongs to a project, or None (also
/// when the projects file can't be read: the chat still goes ahead).
pub fn instructions_for(chat: &str) -> Option<String> {
    let store = load().ok()?;
    let p = store.projects.iter().find(|p| p.chats.iter().any(|c| c == chat))?;
    let mut text = format!(
        "This chat is part of the user's project \"{}\". The project's folder is {}. \
         Work in that folder and keep the project's documents and code there, \
         unless the user asks for something else.",
        p.name, p.folder
    );
    let notes = file_notes(Path::new(&p.folder)).unwrap_or_else(|| p.notes.clone());
    if !notes.trim().is_empty() {
        text.push_str("\n\nThe user's notes for this project (.will/Instructions.md in its folder):\n");
        text.push_str(notes.trim());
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

    #[test]
    fn notes_come_from_the_file() {
        assert_eq!(notes_of(INSTRUCTIONS_STARTER), "");
        assert_eq!(notes_of(&format!("{INSTRUCTIONS_STARTER}\nUse metric units.\n")), "Use metric units.");
        assert_eq!(notes_of("Mine <!-- hidden --> too\n<!-- open"), "Mine  too");
        assert_eq!(notes_of("# My own title\n\nNotes"), "# My own title\n\nNotes");
    }

    #[test]
    fn will_folder_stays_out_of_git() {
        let dir = std::env::temp_dir().join(format!("wisp-will-folder-test-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(dir.join(".git/info")).unwrap();
        std::fs::write(dir.join(".git/info/exclude"), "*.log").unwrap();
        will_folder(&dir).unwrap();
        will_folder(&dir).unwrap();
        let exclude = std::fs::read_to_string(dir.join(".git/info/exclude")).unwrap();
        assert_eq!(exclude, "*.log\n# Wisp: Will's notes for this project\n.will/\n");
        assert!(dir.join(".will/Instructions.md").is_file());
        let _ = std::fs::remove_dir_all(&dir);
    }

    // One test touches the disk, so the environment is set once.
    #[test]
    fn projects_round_trip() {
        let dir = std::env::temp_dir().join(format!("wisp-projects-test-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::env::set_var("XDG_CONFIG_HOME", dir.join("config"));
        std::env::set_var("WISP_PROJECTS_DIR", dir.join("Projects"));

        let a = create_project("Garden".into(), None).unwrap();
        let b = create_project("Garden".into(), None).unwrap();
        assert!(a.folder.ends_with("Projects/Garden"));
        assert!(b.folder.ends_with("Projects/Garden 2"));
        assert!(std::path::Path::new(&b.folder).is_dir());

        move_chat("chat-1".into(), Some(a.id.clone())).unwrap();
        move_chat("chat-2".into(), Some(a.id.clone())).unwrap();
        assert_eq!(list_projects().unwrap().iter().find(|p| p.id == a.id).unwrap().chats, ["chat-2", "chat-1"]);
        move_chat("chat-1".into(), Some(b.id.clone())).unwrap();
        let all = list_projects().unwrap();
        assert_eq!(all.iter().find(|p| p.id == a.id).unwrap().chats, ["chat-2"]);
        assert_eq!(all.iter().find(|p| p.id == b.id).unwrap().chats, ["chat-1"]);
        assert!(move_chat("chat-1".into(), Some("nope".into())).is_err());

        // Phase 6.03: a new project has its .will folder with the starter.
        let instructions = std::path::Path::new(&a.folder).join(".will/Instructions.md");
        assert_eq!(std::fs::read_to_string(&instructions).unwrap(), INSTRUCTIONS_STARTER);
        assert_eq!(list_projects().unwrap().iter().find(|p| p.id == a.id).unwrap().notes, "");

        set_project_notes(a.id.clone(), "Use metric units.\n".into()).unwrap();
        let said = instructions_for("chat-2").unwrap();
        assert!(said.contains("\"Garden\"") && said.contains("Use metric units.") && said.contains(&a.folder));
        assert!(instructions_for("chat-9").is_none());
        assert!(std::fs::read_to_string(&instructions).unwrap().ends_with("-->\n\nUse metric units.\n"));
        // The file is live: a hand edit shows in the box and goes to Will.
        std::fs::write(&instructions, "# Instructions for Will in this project\n\nWater on Sundays.\n").unwrap();
        assert_eq!(list_projects().unwrap().iter().find(|p| p.id == a.id).unwrap().notes, "Water on Sundays.");
        assert!(instructions_for("chat-2").unwrap().contains("Water on Sundays."));

        rename_project(a.id.clone(), "Back garden".into()).unwrap();
        assert!(instructions_for("chat-2").unwrap().contains("\"Back garden\""));

        forget_chat("chat-2");
        assert!(instructions_for("chat-2").is_none());
        move_chat("chat-1".into(), None).unwrap();
        assert!(instructions_for("chat-1").is_none());

        delete_project(a.id.clone()).unwrap();
        assert_eq!(list_projects().unwrap().len(), 1);
        assert!(std::path::Path::new(&a.folder).is_dir(), "the folder stays");

        let wisp = dir.join("config/wisp");
        let file = wisp.join("projects.json");
        let names = || -> Vec<String> {
            let mut n: Vec<String> =
                std::fs::read_dir(&wisp).unwrap().flatten().map(|e| e.file_name().to_string_lossy().to_string()).collect();
            n.sort();
            n
        };
        assert!(!names().iter().any(|n| n.ends_with(".tmp")), "no temp file left behind: {:?}", names());
        assert!(names().iter().any(|n| n == "projects.json.lock"), "changes take the file lock other windows see");

        // CHB-05: a file that can't be read is an error, kept as it is and
        // copied once, and no change saves over it.
        let damaged = "{ \"projects\": [ oops";
        std::fs::write(&file, damaged).unwrap();
        assert!(list_projects().err().unwrap().contains("left it as it is"));
        assert!(create_project("Lost".into(), None).is_err());
        assert!(!dir.join("Projects/Lost").exists(), "no folder for a project that couldn't be saved");
        assert!(set_project_notes(b.id.clone(), "x".into()).is_err());
        assert!(move_chat("chat-1".into(), Some(b.id.clone())).is_err());
        forget_chat("chat-1");
        assert!(instructions_for("chat-1").is_none());
        assert!(list_projects().is_err());
        assert_eq!(std::fs::read_to_string(&file).unwrap(), damaged, "never saved over");
        let broken: Vec<String> = names().into_iter().filter(|n| n.starts_with("projects.json.broken-")).collect();
        assert_eq!(broken.len(), 1, "one copy, however often it is read: {broken:?}");
        assert_eq!(std::fs::read_to_string(wisp.join(&broken[0])).unwrap(), damaged);

        // A project without `created` (a hand edit) still loads.
        std::fs::write(&file, r#"{"projects": [{"id": "old", "name": "Old", "folder": "/nowhere"}]}"#).unwrap();
        let old = list_projects().unwrap();
        assert_eq!((old.len(), old[0].id.as_str(), old[0].created), (1, "old", 0));

        // GAP1-10: a file from before versions saves as version 1...
        rename_project("old".into(), "Old one".into()).unwrap();
        let saved = || -> serde_json::Value { serde_json::from_str(&std::fs::read_to_string(&file).unwrap()).unwrap() };
        assert_eq!(saved()["version"], 1);
        // ...and what a newer Wisp added, beside the list or on a project,
        // survives a change made here.
        std::fs::write(
            &file,
            r#"{"version": 1, "pinned": ["chat-7"],
                "projects": [{"id": "old", "name": "Old", "folder": "/nowhere", "colour": "teal"}]}"#,
        )
        .unwrap();
        set_project_notes("old".into(), "Keep it tidy.".into()).unwrap();
        assert_eq!(saved()["pinned"], serde_json::json!(["chat-7"]));
        assert_eq!(saved()["projects"][0]["colour"], "teal");
        assert_eq!(saved()["projects"][0]["notes"], "Keep it tidy.");

        // A list a newer Wisp saved still shows, but nothing here changes
        // it: no save, no new folder, no broken copy.
        let newer = r#"{"version": 2, "pinned": [],
                        "projects": [{"id": "new", "name": "New", "folder": "/nowhere", "chats": ["chat-3"]}]}"#;
        std::fs::write(&file, newer).unwrap();
        let shown = list_projects().unwrap();
        assert_eq!((shown.len(), shown[0].name.as_str()), (1, "New"));
        assert!(instructions_for("chat-3").is_some());
        let err = create_project("Later".into(), None).err().unwrap();
        assert!(err.contains("newer Wisp"), "{err}");
        assert!(!dir.join("Projects/Later").exists(), "no folder for a project that couldn't be saved");
        assert!(rename_project("new".into(), "x".into()).is_err());
        assert!(set_project_notes("new".into(), "x".into()).is_err());
        assert!(move_chat("chat-3".into(), None).is_err());
        assert!(delete_project("new".into()).is_err());
        forget_chat("chat-3");
        assert_eq!(std::fs::read_to_string(&file).unwrap(), newer, "left as the newer Wisp saved it");
        // One this Wisp can't read at all says who wrote it, and isn't copied as broken.
        let unreadable = r#"{"version": 3, "projects": {"new": {}}}"#;
        std::fs::write(&file, unreadable).unwrap();
        assert!(list_projects().err().unwrap().contains("newer Wisp"));
        assert!(set_project_notes("new".into(), "x".into()).is_err());
        assert_eq!(std::fs::read_to_string(&file).unwrap(), unreadable);
        assert_eq!(names().iter().filter(|n| n.starts_with("projects.json.broken-")).count(), 1);

        // Phase 6.02: a folder of the user's choosing, never the home folder.
        std::fs::remove_file(&file).unwrap();
        let own = dir.join("code/site");
        let c = create_project("Site".into(), Some(own.display().to_string())).unwrap();
        assert_eq!(c.folder, own.display().to_string());
        assert!(own.is_dir());
        assert!(create_project("All".into(), Some(home().display().to_string())).is_err());
        assert!(create_project("Rel".into(), Some("relative/path".into())).is_err());
        // A project Will made keeps its mark when the app changes the list.
        let text = std::fs::read_to_string(&file).unwrap().replacen("\"notes\"", "\"made_by\": \"will\", \"notes\"", 1);
        std::fs::write(&file, text).unwrap();
        rename_project(c.id.clone(), "Site 2".into()).unwrap();
        assert_eq!(saved()["projects"][0]["made_by"], "will");
        // The switch: on until switched off.
        assert!(will_makes_projects());
        set_will_makes_projects(false).unwrap();
        assert!(!will_makes_projects());
        set_will_makes_projects(true).unwrap();
        assert!(will_makes_projects());
        let _ = std::fs::remove_dir_all(&dir);
    }
}
