//! Undo for the skill Will saves when taught a recording (D-4.07-5, SEC-25).
//!
//! "Teach Will" sends a checked recording to Will, who saves the job as a
//! skill at once (D-4.07-2). Text on screen in a recording could carry
//! instructions nobody meant to give him, so the chat then shows the skill
//! he saved, with View and Undo. Just before the lesson goes, the app keeps
//! a copy of the skill as it is (or notes that there is none) in
//! `~/.local/share/wisp/skill-undo/<token>/`; once the chat has its id, the
//! copy is tied to it. Undo puts that copy back, or removes a new skill.
//! Only folders inside Will's skills folder are ever changed.

use std::path::{Path, PathBuf};
use std::sync::Mutex;

use serde::{Deserialize, Serialize};

use crate::engine::EngineError;
use crate::skills;

/// How many lessons keep their Undo.
const KEEP: usize = 50;

/// One change at a time: two quick clicks must not undo twice.
static LOCK: Mutex<()> = Mutex::new(());

/// One lesson's note, `undo.json` in its folder; the skill as it was sits
/// beside it in `before/`.
#[derive(Serialize, Deserialize)]
struct Entry {
    skill: String,
    /// The chat the lesson went to ("" until it has one).
    #[serde(default)]
    chat: String,
    /// When the lesson went, in milliseconds.
    at: u64,
    /// The skill was there before the lesson.
    existed: bool,
    /// Where it was then, relative to the skills folder.
    #[serde(default)]
    dir: String,
    #[serde(default)]
    undone: bool,
}

/// The skill a chat taught Will, for the card under the chat.
#[derive(Serialize, Debug)]
pub struct TaughtSkill {
    skill: String,
    name: String,
    description: String,
    /// Will saved it in this chat: it is there, and new or changed.
    saved: bool,
    undone: bool,
    /// It was there before (Undo puts the old one back).
    updated: bool,
}

fn store_dir() -> PathBuf {
    let data = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default().join(".local/share"));
    data.join("wisp").join("skill-undo")
}

fn now_ms() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_millis() as u64)
        .unwrap_or(0)
}

/// Hermes's skill names: a lowercase letter or digit first, then also dots,
/// dashes and underscores; 64 at most.
fn valid_skill(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 64
        && name.bytes().enumerate().all(|(i, b)| {
            b.is_ascii_lowercase() || b.is_ascii_digit() || (i > 0 && matches!(b, b'.' | b'_' | b'-'))
        })
}

/// "<milliseconds>-<n>", as `new_slot` makes them.
fn valid_token(token: &str) -> bool {
    !token.is_empty() && token.len() <= 40 && token.bytes().all(|b| b.is_ascii_digit() || b == b'-')
}

fn valid_chat(chat: &str) -> bool {
    !chat.is_empty() && chat.len() <= 200 && !chat.chars().any(char::is_control)
}

fn keep_failed(e: std::io::Error) -> String {
    format!("Couldn’t keep a copy of the skill for Undo ({e}).")
}

/// The store, readable by this user only.
fn private_dir(dir: &Path) -> std::io::Result<()> {
    use std::os::unix::fs::{DirBuilderExt, PermissionsExt};
    if let Some(parent) = dir.parent() {
        std::fs::create_dir_all(parent)?;
    }
    match std::fs::DirBuilder::new().mode(0o700).create(dir) {
        Err(e) if e.kind() != std::io::ErrorKind::AlreadyExists => return Err(e),
        _ => {}
    }
    std::fs::set_permissions(dir, std::fs::Permissions::from_mode(0o700))
}

/// A new, empty folder for one lesson.
fn new_slot(store: &Path, now: u64) -> std::io::Result<(String, PathBuf)> {
    use std::os::unix::fs::DirBuilderExt;
    let mut n = 0;
    loop {
        let token = format!("{now}-{n}");
        let dir = store.join(&token);
        match std::fs::DirBuilder::new().mode(0o700).create(&dir) {
            Ok(()) => return Ok((token, dir)),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists && n < 100 => n += 1,
            Err(e) => return Err(e),
        }
    }
}

/// The folder of the skill named `skill` under `root`, if it has a SKILL.md.
fn locate(root: &Path, skill: &str) -> Option<PathBuf> {
    let mut files = Vec::new();
    skills::find_skill_files(root, &mut files, 0);
    files
        .into_iter()
        .filter_map(|f| f.parent().map(Path::to_path_buf))
        .find(|d| d.file_name().and_then(|n| n.to_str()) == Some(skill))
}

/// A plain copy of a skill's folder. Links are left out: a skill is plain
/// files, and a link could lead anywhere.
fn copy_tree(from: &Path, to: &Path, depth: usize) -> std::io::Result<()> {
    if depth > 8 {
        return Ok(());
    }
    std::fs::create_dir(to)?;
    for entry in std::fs::read_dir(from)? {
        let entry = entry?;
        // file_type() does not follow links.
        let kind = entry.file_type()?;
        let (src, dst) = (entry.path(), to.join(entry.file_name()));
        if kind.is_dir() {
            copy_tree(&src, &dst, depth + 1)?;
        } else if kind.is_file() {
            std::fs::copy(&src, &dst)?;
        }
    }
    Ok(())
}

fn read_entry(dir: &Path) -> Option<Entry> {
    serde_json::from_str(&std::fs::read_to_string(dir.join("undo.json")).ok()?).ok()
}

fn write_entry(dir: &Path, entry: &Entry) -> Result<(), String> {
    let text = serde_json::to_string_pretty(entry).map_err(|e| e.to_string())?;
    // Write beside it, then swap, so a crash never leaves half a file.
    let tmp = dir.join("undo.json.tmp");
    std::fs::write(&tmp, text)
        .and_then(|_| std::fs::rename(&tmp, dir.join("undo.json")))
        .map_err(keep_failed)
}

/// Every lesson's note, with its folder.
fn entries(store: &Path) -> Vec<(PathBuf, Entry)> {
    let Ok(list) = std::fs::read_dir(store) else { return Vec::new() };
    list.flatten()
        .filter(|e| e.file_name().to_str().is_some_and(valid_token))
        .filter_map(|e| {
            let dir = e.path();
            read_entry(&dir).map(|entry| (dir, entry))
        })
        .collect()
}

/// The newest lesson in a chat.
fn newest(store: &Path, chat: &str) -> Option<(PathBuf, Entry)> {
    entries(store)
        .into_iter()
        .filter(|(_, e)| e.chat == chat)
        .max_by(|a, b| (a.1.at, &a.0).cmp(&(b.1.at, &b.0)))
}

/// Keep the newest `keep` lessons.
fn prune(store: &Path, keep: usize) {
    let Ok(list) = std::fs::read_dir(store) else { return };
    let mut all: Vec<(u64, PathBuf)> = list
        .flatten()
        .filter(|e| e.file_name().to_str().is_some_and(valid_token))
        .map(|e| {
            let dir = e.path();
            (read_entry(&dir).map_or(0, |entry| entry.at), dir)
        })
        .collect();
    if all.len() <= keep {
        return;
    }
    all.sort();
    for (_, dir) in &all[..all.len() - keep] {
        let _ = std::fs::remove_dir_all(dir);
    }
}

/// Before the lesson goes: keep the skill as it is now. Gives the token
/// that ties it to the chat later.
fn prepare(root: &Path, store: &Path, skill: &str, now: u64) -> Result<String, String> {
    if !valid_skill(skill) {
        return Err("That isn’t a skill name.".into());
    }
    private_dir(store).map_err(keep_failed)?;
    let (token, dir) = new_slot(store, now).map_err(keep_failed)?;
    let found = locate(root, skill);
    let rel = found
        .as_deref()
        .and_then(|d| d.strip_prefix(root).ok())
        .map(|r| r.to_string_lossy().into_owned())
        .unwrap_or_default();
    let kept = match &found {
        Some(src) => copy_tree(src, &dir.join("before"), 0).map_err(keep_failed),
        None => Ok(()),
    };
    let entry = Entry { skill: skill.into(), chat: String::new(), at: now, existed: found.is_some(), dir: rel, undone: false };
    if let Err(e) = kept.and_then(|_| write_entry(&dir, &entry)) {
        let _ = std::fs::remove_dir_all(&dir);
        return Err(e);
    }
    prune(store, KEEP);
    Ok(token)
}

fn bind(store: &Path, token: &str, chat: &str) -> Result<(), String> {
    if !valid_token(token) || !valid_chat(chat) {
        return Err("That skill’s Undo isn’t there.".into());
    }
    let dir = store.join(token);
    let mut entry = read_entry(&dir).ok_or("That skill’s Undo isn’t there any more.")?;
    entry.chat = chat.to_string();
    write_entry(&dir, &entry)
}

/// How a lesson's skill stands now.
fn state(root: &Path, dir: &Path, entry: &Entry) -> TaughtSkill {
    let text = locate(root, &entry.skill).and_then(|d| std::fs::read_to_string(d.join("SKILL.md")).ok());
    let before = std::fs::read_to_string(dir.join("before").join("SKILL.md")).ok();
    let saved = !entry.undone && text.is_some() && (!entry.existed || text != before);
    let (name, description) = text.as_deref().map(skills::front_matter).unwrap_or((None, None));
    TaughtSkill {
        skill: entry.skill.clone(),
        name: name.unwrap_or_else(|| entry.skill.clone()),
        description: description.unwrap_or_default(),
        saved,
        undone: entry.undone,
        updated: entry.existed,
    }
}

fn taught(root: &Path, store: &Path, chat: &str) -> Option<TaughtSkill> {
    if !valid_chat(chat) {
        return None;
    }
    newest(store, chat).map(|(dir, entry)| state(root, &dir, &entry))
}

/// A later lesson in another chat changed the same skill again, and still
/// stands: undoing this one first would throw that change away.
fn later_change(root: &Path, store: &Path, entry: &Entry) -> bool {
    entries(store)
        .iter()
        .any(|(d, e)| e.skill == entry.skill && e.at > entry.at && !e.chat.is_empty() && state(root, d, e).saved)
}

/// `found` as a real path, if it is a skill folder named `skill` inside the
/// skills folder. A link that leads anywhere else is refused.
fn checked(root: &Path, found: &Path, skill: &str) -> Result<PathBuf, String> {
    let refused = || "That skill isn’t in Will’s skills folder, so it was left alone.".to_string();
    let root = root.canonicalize().map_err(|_| refused())?;
    let target = found.canonicalize().map_err(|_| refused())?;
    let inside = target != root && target.starts_with(&root);
    let named = target.file_name().and_then(|n| n.to_str()) == Some(skill);
    if inside && named && target.join("SKILL.md").is_file() {
        Ok(target)
    } else {
        Err(refused())
    }
}

/// Put the copy in `before` back at `target`. It is copied beside it
/// first, so a failed copy leaves the skill as it is.
fn restore(before: &Path, target: &Path) -> std::io::Result<()> {
    let name = target.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
    // Hidden, so nothing takes it for a skill meanwhile.
    let staging = target.with_file_name(format!(".{name}.wisp-undo"));
    let _ = std::fs::remove_dir_all(&staging);
    if let Err(e) = copy_tree(before, &staging, 0) {
        let _ = std::fs::remove_dir_all(&staging);
        return Err(e);
    }
    std::fs::remove_dir_all(target)?;
    std::fs::rename(&staging, target)
}

fn undo(root: &Path, store: &Path, chat: &str) -> Result<TaughtSkill, String> {
    let (dir, mut entry) = newest(store, chat)
        .filter(|_| valid_chat(chat))
        .ok_or("There’s no skill to undo in this chat.")?;
    if entry.undone {
        return Ok(state(root, &dir, &entry));
    }
    if later_change(root, store, &entry) {
        return Err("Will changed this skill again in a later chat. Undo it there first.".into());
    }
    let failed = |e: std::io::Error| format!("Couldn’t undo the skill ({e}).");
    match (entry.existed, locate(root, &entry.skill)) {
        (false, Some(found)) => {
            let target = checked(root, &found, &entry.skill)?;
            std::fs::remove_dir_all(&target).map_err(failed)?;
        }
        (true, Some(found)) => {
            let target = checked(root, &found, &entry.skill)?;
            restore(&dir.join("before"), &target).map_err(failed)?;
        }
        // A new skill that isn't there: nothing to remove.
        (false, None) => {}
        (true, None) => return Err("The skill isn’t there any more.".into()),
    }
    entry.undone = true;
    write_entry(&dir, &entry)?;
    Ok(state(root, &dir, &entry))
}

/// The skill's folder now, for View.
fn taught_folder(root: &Path, store: &Path, chat: &str) -> Result<PathBuf, String> {
    let (_, entry) = newest(store, chat)
        .filter(|_| valid_chat(chat))
        .ok_or("There’s no skill from this chat.")?;
    locate(root, &entry.skill).ok_or_else(|| "The skill isn’t there any more.".to_string())
}

/// Keep the skill as it is, just before a lesson goes to Will.
#[tauri::command]
pub async fn prepare_skill_undo(skill: String) -> Result<String, EngineError> {
    let _one = LOCK.lock().unwrap_or_else(|e| e.into_inner());
    prepare(&skills::skills_dir(), &store_dir(), &skill, now_ms()).map_err(EngineError::Failed)
}

/// Tie the copy to the chat the lesson went to.
#[tauri::command]
pub async fn bind_skill_undo(token: String, chat: String) -> Result<(), EngineError> {
    let _one = LOCK.lock().unwrap_or_else(|e| e.into_inner());
    bind(&store_dir(), &token, &chat).map_err(EngineError::Failed)
}

/// The skill this chat taught Will, if it taught one.
#[tauri::command]
pub async fn taught_skill(chat: String) -> Result<Option<TaughtSkill>, EngineError> {
    Ok(taught(&skills::skills_dir(), &store_dir(), &chat))
}

/// Take the skill back: the old one returns, or a new one goes.
#[tauri::command]
pub async fn undo_taught_skill(chat: String) -> Result<TaughtSkill, EngineError> {
    let _one = LOCK.lock().unwrap_or_else(|e| e.into_inner());
    undo(&skills::skills_dir(), &store_dir(), &chat).map_err(EngineError::Failed)
}

/// Show the skill's folder in Files.
#[tauri::command]
pub async fn open_taught_skill(chat: String) -> Result<(), EngineError> {
    let folder = taught_folder(&skills::skills_dir(), &store_dir(), &chat).map_err(EngineError::Failed)?;
    tauri_plugin_opener::open_path(&folder, None::<&str>)
        .map_err(|e| EngineError::Failed(format!("Couldn’t open the folder ({e}).")))
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A skills folder and an undo store of the test's own.
    fn scratch(name: &str) -> (PathBuf, PathBuf) {
        let base = std::env::temp_dir().join(format!("wisp-taught-test-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&base);
        let (root, store) = (base.join("skills"), base.join("undo"));
        std::fs::create_dir_all(&root).unwrap();
        (root, store)
    }

    fn write_skill(root: &Path, rel: &str, description: &str) {
        let dir = root.join(rel);
        std::fs::create_dir_all(&dir).unwrap();
        let name = dir.file_name().unwrap().to_string_lossy().to_string();
        std::fs::write(dir.join("SKILL.md"), format!("---\nname: {name}\ndescription: {description}\n---\n# Steps\n"))
            .unwrap();
    }

    #[test]
    fn undo_removes_a_new_skill() {
        let (root, store) = scratch("new");
        let token = prepare(&root, &store, "send-report", 1000).unwrap();
        bind(&store, &token, "wisp-1").unwrap();
        // Nothing saved yet: no card.
        assert!(!taught(&root, &store, "wisp-1").unwrap().saved);
        write_skill(&root, "office/send-report", "Sends the weekly report.");
        let t = taught(&root, &store, "wisp-1").unwrap();
        assert!(t.saved && !t.updated && !t.undone);
        assert_eq!((t.name.as_str(), t.description.as_str()), ("send-report", "Sends the weekly report."));
        let t = undo(&root, &store, "wisp-1").unwrap();
        assert!(t.undone && !t.saved);
        assert!(!root.join("office/send-report").exists());
        assert!(root.join("office").is_dir());
        assert!(taught(&root, &store, "another-chat").is_none());
        // A second Undo changes nothing.
        assert!(undo(&root, &store, "wisp-1").unwrap().undone);
    }

    #[test]
    fn undo_puts_a_retaught_skill_back() {
        let (root, store) = scratch("again");
        write_skill(&root, "send-report", "The old way.");
        std::fs::create_dir_all(root.join("send-report/scripts")).unwrap();
        std::fs::write(root.join("send-report/scripts/run.sh"), "echo old\n").unwrap();
        let old = std::fs::read_to_string(root.join("send-report/SKILL.md")).unwrap();
        let token = prepare(&root, &store, "send-report", 1000).unwrap();
        bind(&store, &token, "wisp-2").unwrap();
        // Unchanged so far: nothing to show.
        assert!(!taught(&root, &store, "wisp-2").unwrap().saved);
        write_skill(&root, "send-report", "The new way.");
        std::fs::write(root.join("send-report/notes.md"), "new\n").unwrap();
        let t = taught(&root, &store, "wisp-2").unwrap();
        assert!(t.saved && t.updated);
        let t = undo(&root, &store, "wisp-2").unwrap();
        assert!(t.undone && t.updated && !t.saved);
        assert_eq!(std::fs::read_to_string(root.join("send-report/SKILL.md")).unwrap(), old);
        assert!(root.join("send-report/scripts/run.sh").is_file());
        assert!(!root.join("send-report/notes.md").exists());
        assert!(!root.join(".send-report.wisp-undo").exists());
    }

    #[test]
    fn a_skill_outside_the_folder_is_left_alone() {
        let (root, store) = scratch("outside");
        let base = root.parent().unwrap().to_path_buf();
        write_skill(&base, "elsewhere/send-report", "Somewhere else.");
        let token = prepare(&root, &store, "send-report", 1000).unwrap();
        bind(&store, &token, "wisp-3").unwrap();
        // A link in the skills folder that leads outside it.
        std::os::unix::fs::symlink(base.join("elsewhere/send-report"), root.join("send-report")).unwrap();
        assert!(undo(&root, &store, "wisp-3").is_err());
        assert!(base.join("elsewhere/send-report/SKILL.md").is_file());
        assert!(!taught(&root, &store, "wisp-3").unwrap().undone);
    }

    #[test]
    fn a_later_lesson_is_undone_first() {
        let (root, store) = scratch("later");
        let first = prepare(&root, &store, "send-report", 1000).unwrap();
        bind(&store, &first, "wisp-a").unwrap();
        write_skill(&root, "send-report", "First.");
        let second = prepare(&root, &store, "send-report", 2000).unwrap();
        bind(&store, &second, "wisp-b").unwrap();
        write_skill(&root, "send-report", "Second.");
        assert!(undo(&root, &store, "wisp-a").is_err());
        undo(&root, &store, "wisp-b").unwrap();
        assert_eq!(taught(&root, &store, "wisp-a").unwrap().description, "First.");
        undo(&root, &store, "wisp-a").unwrap();
        assert!(!root.join("send-report").exists());
    }

    #[test]
    fn bad_names_are_refused() {
        let (root, store) = scratch("names");
        let long = "a".repeat(65);
        for bad in ["", "../x", "a/b", "-x", ".hidden", "Big", "a b", long.as_str()] {
            assert!(prepare(&root, &store, bad, 1000).is_err(), "{bad}");
        }
        assert!(valid_skill("send-the-weekly-report") && valid_skill("v1.2_x") && valid_skill(&"a".repeat(64)));
        let token = prepare(&root, &store, "send-report", 1000).unwrap();
        assert!(bind(&store, "../x", "wisp-1").is_err());
        assert!(bind(&store, &token, "").is_err());
        assert!(bind(&store, &token, "two\nlines").is_err());
        assert!(undo(&root, &store, "").is_err());
    }

    #[test]
    fn only_the_newest_lessons_keep_undo() {
        let (root, store) = scratch("prune");
        for n in 0..KEEP as u64 + 3 {
            prepare(&root, &store, "send-report", 1000 + n).unwrap();
        }
        assert_eq!(std::fs::read_dir(&store).unwrap().count(), KEEP);
        assert!(!store.join("1000-0").exists());
        assert!(store.join(format!("{}-0", 1002 + KEEP as u64)).exists());
    }
}
