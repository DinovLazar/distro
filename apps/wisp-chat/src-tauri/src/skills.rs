//! Skills (Phase 4.03): ready-made know-how Will can use. They are Hermes
//! Agent's skills: folders with a SKILL.md under `~/.hermes/skills/`.
//! Three kinds: built in (they come with Hermes), added from a hub, and
//! made by Will (Hermes lets Will write its own when asked). New ones come
//! from the official skills and the community hubs, each safety-scanned by
//! Hermes before it installs (D-4.03-3); a skill the scan has doubts about
//! installs only after the user says so, a dangerous one never.

use std::collections::HashSet;
use std::path::{Path, PathBuf};
use std::time::Duration;

use serde::Serialize;
use serde_json::Value;

use crate::engine::{hermes_home, EngineError};
use crate::hermes;

#[derive(Serialize)]
pub struct Skill {
    name: String,
    description: String,
    /// The folder it sits in ("research", "creative"), or "".
    category: String,
    /// "builtin", "hub" or "will" (made by Will, or by hand).
    origin: &'static str,
    enabled: bool,
}

pub(crate) fn skills_dir() -> PathBuf {
    hermes_home().join("skills")
}

/// `name:` and `description:` from a SKILL.md's front matter.
pub(crate) fn front_matter(text: &str) -> (Option<String>, Option<String>) {
    let mut lines = text.lines();
    if lines.next().map(str::trim) != Some("---") {
        return (None, None);
    }
    let body: Vec<&str> = lines.take_while(|l| l.trim() != "---").collect();
    let value = |key: &str| -> Option<String> {
        let at = body.iter().position(|l| l.starts_with(&format!("{key}:")))?;
        let first = body[at][key.len() + 1..].trim();
        let unquote = |s: &str| s.trim().trim_matches('"').trim_matches('\'').to_string();
        if first.is_empty() || first.starts_with('>') || first.starts_with('|') {
            // A folded or block value on the indented lines after it.
            let more: Vec<&str> = body[at + 1..]
                .iter()
                .take_while(|l| l.starts_with(' ') || l.starts_with('\t') || l.trim().is_empty())
                .map(|l| l.trim())
                .filter(|l| !l.is_empty())
                .collect();
            Some(more.join(" ")).filter(|s| !s.is_empty())
        } else {
            Some(unquote(first)).filter(|s| !s.is_empty())
        }
    };
    (value("name"), value("description"))
}

pub(crate) fn find_skill_files(dir: &Path, out: &mut Vec<PathBuf>, depth: usize) {
    if depth > 5 {
        return;
    }
    let Ok(entries) = std::fs::read_dir(dir) else { return };
    for entry in entries.flatten() {
        let path = entry.path();
        let hidden = entry.file_name().to_string_lossy().starts_with('.');
        if hidden {
            continue;
        }
        if path.is_dir() {
            let skill = path.join("SKILL.md");
            if skill.is_file() {
                out.push(skill);
            } else {
                find_skill_files(&path, out, depth + 1);
            }
        }
    }
}

fn bundled_names(dir: &Path) -> HashSet<String> {
    std::fs::read_to_string(dir.join(".bundled_manifest"))
        .unwrap_or_default()
        .lines()
        .filter_map(|l| l.split(':').next())
        .map(|n| n.trim().to_string())
        .filter(|n| !n.is_empty())
        .collect()
}

fn hub_names(dir: &Path) -> HashSet<String> {
    let text = std::fs::read_to_string(dir.join(".hub/lock.json")).unwrap_or_default();
    let lock: Value = serde_json::from_str(text.trim_start_matches('\u{feff}')).unwrap_or(Value::Null);
    lock.get("installed")
        .and_then(Value::as_object)
        .map(|m| m.keys().cloned().collect())
        .unwrap_or_default()
}

/// One read-change-write of `skills.disabled` at a time (CHB-06). Each
/// `hermes config` call takes a second or more, so two quick switches of
/// different skills would both read the old list and the second write
/// would turn the first skill back on.
static SKILLS_RMW: tokio::sync::Mutex<()> = tokio::sync::Mutex::const_new(());

/// The skills that are switched off, from Hermes's config. Only a key that
/// was never set counts as "none off": anything else Hermes says that isn't
/// a list is an error, so a switch never writes over a list it couldn't read.
async fn disabled() -> Result<Vec<String>, EngineError> {
    let out = hermes::run(&["config", "get", "skills.disabled", "--json"], Duration::from_secs(30)).await?;
    if !out.ok {
        return if out.text.contains("Config key not set") {
            Ok(Vec::new())
        } else {
            Err(EngineError::Failed(hermes::gist(&out.text)))
        };
    }
    // `hermes::json` only looks at lines that start with '[' or '{', so a
    // key set to null is found here.
    let null = || out.text.lines().any(|l| l.trim() == "null");
    match hermes::json(&out.text) {
        Some(Value::Array(list)) => Ok(list.iter().filter_map(Value::as_str).map(str::to_string).collect()),
        None if null() => Ok(Vec::new()),
        _ => Err(EngineError::Failed(hermes::gist(&out.text))),
    }
}

/// Every skill Will has, on or off, by folder.
#[tauri::command]
pub async fn list_skills() -> Result<Vec<Skill>, EngineError> {
    let off: HashSet<String> = disabled().await?.into_iter().collect();
    let dir = skills_dir();
    let (bundled, hub) = (bundled_names(&dir), hub_names(&dir));
    let mut files = Vec::new();
    find_skill_files(&dir, &mut files, 0);
    let mut seen = HashSet::new();
    let mut skills: Vec<Skill> = files
        .into_iter()
        .filter_map(|file| {
            let folder = file.parent()?;
            let text = std::fs::read_to_string(&file).ok()?;
            let (name, description) = front_matter(&text);
            let name = name.unwrap_or_else(|| folder.file_name().unwrap_or_default().to_string_lossy().to_string());
            if !seen.insert(name.clone()) {
                return None;
            }
            let rel = folder.strip_prefix(&dir).ok()?;
            let category = rel
                .parent()
                .map(|p| p.to_string_lossy().replace('/', " / "))
                .unwrap_or_default();
            let dir_name = folder.file_name().unwrap_or_default().to_string_lossy().to_string();
            let origin = if hub.contains(&name) || hub.contains(&dir_name) {
                "hub"
            } else if bundled.contains(&name) || bundled.contains(&dir_name) {
                "builtin"
            } else {
                "will"
            };
            Some(Skill {
                enabled: !off.contains(&name),
                description: description.unwrap_or_default(),
                category,
                origin,
                name,
            })
        })
        .collect();
    skills.sort_by_key(|s| s.name.to_lowercase());
    Ok(skills)
}

fn safe_arg(s: &str) -> Result<&str, EngineError> {
    let s = s.trim();
    if s.is_empty() || s.starts_with('-') || s.contains('\n') {
        Err(EngineError::Failed("That isn't a skill name.".into()))
    } else {
        Ok(s)
    }
}

/// Switch a skill on or off. Will sees the change in its next chat.
#[tauri::command]
pub async fn set_skill_enabled(name: String, enabled: bool) -> Result<(), EngineError> {
    let name = safe_arg(&name)?.to_string();
    let _rmw = SKILLS_RMW.lock().await;
    let mut off = disabled().await?;
    off.retain(|n| n != &name);
    if !enabled {
        off.push(name);
    }
    off.sort();
    let value = serde_json::to_string(&off).map_err(EngineError::failed)?;
    let out = hermes::run(&["config", "set", "skills.disabled", &value], Duration::from_secs(30)).await?;
    if out.ok {
        Ok(())
    } else {
        Err(EngineError::Failed(hermes::gist(&out.text)))
    }
}

/// The skill identifiers the hubs gave in this window's searches (CHB-17).
/// Only those can be added, so a link or a made-up identifier never
/// reaches `hermes skills install` (D-4.03-3: no box to paste any link).
/// Hermes's identifiers come in many shapes (`official/...`, `skills-sh/...`,
/// `@owner/slug`, GitHub paths), so this is a list of what was offered
/// rather than a pattern.
static SEEN: std::sync::OnceLock<std::sync::Mutex<HashSet<String>>> = std::sync::OnceLock::new();
const MAX_SEEN: usize = 500;

fn seen() -> std::sync::MutexGuard<'static, HashSet<String>> {
    SEEN.get_or_init(|| std::sync::Mutex::new(HashSet::new()))
        .lock()
        .unwrap_or_else(|e| e.into_inner())
}

/// Does this point at a web address rather than a hub? Hermes treats a
/// search for `https://site` as "read that site's skill list" (its
/// `well-known` source) and installs a bare `https://…/SKILL.md` (its `url`
/// source): any website, not a hub (CHB-17, D-4.03-3).
/// A search for "http requests" is still fine.
fn is_link(s: &str) -> bool {
    let s = s.trim().to_ascii_lowercase();
    s.contains("://") || ["http:", "https:", "well-known:"].iter().any(|p| s.starts_with(p))
}

/// Hermes sources that read any website instead of a hub.
const LINK_SOURCES: [&str; 2] = ["well-known", "url"];

#[derive(Serialize)]
pub struct HubSkill {
    name: String,
    /// What `hermes skills install` takes.
    identifier: String,
    description: String,
    /// The hub it is on ("official", "skills-sh", "clawhub", ...).
    source: String,
    /// "builtin", "trusted" or "community".
    trust: String,
}

/// Search the official skills and the community hubs.
#[tauri::command]
pub async fn search_skills(query: String) -> Result<Vec<HubSkill>, EngineError> {
    let query = safe_arg(&query)?.to_string();
    if is_link(&query) {
        return Err(EngineError::Failed(
            "Search by name or topic. Wisp adds skills from the skill hubs, not from links.".into(),
        ));
    }
    let out = hermes::run(
        &["skills", "search", &query, "--source", "all", "--limit", "20", "--json"],
        Duration::from_secs(90),
    )
    .await?;
    let Some(Value::Array(rows)) = hermes::json(&out.text) else {
        return Err(EngineError::Failed(if out.ok {
            "The skill hubs didn't answer.".into()
        } else {
            hermes::gist(&out.text)
        }));
    };
    let text = |v: &Value, k: &str| v.get(k).and_then(Value::as_str).unwrap_or("").to_string();
    let found: Vec<HubSkill> = rows
        .iter()
        .map(|r| HubSkill {
            name: text(r, "name"),
            identifier: text(r, "identifier"),
            description: text(r, "description"),
            source: text(r, "source"),
            trust: text(r, "trust_level"),
        })
        .filter(|s| !s.identifier.is_empty())
        // A hub's own listing only: nothing that reads some website (CHB-17).
        .filter(|s| !LINK_SOURCES.contains(&s.source.as_str()) && !is_link(&s.identifier))
        .collect();
    let mut offered = seen();
    if offered.len() + found.len() > MAX_SEEN {
        offered.clear();
    }
    offered.extend(found.iter().map(|s| s.identifier.trim().to_string()));
    drop(offered);
    Ok(found)
}

/// How adding a skill went.
#[derive(Serialize)]
#[serde(tag = "kind", content = "message", rename_all = "kebab-case")]
pub enum Added {
    Installed(String),
    AlreadyThere(String),
    /// The scan found something worth a look: the user may still say yes.
    NeedsOk(String),
    /// The scan found something dangerous: Hermes won't install it.
    Blocked(String),
}

/// Add a skill from a hub. `anyway` is the user's yes after a scan warning.
#[tauri::command]
pub async fn install_skill(identifier: String, anyway: bool) -> Result<Added, EngineError> {
    let id = safe_arg(&identifier)?.to_string();
    // Only what a hub search offered (CHB-17, D-4.03-3). The "add it anyway"
    // after a scan warning uses an identifier from the same search.
    let offered = !id.chars().any(|c| c.is_whitespace() || c.is_control())
        && !is_link(&id)
        && !id.contains("..")
        && seen().contains(&id);
    if !offered {
        return Err(EngineError::Failed(
            "Wisp only adds skills from the skill hubs. Search for it on the Skills page.".into(),
        ));
    }
    let mut args = vec!["skills", "install", id.as_str(), "--yes"];
    if anyway {
        args.push("--force");
    }
    let out = hermes::run(&args, Duration::from_secs(180)).await?;
    // Rich wraps long lines: read it as one line.
    let text = out.text.split_whitespace().collect::<Vec<_>>().join(" ");
    if text.contains("Installed:") {
        return Ok(Added::Installed(id));
    }
    if text.contains("already installed") {
        return Ok(Added::AlreadyThere(id));
    }
    if let Some(at) = text.find("security scan found") {
        // "the security scan found 3 high-risk pattern(s) in '…'. …"
        let found = text[at + "security scan found".len()..]
            .split_whitespace()
            .next()
            .and_then(|n| n.parse::<u32>().ok());
        let what = match found {
            Some(1) => "1 risky pattern".to_string(),
            Some(n) => format!("{n} risky patterns"),
            None => "risky patterns".to_string(),
        };
        return Ok(if text.contains("never installs") {
            Added::Blocked(format!("The safety check found {what} in this skill, so Hermes won't install it."))
        } else {
            Added::NeedsOk(format!("The safety check found {what} in this skill. Only add it if you trust where it comes from."))
        });
    }
    Err(EngineError::Failed(hermes::gist(&text)))
}

/// Remove a skill that came from a hub.
#[tauri::command]
pub async fn remove_skill(name: String) -> Result<(), EngineError> {
    let name = safe_arg(&name)?.to_string();
    let out = hermes::run(&["skills", "uninstall", &name, "--yes"], Duration::from_secs(60)).await?;
    if out.ok {
        Ok(())
    } else {
        Err(EngineError::Failed(hermes::gist(&out.text)))
    }
}
