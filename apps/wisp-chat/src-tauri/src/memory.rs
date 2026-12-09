//! Memory (Phase 4.05): what Will remembers between chats. On by default
//! since Phase 6.03 (D-6.03-4; it was off, D-0.00-6): `wisp-engine-setup`
//! turns it on once in every account (its default step 3).
//!
//! The same switch covers Will's recent memory, `~/Will/Current.md` (Phase
//! 6.03, D-6.03-1): what you and Will did lately, one line per chat, kept by
//! the `wisp-recent` Hermes plugin. The page shows its newest lines
//! (`recent_work`), opens the file, and "Forget everything" empties it too.
//!
//! Will's memory is Hermes Agent's built-in memory, kept on this PC only
//! (D-4.05-3): two short notebooks in `$HERMES_HOME/memories/`, `USER.md`
//! (about you) and `MEMORY.md` (Will's own notes: the computer, how you
//! like things done, what it learned). Entries are joined by a line
//! holding only `§`. With memory on, Will writes them itself (D-4.05-1)
//! and Hermes puts both into the start of every new chat. The switch here
//! is Hermes's `memory.memory_enabled` and `memory.user_profile_enabled`
//! together. Searching old chats is not part of it and stays on
//! (D-4.05-2).
//!
//! Reading and changing the notebooks happens here, on the files, under the
//! same lock file Hermes's own memory tool takes (`<file>.lock`, flock), and
//! with the same atomic replace, so a change never races a note Will is
//! writing at that moment.

use std::fs::{File, OpenOptions};
use std::io::Write;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::io::AsRawFd;
use std::path::{Path, PathBuf};
use std::time::Duration;

use serde::Serialize;
use serde_json::{json, Value};

use crate::backend;
use crate::engine::EngineError;
use crate::hermes;

/// Hermes's `ENTRY_DELIMITER`.
const DELIMITER: &str = "\n§\n";
/// Hermes's default sizes, in characters, when its config says nothing.
const ABOUT_YOU_LIMIT: usize = 1375;
const NOTES_LIMIT: usize = 2200;

#[derive(Clone, Copy, PartialEq, Debug)]
enum Book {
    /// USER.md
    AboutYou,
    /// MEMORY.md
    Notes,
}

impl Book {
    fn parse(id: &str) -> Result<Book, EngineError> {
        match id {
            "you" => Ok(Book::AboutYou),
            "notes" => Ok(Book::Notes),
            _ => Err(EngineError::Failed(format!("Will has no notebook called {id}."))),
        }
    }
    fn file(self) -> &'static str {
        match self {
            Book::AboutYou => "USER.md",
            Book::Notes => "MEMORY.md",
        }
    }
}

fn memories_dir() -> PathBuf {
    crate::engine::hermes_home().join("memories")
}

#[derive(Serialize, Debug)]
pub struct Notebook {
    entries: Vec<String>,
    /// Characters used, counted the way Hermes counts them.
    used: usize,
    limit: usize,
}

#[derive(Serialize, Debug)]
pub struct Memory {
    on: bool,
    about_you: Notebook,
    notes: Notebook,
}

#[cfg(test)]
impl Memory {
    pub(crate) fn on_for_test(&self) -> bool {
        self.on
    }
}

// --- The files -----------------------------------------------------------------

/// Stripped, non-empty, first copy of each: what Hermes loads.
fn parse(raw: &str) -> Vec<String> {
    let mut seen = std::collections::HashSet::new();
    raw.split(DELIMITER)
        .map(str::trim)
        .filter(|e| !e.is_empty())
        .filter(|e| seen.insert(e.to_string()))
        .map(str::to_string)
        .collect()
}

fn used(entries: &[String]) -> usize {
    entries.join(DELIMITER).chars().count()
}

/// A missing file is an empty notebook; one that can't be read is an error,
/// so a change never writes over what couldn't be read.
fn read(path: &Path) -> Result<Vec<String>, EngineError> {
    match std::fs::read_to_string(path) {
        Ok(raw) => Ok(parse(&raw)),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Ok(Vec::new()),
        Err(e) => Err(EngineError::Failed(format!("Couldn't read Will's {}: {e}", path.display()))),
    }
}

/// Hermes's `_file_lock`: an exclusive flock on `<file>.lock`, held until
/// the returned file is dropped.
fn lock(path: &Path) -> Result<File, EngineError> {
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
        .map_err(|e| EngineError::Failed(format!("Couldn't open Will's memory: {e}")))?;
    // SAFETY: a plain flock on a file descriptor we own; it is released
    // when the file closes.
    if unsafe { libc::flock(f.as_raw_fd(), libc::LOCK_EX) } != 0 {
        return Err(EngineError::Failed("Couldn't lock Will's memory.".into()));
    }
    Ok(f)
}

/// Temp file and rename, like Hermes's `atomic_write_text`: Will never
/// reads half a notebook.
fn write(path: &Path, entries: &[String]) -> Result<(), EngineError> {
    let dir = path.parent().unwrap_or(Path::new("."));
    let tmp = dir.join(format!(".mem_wisp_{}", std::process::id()));
    let fail = |e: std::io::Error| EngineError::Failed(format!("Couldn't save Will's memory: {e}"));
    let mut f = OpenOptions::new().write(true).create(true).truncate(true).mode(0o600).open(&tmp).map_err(fail)?;
    f.write_all(entries.join(DELIMITER).as_bytes()).map_err(fail)?;
    f.sync_all().map_err(fail)?;
    std::fs::rename(&tmp, path).map_err(|e| {
        let _ = std::fs::remove_file(&tmp);
        fail(e)
    })
}

/// Lock, read the notebook fresh, change it, save it.
fn change(
    dir: &Path,
    book: Book,
    limit: usize,
    edit: impl FnOnce(&mut Vec<String>) -> Result<(), EngineError>,
) -> Result<Notebook, EngineError> {
    std::fs::create_dir_all(dir).map_err(|e| EngineError::Failed(format!("Couldn't make Will's memory folder: {e}")))?;
    let path = dir.join(book.file());
    let _lock = lock(&path)?;
    let mut entries = read(&path)?;
    let before = used(&entries);
    edit(&mut entries)?;
    let after = used(&entries);
    // Like Hermes: a change may not push a notebook past its size, but one
    // that makes it smaller is always fine (that is how to get back under).
    if after > limit && after > before {
        return Err(EngineError::Failed(format!(
            "That won't fit: this notebook holds {limit} characters and would need {after}. Shorten it, or forget something first."
        )));
    }
    write(&path, &entries)?;
    Ok(Notebook { used: after, entries, limit })
}

/// What someone typed, made into one entry: trimmed, and never holding the
/// line that separates entries.
fn clean(text: &str) -> Result<String, EngineError> {
    let t = text
        .replace("\r\n", "\n")
        .lines()
        .filter(|l| l.trim() != "§")
        .collect::<Vec<_>>()
        .join("\n");
    let t = t.trim().to_string();
    if t.is_empty() {
        return Err(EngineError::Failed("Write something first.".into()));
    }
    Ok(t)
}

fn gone() -> EngineError {
    EngineError::Failed("That memory changed in the meantime. Here is the latest.".into())
}

fn add_in(dir: &Path, book: Book, limit: usize, text: &str) -> Result<Notebook, EngineError> {
    let text = clean(text)?;
    change(dir, book, limit, |entries| {
        if !entries.contains(&text) {
            entries.push(text);
        }
        Ok(())
    })
}

fn replace_in(dir: &Path, book: Book, limit: usize, old: &str, new: &str) -> Result<Notebook, EngineError> {
    let new = clean(new)?;
    change(dir, book, limit, |entries| {
        let i = entries.iter().position(|e| e == old.trim()).ok_or_else(gone)?;
        if entries.iter().enumerate().any(|(j, e)| j != i && *e == new) {
            entries.remove(i);
        } else {
            entries[i] = new;
        }
        Ok(())
    })
}

fn forget_in(dir: &Path, book: Book, limit: usize, old: &str) -> Result<Notebook, EngineError> {
    change(dir, book, limit, |entries| {
        let i = entries.iter().position(|e| e == old.trim()).ok_or_else(gone)?;
        entries.remove(i);
        Ok(())
    })
}

fn forget_all_in(dir: &Path) -> Result<(), EngineError> {
    for book in [Book::AboutYou, Book::Notes] {
        let path = dir.join(book.file());
        if path.exists() {
            let _lock = lock(&path)?;
            write(&path, &[])?;
        }
    }
    Ok(())
}

// --- Hermes's settings -----------------------------------------------------------

struct Settings {
    on: bool,
    about_you_limit: usize,
    notes_limit: usize,
}

fn settings_from(config: &Value) -> Settings {
    let mem = config.get("memory").cloned().unwrap_or(Value::Null);
    let flag = |k: &str| mem.get(k).and_then(Value::as_bool).unwrap_or(true);
    let size = |k: &str, d: usize| mem.get(k).and_then(Value::as_u64).map(|n| n as usize).filter(|n| *n > 0).unwrap_or(d);
    Settings {
        // Hermes's own default is on; Wisp's first config turns it off.
        on: flag("memory_enabled") || flag("user_profile_enabled"),
        about_you_limit: size("user_char_limit", ABOUT_YOU_LIMIT),
        notes_limit: size("memory_char_limit", NOTES_LIMIT),
    }
}

async fn settings() -> Result<Settings, EngineError> {
    Ok(settings_from(&backend::get("/api/config").await?))
}

/// The same settings through Hermes's own command line, `hermes config get
/// memory`, which needs no settings backend.
async fn settings_by_command_line() -> Result<Settings, EngineError> {
    let out = hermes::run(&["config", "get", "memory", "--json"], Duration::from_secs(30)).await?;
    if !out.ok {
        // Nothing about memory in the config: Hermes's own defaults, on.
        return if out.text.contains("Config key not set") {
            Ok(settings_from(&Value::Null))
        } else {
            Err(EngineError::Failed(hermes::gist(&out.text)))
        };
    }
    // `memory: null` reads like no settings at all, so Hermes's defaults too.
    let v = hermes::json(&out.text)
        .or_else(|| out.text.lines().any(|l| l.trim() == "null").then_some(Value::Null))
        .ok_or_else(|| EngineError::Failed(hermes::gist(&out.text)))?;
    Ok(settings_from(&json!({ "memory": v })))
}

fn limit_of(s: &Settings, book: Book) -> usize {
    match book {
        Book::AboutYou => s.about_you_limit,
        Book::Notes => s.notes_limit,
    }
}

fn notebook(dir: &Path, book: Book, limit: usize) -> Result<Notebook, EngineError> {
    let entries = read(&dir.join(book.file()))?;
    Ok(Notebook { used: used(&entries), entries, limit })
}

// --- Commands --------------------------------------------------------------------

/// Whether memory is on, and everything Will remembers.
#[tauri::command]
pub async fn memory() -> Result<Memory, EngineError> {
    // When the settings backend can't start, Hermes's command line says the
    // same, so the page still shows memory and can turn it off (CHB-08).
    let s = match settings().await {
        Ok(s) => s,
        Err(e) => {
            eprintln!("wisp: memory: Will's settings didn't answer ({e:?}); using Hermes's command line");
            settings_by_command_line().await.map_err(|_| e)?
        }
    };
    let dir = memories_dir();
    Ok(Memory {
        on: s.on,
        about_you: notebook(&dir, Book::AboutYou, s.about_you_limit)?,
        notes: notebook(&dir, Book::Notes, s.notes_limit)?,
    })
}

/// Just whether memory is on, for the harness panel (GAP1-11). It reads
/// Hermes's config through its own command line, `hermes config get
/// memory`, so a glance at the panel never starts the much bigger settings
/// backend.
#[tauri::command]
pub async fn memory_on() -> Result<bool, EngineError> {
    Ok(settings_by_command_line().await?.on)
}

/// Memory on or off: both of Hermes's notebooks together. What is already
/// written stays; with memory off Will neither reads nor writes it.
///
/// Off must work even when Hermes's settings backend can't start (CHB-08):
/// then it goes through Hermes's own command line, and the engine restarts
/// so it counts.
#[tauri::command]
pub async fn set_memory(on: bool) -> Result<(), EngineError> {
    let sent = backend::send(
        reqwest::Method::PUT,
        "/api/config",
        json!({"config": {"memory": {"memory_enabled": on, "user_profile_enabled": on}}}),
    )
    .await;
    match sent {
        Ok(_) => Ok(()),
        Err(e) if on => Err(e),
        Err(e) => {
            eprintln!("wisp: memory off: Will's settings didn't answer ({e:?}); using Hermes's command line");
            memory_off_by_command_line().await
        }
    }
}

/// Memory off through `hermes config set`, then an engine restart. Off counts
/// once both notebooks are off; the restart only logs a failure.
async fn memory_off_by_command_line() -> Result<(), EngineError> {
    for key in ["memory.memory_enabled", "memory.user_profile_enabled"] {
        let out = hermes::run(&["config", "set", key, "false"], Duration::from_secs(60)).await?;
        if !out.ok {
            return Err(EngineError::Failed(hermes::gist(&out.text)));
        }
    }
    if let Err(e) = backend::restart_engine().await {
        eprintln!("wisp: couldn't restart Will's engine: {e:?}");
    }
    Ok(())
}

/// Tell Will something to remember.
#[tauri::command]
pub async fn add_memory(book: String, text: String) -> Result<Notebook, EngineError> {
    let book = Book::parse(&book)?;
    let s = settings().await?;
    add_in(&memories_dir(), book, limit_of(&s, book), &text)
}

/// Change one thing Will remembers.
#[tauri::command]
pub async fn change_memory(book: String, old: String, text: String) -> Result<Notebook, EngineError> {
    let book = Book::parse(&book)?;
    let s = settings().await?;
    replace_in(&memories_dir(), book, limit_of(&s, book), &old, &text)
}

/// Forget one thing.
#[tauri::command]
pub async fn forget_memory(book: String, old: String) -> Result<Notebook, EngineError> {
    let book = Book::parse(&book)?;
    let s = settings().await?;
    forget_in(&memories_dir(), book, limit_of(&s, book), &old)
}

/// Forget everything in both notebooks and the list of what you did lately.
/// Old chats, and older weeks in ~/Will/History, are not touched.
#[tauri::command]
pub fn forget_all_memory() -> Result<(), EngineError> {
    forget_all_in(&memories_dir())?;
    forget_recent(&current_md())
}

// --- Recent memory (Phase 6.03) ----------------------------------------------------

fn current_md() -> PathBuf {
    PathBuf::from(std::env::var_os("HOME").unwrap_or_default()).join("Will").join("Current.md")
}

#[derive(Serialize, Debug, PartialEq)]
pub struct RecentLine {
    /// The day's heading, "Wednesday 9 December 2026".
    day: String,
    /// The line without its leading "- " and its chat mark.
    text: String,
}

fn without_comments(line: &str) -> String {
    let mut out = String::new();
    let mut rest = line;
    while let Some(start) = rest.find("<!--") {
        out.push_str(&rest[..start]);
        rest = match rest[start..].find("-->") {
            Some(end) => &rest[start + end + 3..],
            None => "",
        };
    }
    out.push_str(rest);
    out.trim().to_string()
}

/// The newest lines of a Current.md, at most `max`.
fn recent_lines(text: &str, max: usize) -> Vec<RecentLine> {
    let mut out = Vec::new();
    let mut day: Option<String> = None;
    let mut in_comment = false;
    for line in text.lines() {
        let t = line.trim();
        if in_comment {
            in_comment = !t.contains("-->");
            continue;
        }
        if t.starts_with("<!--") && !t.contains("-->") {
            in_comment = true;
            continue;
        }
        if let Some(h) = t.strip_prefix("## ") {
            day = Some(h.trim().to_string());
        } else if let (Some(d), Some(item)) = (&day, t.strip_prefix("- ")) {
            let text = without_comments(item);
            if !text.is_empty() {
                out.push(RecentLine { day: d.clone(), text });
                if out.len() >= max {
                    break;
                }
            }
        }
    }
    out
}

/// Empty the days of a Current.md and keep its header, under the lock the
/// wisp-recent plugin takes (`.Current.md.lock`, flock).
fn forget_recent(path: &Path) -> Result<(), EngineError> {
    if path.is_symlink() || !path.is_file() {
        return Ok(());
    }
    let lock_path = path.with_file_name(".Current.md.lock");
    let f = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW)
        .open(&lock_path)
        .map_err(|e| EngineError::Failed(format!("Couldn't open Will's recent memory: {e}")))?;
    // SAFETY: a plain flock on a file descriptor we own, released on close.
    if unsafe { libc::flock(f.as_raw_fd(), libc::LOCK_EX) } != 0 {
        return Err(EngineError::Failed("Couldn't lock Will's recent memory.".into()));
    }
    let text = std::fs::read_to_string(path).unwrap_or_default();
    let header: String = text
        .lines()
        .take_while(|l| !l.starts_with("## "))
        .collect::<Vec<_>>()
        .join("\n");
    let tmp = path.with_file_name(format!(".Current.md.{}.tmp", std::process::id()));
    let fail = |e: std::io::Error| EngineError::Failed(format!("Couldn't empty Will's recent memory: {e}"));
    std::fs::write(&tmp, header.trim_end().to_string() + "\n").map_err(fail)?;
    std::fs::rename(&tmp, path).map_err(|e| {
        let _ = std::fs::remove_file(&tmp);
        fail(e)
    })
}

/// The newest lines of what you and Will did lately, for the Memory page.
#[tauri::command]
pub fn recent_work() -> Vec<RecentLine> {
    recent_lines(&std::fs::read_to_string(current_md()).unwrap_or_default(), 8)
}

/// Open ~/Will/Current.md in the text editor.
#[tauri::command]
pub fn open_recent_work() -> Result<(), EngineError> {
    let path = current_md();
    if !path.is_file() {
        return Err(EngineError::Failed("There’s nothing in Will’s recent memory yet.".into()));
    }
    tauri_plugin_opener::open_path(&path, None::<&str>)
        .map_err(|e| EngineError::Failed(format!("Couldn’t open the file ({e}).")))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp() -> PathBuf {
        let d = std::env::temp_dir().join(format!("wisp-memory-test-{}-{:?}", std::process::id(), std::thread::current().id()));
        let _ = std::fs::remove_dir_all(&d);
        d
    }

    #[test]
    fn reads_hermes_files() {
        let d = temp();
        std::fs::create_dir_all(&d).unwrap();
        std::fs::write(d.join("USER.md"), "Name is Lazar\n§\n  Likes short answers \n§\n\n§\nName is Lazar").unwrap();
        let n = notebook(&d, Book::AboutYou, 1375).unwrap();
        assert_eq!(n.entries, vec!["Name is Lazar", "Likes short answers"]);
        assert_eq!(n.used, "Name is Lazar\n§\nLikes short answers".chars().count());
        assert!(notebook(&d, Book::Notes, 2200).unwrap().entries.is_empty(), "a missing file is an empty notebook");
        // A bare § inside an entry is not a separator (Hermes splits on the full delimiter).
        std::fs::write(d.join("MEMORY.md"), "price § 5").unwrap();
        assert_eq!(notebook(&d, Book::Notes, 2200).unwrap().entries, vec!["price § 5"]);
    }

    #[test]
    fn adds_changes_and_forgets() {
        let d = temp();
        let n = add_in(&d, Book::Notes, 2200, "  Uses Fedora  ").unwrap();
        assert_eq!(n.entries, vec!["Uses Fedora"]);
        add_in(&d, Book::Notes, 2200, "Uses Fedora").unwrap();
        let n = add_in(&d, Book::Notes, 2200, "Projects live in ~/Projects\n§\nsplit?").unwrap();
        assert_eq!(n.entries, vec!["Uses Fedora", "Projects live in ~/Projects\nsplit?"], "no duplicates, no separator lines");
        assert_eq!(std::fs::read_to_string(d.join("MEMORY.md")).unwrap(), "Uses Fedora\n§\nProjects live in ~/Projects\nsplit?");

        let n = replace_in(&d, Book::Notes, 2200, "Uses Fedora", "Uses Wisp, built on Fedora").unwrap();
        assert_eq!(n.entries[0], "Uses Wisp, built on Fedora");
        assert!(replace_in(&d, Book::Notes, 2200, "Uses Fedora", "x").is_err(), "a changed entry is not guessed");
        assert!(add_in(&d, Book::Notes, 2200, "   ").is_err());

        let n = forget_in(&d, Book::Notes, 2200, "Uses Wisp, built on Fedora").unwrap();
        assert_eq!(n.entries.len(), 1);
        forget_all_in(&d).unwrap();
        assert!(notebook(&d, Book::Notes, 2200).unwrap().entries.is_empty());
        assert!(d.join("MEMORY.md.lock").exists(), "takes Hermes's lock file");
        assert!(!d.join("USER.md").exists(), "forget all leaves a missing notebook missing");
    }

    #[test]
    fn keeps_to_the_size() {
        let d = temp();
        add_in(&d, Book::AboutYou, 20, "twelve chars").unwrap();
        let err = add_in(&d, Book::AboutYou, 20, "more than fits").unwrap_err();
        assert!(format!("{err:?}").contains("won't fit"));
        // Over the size already (written by hand): shrinking still works.
        std::fs::write(d.join("USER.md"), "a very long entry that is over\n§\nsecond").unwrap();
        assert!(forget_in(&d, Book::AboutYou, 20, "second").is_ok());
        assert!(replace_in(&d, Book::AboutYou, 20, "a very long entry that is over", "short").is_ok());
    }

    #[test]
    fn reads_settings() {
        let s = settings_from(&json!({"memory": {"memory_enabled": false, "user_profile_enabled": false, "user_char_limit": 999}}));
        assert!(!s.on);
        assert_eq!((s.about_you_limit, s.notes_limit), (999, NOTES_LIMIT));
        assert!(settings_from(&json!({})).on, "Hermes's own default is on");
        assert!(settings_from(&Value::Null).on, "no memory settings at all: Hermes's default too");
        assert!(Book::parse("../x").is_err());
    }

    #[test]
    fn recent_lines_are_read_newest_first() {
        let text = "# What you and Will did lately\n\n<!--\n## not a day\n- not a line\n-->\n\n\
## Wednesday 9 December 2026\n\n- 14:10 · Cat website (~/Projects/Cat website): added a Contact tab; done. <!-- chat:a1 -->\n\
- 09:00 · Mine\n\n## Tuesday 8 December 2026\n\n- 18:00 · Forest theme; done.\n";
        let lines = recent_lines(text, 2);
        assert_eq!(lines.len(), 2);
        assert_eq!(lines[0].day, "Wednesday 9 December 2026");
        assert_eq!(lines[0].text, "14:10 · Cat website (~/Projects/Cat website): added a Contact tab; done.");
        assert_eq!(lines[1].text, "09:00 · Mine");
        assert_eq!(recent_lines(text, 8).len(), 3);
    }

    #[test]
    fn forgetting_recent_work_keeps_the_header() {
        let dir = std::env::temp_dir().join(format!("wisp-recent-forget-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).unwrap();
        let file = dir.join("Current.md");
        std::fs::write(&file, "# Title\n\n<!-- about -->\n\n## Wednesday 9 December 2026\n\n- 14:10 · x\n").unwrap();
        forget_recent(&file).unwrap();
        assert_eq!(std::fs::read_to_string(&file).unwrap(), "# Title\n\n<!-- about -->\n");
        let _ = std::fs::remove_dir_all(&dir);
    }
}
