//! Skills (D-5.01-7): the same official and community hubs as the Wisp
//! app's Skills page, through the Hermes Skills Index (one JSON catalog of
//! every hub, rebuilt daily by Nous Research). On Wisp, or wherever Hermes
//! Agent is installed, Download goes through `hermes skills install`, which
//! safety-scans the skill first: a "caution" result asks, a "dangerous" one
//! never installs. Elsewhere Download saves the skill's folder where the
//! user picks (D-5.02-5): only official and trusted skills, since there is
//! no scan to run there.

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime};

use serde::{Deserialize, Serialize};
use serde_json::Value;
use tokio::sync::OnceCell;

use crate::error::{Result, StoreError};
use crate::model::{Card, Done};
use crate::{hermes, net, platform};

const INDEX_URL: &str = "https://hermes-agent.nousresearch.com/docs/api/skills-index.json";
const FRESH: Duration = Duration::from_secs(6 * 3600);

#[derive(Deserialize, Serialize, Clone, Debug, Default)]
#[serde(default)]
pub struct Entry {
    pub name: String,
    pub description: String,
    pub source: String,
    pub identifier: String,
    /// "builtin", "trusted" or "community"
    pub trust_level: String,
    pub repo: String,
    pub path: String,
    pub tags: Vec<String>,
    pub resolved_github_id: Option<String>,
    pub extra: Value,
}

#[derive(Deserialize, Default)]
#[serde(default)]
struct Index {
    skills: Vec<Entry>,
}

fn home() -> PathBuf {
    std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default()
}

fn hermes_home() -> PathBuf {
    std::env::var_os("HERMES_HOME").map(PathBuf::from).unwrap_or_else(|| home().join(".hermes"))
}

/// Hermes keeps its own copy of the index; the store's copy is next to it.
fn cache_files() -> (PathBuf, PathBuf) {
    let cache = std::env::var_os("XDG_CACHE_HOME").map(PathBuf::from).unwrap_or_else(|| home().join(".cache"));
    (hermes_home().join("skills/.hub/index-cache/hermes-index.json"), cache.join("wisp-store/skills-index.json"))
}

fn age(p: &Path) -> Option<Duration> {
    std::fs::metadata(p).ok()?.modified().ok().and_then(|m| SystemTime::now().duration_since(m).ok())
}

fn read(p: &Path) -> Option<Vec<Entry>> {
    let text = std::fs::read_to_string(p).ok()?;
    let index: Index = serde_json::from_str(text.trim_start_matches('\u{feff}')).ok()?;
    (!index.skills.is_empty()).then_some(index.skills)
}

async fn load() -> Vec<Entry> {
    if let Some(p) = std::env::var_os("WISP_STORE_SKILLS_INDEX") {
        return read(Path::new(&p)).unwrap_or_default();
    }
    let (theirs, ours) = cache_files();
    for p in [&theirs, &ours] {
        if age(p).is_some_and(|a| a < FRESH) {
            if let Some(list) = read(p) {
                return list;
            }
        }
    }
    if let Ok(bytes) = net::get_bytes(INDEX_URL, "The skills index").await {
        if let Ok(index) = serde_json::from_slice::<Index>(&bytes) {
            if !index.skills.is_empty() {
                if let Some(dir) = ours.parent() {
                    let _ = std::fs::create_dir_all(dir);
                    let _ = std::fs::write(&ours, &bytes);
                }
                return index.skills;
            }
        }
    }
    // Offline: an old copy is better than nothing.
    read(&theirs).or_else(|| read(&ours)).unwrap_or_default()
}

/// Hermes sources that read any website instead of a hub (CHB-17).
const LINK_SOURCES: [&str; 2] = ["well-known", "url"];

/// Does this point at a web address rather than a hub? Hermes installs a
/// `well-known:https://…` identifier from that website's own skill list and
/// a bare `https://…/SKILL.md` from anywhere: any website, not a hub
/// (CHB-17, D-4.03-3).
fn is_link(s: &str) -> bool {
    let s = s.trim().to_ascii_lowercase();
    s.contains("://") || ["http:", "https:", "well-known:"].iter().any(|p| s.starts_with(p))
}

/// A hub's own listing: nothing some website serves (CHB-17). Hermes's
/// index builder crawls its `well-known` source too, so such rows can be in
/// the index; they are left out rather than offered and then refused.
fn from_hub(e: &Entry) -> bool {
    !e.identifier.is_empty() && !LINK_SOURCES.contains(&e.source.as_str()) && !is_link(&e.identifier)
}

/// The index as the store offers it: hub skills only (CHB-17).
async fn load_hub() -> Vec<Entry> {
    load().await.into_iter().filter(|e| from_hub(e)).collect()
}

static INDEX: OnceCell<Vec<Entry>> = OnceCell::const_new();

async fn index() -> Result<&'static [Entry]> {
    let list = INDEX.get_or_init(load_hub).await;
    if list.is_empty() {
        Err(StoreError::Offline("The skills index didn't answer. Check the internet connection.".into()))
    } else {
        Ok(list)
    }
}

fn provider(e: &Entry) -> String {
    e.extra.get("provider").and_then(Value::as_str).unwrap_or("").to_lowercase()
}

/// The hub a skill is from, as people know it.
pub fn hub_name(source: &str) -> &'static str {
    match source {
        "official" => "Hermes official",
        "skills.sh" | "skills-sh" => "skills.sh",
        "clawhub" => "ClawHub",
        "lobehub" => "LobeHub",
        "github" => "GitHub",
        "browse.sh" | "browse-sh" => "browse.sh",
        "well-known" => "A website",
        _ => "Skills hub",
    }
}

fn card(e: &Entry) -> Card {
    Card {
        kind: "skill",
        id: e.identifier.clone(),
        name: e.name.clone(),
        summary: e.description.clone(),
        icon: String::new(),
        source: "hub",
        by: hub_name(&e.source).to_string(),
        verified: e.trust_level == "builtin" || e.trust_level == "trusted",
    }
}

/// Hermes's own ranking: exact name, name prefix, provider, whole word,
/// name substring, then anything else that mentions it.
pub fn search_in(list: &[Entry], query: &str, limit: usize) -> Vec<Entry> {
    let q = query.trim().to_lowercase();
    if q.is_empty() {
        return list.iter().take(limit).cloned().collect();
    }
    let mut scored: Vec<(usize, usize, &Entry)> = list
        .iter()
        .enumerate()
        .filter_map(|(i, e)| {
            let name = e.name.to_lowercase();
            let prov = provider(e);
            let hay = format!(
                "{name} {} {} {} {prov}",
                e.description.to_lowercase(),
                e.tags.iter().map(|t| t.to_lowercase()).collect::<Vec<_>>().join(" "),
                e.identifier.to_lowercase()
            );
            if !hay.contains(&q) {
                return None;
            }
            let ranks = [
                name == q,
                name.starts_with(&q),
                prov == q,
                name.split(|c: char| !c.is_alphanumeric()).any(|w| w == q),
                name.contains(&q),
                true,
            ];
            Some((ranks.iter().position(|r| *r).unwrap_or(5), i, e))
        })
        .collect();
    scored.sort_by_key(|(rank, i, e)| (*rank, trust_rank(&e.trust_level), *i));
    scored.into_iter().take(limit).map(|(_, _, e)| e.clone()).collect()
}

fn trust_rank(t: &str) -> u8 {
    match t {
        "builtin" => 0,
        "trusted" => 1,
        _ => 2,
    }
}

#[derive(Serialize)]
pub struct SkillsHome {
    pub official: Vec<Card>,
    pub trusted: Vec<Card>,
    pub community: Vec<Card>,
}

#[tauri::command]
pub async fn skills_home() -> Result<SkillsHome> {
    let list = index().await?;
    let take = |f: &dyn Fn(&Entry) -> bool| list.iter().filter(|e| f(e)).take(18).map(card).collect::<Vec<_>>();
    Ok(SkillsHome {
        official: take(&|e| e.source == "official"),
        trusted: take(&|e| e.source != "official" && e.trust_level != "community"),
        community: take(&|e| e.trust_level == "community"),
    })
}

#[tauri::command]
pub async fn search_skills(query: String) -> Result<Vec<Card>> {
    Ok(search_in(index().await?, &query, 40).iter().map(card).collect())
}

#[derive(Serialize)]
pub struct SkillDetails {
    pub identifier: String,
    pub name: String,
    pub description: String,
    pub hub: String,
    pub trust: String,
    pub tags: Vec<String>,
    /// Where it lives on GitHub, for "See its files".
    pub link: String,
    /// What it teaches: the SKILL.md, without its front matter.
    pub text: String,
    /// The licence its SKILL.md names, if any.
    pub license: String,
}

fn github_id(e: &Entry) -> Option<String> {
    e.resolved_github_id
        .clone()
        .filter(|s| !s.is_empty())
        .or_else(|| (!e.repo.is_empty() && !e.path.is_empty()).then(|| format!("{}/{}", e.repo.trim_end_matches('/'), e.path.trim_matches('/'))))
}

/// owner/repo/path → (owner/repo, path)
fn split_github(id: &str) -> Option<(String, String)> {
    let mut parts = id.splitn(3, '/');
    let (owner, repo) = (parts.next()?, parts.next()?);
    Some((format!("{owner}/{repo}"), parts.next().unwrap_or("").trim_matches('/').to_string()))
}

/// The front matter's licence, and the text after it.
pub fn split_front_matter(text: &str) -> (String, String) {
    let t = text.trim_start_matches('\u{feff}');
    let Some(rest) = t.strip_prefix("---") else { return (String::new(), t.to_string()) };
    let Some(end) = rest.find("\n---") else { return (String::new(), t.to_string()) };
    let front = &rest[..end];
    let body = rest[end + 4..].trim_start_matches(['-', '\n', '\r']).to_string();
    let license = front
        .lines()
        .find_map(|l| l.trim().strip_prefix("license:"))
        .map(|v| v.trim().trim_matches('"').trim_matches('\'').to_string())
        .unwrap_or_default();
    (license, body)
}

async fn find(identifier: &str) -> Result<Entry> {
    index()
        .await?
        .iter()
        .find(|e| e.identifier == identifier)
        .cloned()
        .ok_or_else(|| StoreError::Failed("The hubs don't list this skill any more.".into()))
}

async fn default_branch(repo: &str) -> String {
    let url = format!("https://api.github.com/repos/{repo}");
    net::get_json::<Value>(&url, "GitHub")
        .await
        .ok()
        .and_then(|v| v.get("default_branch").and_then(Value::as_str).map(str::to_string))
        .unwrap_or_else(|| "main".into())
}

#[tauri::command]
pub async fn skill_details(identifier: String) -> Result<SkillDetails> {
    let e = find(&identifier).await?;
    let gh = github_id(&e);
    let (mut text, mut license, mut link) = (String::new(), String::new(), String::new());
    if let Some((repo, path)) = gh.as_deref().and_then(split_github) {
        let branch = default_branch(&repo).await;
        link = format!("https://github.com/{repo}/tree/{branch}/{path}");
        let raw = format!("https://raw.githubusercontent.com/{repo}/{branch}/{}SKILL.md", if path.is_empty() { String::new() } else { format!("{path}/") });
        if let Ok(bytes) = net::get_bytes(&raw, "GitHub").await {
            let (l, body) = split_front_matter(&String::from_utf8_lossy(&bytes));
            license = l;
            text = body.chars().take(6000).collect();
        }
    }
    Ok(SkillDetails {
        identifier: e.identifier.clone(),
        name: e.name.clone(),
        description: e.description.clone(),
        hub: hub_name(&e.source).to_string(),
        trust: e.trust_level.clone(),
        tags: e.tags.clone(),
        link,
        text,
        license,
    })
}

/// Hub-installed skills: name → identifier, from Hermes's lock file.
pub fn installed_map() -> HashMap<String, String> {
    let text = std::fs::read_to_string(hermes_home().join("skills/.hub/lock.json")).unwrap_or_default();
    let lock: Value = serde_json::from_str(text.trim_start_matches('\u{feff}')).unwrap_or(Value::Null);
    lock.get("installed")
        .and_then(Value::as_object)
        .map(|m| {
            m.iter()
                .map(|(name, v)| (name.clone(), v.get("identifier").and_then(Value::as_str).unwrap_or("").to_string()))
                .collect()
        })
        .unwrap_or_default()
}

#[tauri::command]
pub async fn skill_installed(identifier: String) -> bool {
    installed_map().values().any(|id| id == &identifier)
}

/// How adding a skill went.
#[derive(Serialize)]
#[serde(tag = "kind", content = "message", rename_all = "kebab-case")]
pub enum Added {
    Installed(String),
    /// Saved as a folder (no Hermes here): the path.
    Saved(String),
    /// The safety check found something: the user may still say yes.
    NeedsOk(String),
    /// The safety check found something dangerous: never installed.
    Blocked(String),
}

fn safe_arg(s: &str) -> Result<&str> {
    let s = s.trim();
    if s.is_empty() || s.starts_with('-') || s.contains('\n') {
        Err(StoreError::Failed("That isn't a skill.".into()))
    } else {
        Ok(s)
    }
}

/// May this identifier be added? Only a skill the store's Skills Index lists
/// from a hub: never a link, a made-up identifier, spaces, control characters
/// or ".." (CHB-17, D-4.03-3). Hermes's identifiers come in many shapes
/// (`official/...`, `skills-sh/...`, `@owner/slug`, bare slugs, GitHub
/// paths), so this is the index's own list rather than a pattern.
fn installable(list: &[Entry], id: &str) -> bool {
    !id.chars().any(|c| c.is_whitespace() || c.is_control())
        && !is_link(id)
        && !id.contains("..")
        && list.iter().any(|e| e.identifier == id && from_hub(e))
}

/// Read what `hermes skills install` printed (same rules as the Skills page).
pub fn install_result(id: &str, text: &str) -> Result<Added> {
    let text = text.split_whitespace().collect::<Vec<_>>().join(" ");
    if text.contains("Installed:") || text.contains("already installed") {
        return Ok(Added::Installed(id.to_string()));
    }
    if let Some(at) = text.find("security scan found") {
        let found = text[at + "security scan found".len()..].split_whitespace().next().and_then(|n| n.parse::<u32>().ok());
        let what = match found {
            Some(1) => "1 risky pattern".to_string(),
            Some(n) => format!("{n} risky patterns"),
            None => "risky patterns".to_string(),
        };
        return Ok(if text.contains("never installs") {
            Added::Blocked(format!("The safety check found {what} in this skill, so it won't be installed."))
        } else {
            Added::NeedsOk(format!("The safety check found {what} in this skill. Only add it if you trust where it comes from."))
        });
    }
    Err(StoreError::Failed(hermes::gist(&text)))
}

/// Download a skill. With Hermes here: scanned and added to the agent.
/// Without: its folder saved into `folder` (official and trusted only).
#[tauri::command]
pub async fn install_skill(identifier: String, anyway: bool, folder: Option<String>) -> Result<Added> {
    let id = safe_arg(&identifier)?.to_string();
    // Only what the Skills Index lists from a hub, with Hermes here or not,
    // and for "Add anyway" (--force) too (CHB-17, D-4.03-3).
    if !installable(index().await?, &id) {
        return Err(StoreError::Failed("Wisp Store only adds skills the skill hubs list. Search the store for it.".into()));
    }
    if platform::get().await.hermes {
        let mut args = vec!["skills", "install", id.as_str(), "--yes"];
        if anyway {
            args.push("--force");
        }
        let out = hermes::run(&args, Duration::from_secs(180)).await?;
        return install_result(&id, &out.text);
    }
    let folder = folder.ok_or_else(|| StoreError::Failed("Pick a folder to save the skill in.".into()))?;
    save_folder(&id, Path::new(&folder)).await.map(|p| Added::Saved(p.to_string_lossy().to_string()))
}

/// The skill's own folder name, safe as a path part.
fn folder_name(e: &Entry) -> String {
    let base = e.path.rsplit('/').next().filter(|s| !s.is_empty()).unwrap_or(&e.name);
    let clean: String = base.chars().map(|c| if c.is_alphanumeric() || c == '-' || c == '_' || c == '.' { c } else { '-' }).collect();
    let clean = clean.trim_matches('.').to_string();
    if clean.is_empty() { "skill".into() } else { clean }
}

async fn save_folder(identifier: &str, into: &Path) -> Result<PathBuf> {
    let e = find(identifier).await?;
    if e.trust_level == "community" {
        return Err(StoreError::Unavailable(
            "Community skills are only added through Will's safety check, and Will isn't on this computer. Use Send to agent to copy a prompt instead.".into(),
        ));
    }
    let (repo, path) = github_id(&e)
        .as_deref()
        .and_then(split_github)
        .ok_or_else(|| StoreError::Failed("This skill doesn't say where its files are.".into()))?;
    let branch = default_branch(&repo).await;
    let tree: Value = net::get_json(&format!("https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1"), "GitHub").await?;
    let prefix = if path.is_empty() { String::new() } else { format!("{path}/") };
    let files: Vec<String> = tree
        .get("tree")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter(|t| t.get("type").and_then(Value::as_str) == Some("blob"))
        .filter_map(|t| t.get("path").and_then(Value::as_str))
        .filter(|p| p.starts_with(&prefix))
        .map(str::to_string)
        .take(200)
        .collect();
    if !files.iter().any(|f| f == &format!("{prefix}SKILL.md")) {
        return Err(StoreError::Failed("Couldn't find this skill's files on GitHub.".into()));
    }
    let target = into.join(folder_name(&e));
    for file in &files {
        let rel = &file[prefix.len()..];
        if rel.split('/').any(|part| part == ".." || part.is_empty()) {
            continue;
        }
        let bytes = net::get_bytes(&format!("https://raw.githubusercontent.com/{repo}/{branch}/{file}"), "GitHub").await?;
        let dest = target.join(rel);
        if let Some(dir) = dest.parent() {
            tokio::fs::create_dir_all(dir).await.map_err(StoreError::failed)?;
        }
        tokio::fs::write(&dest, bytes).await.map_err(StoreError::failed)?;
    }
    Ok(target)
}

#[tauri::command]
pub async fn remove_skill(identifier: String) -> Result<Done> {
    let name = installed_map()
        .into_iter()
        .find(|(_, id)| id == &identifier)
        .map(|(n, _)| n)
        .ok_or_else(|| StoreError::Failed("It isn't installed any more.".into()))?;
    let name = safe_arg(&name)?.to_string();
    let out = hermes::run(&["skills", "uninstall", &name, "--yes"], Duration::from_secs(60)).await?;
    if out.ok {
        Ok(Done::default())
    } else {
        Err(StoreError::Failed(hermes::gist(&out.text)))
    }
}

/// Installed hub skills as cards, for the Installed page.
pub async fn installed_cards() -> Vec<Card> {
    let map = installed_map();
    if map.is_empty() {
        return Vec::new();
    }
    let list = index().await.unwrap_or(&[]);
    let mut out: Vec<Card> = map
        .into_iter()
        .map(|(name, id)| match list.iter().find(|e| e.identifier == id) {
            Some(e) => card(e),
            None => Card { kind: "skill", id: id.clone(), name, source: "hub", ..Default::default() },
        })
        .collect();
    out.sort_by_key(|c| c.name.to_lowercase());
    out
}

/// Names of hub skills with an update, from `hermes skills check`'s table.
pub fn parse_check(text: &str) -> Vec<String> {
    text.lines()
        .filter(|l| l.contains("update_available"))
        .filter_map(|l| {
            l.split(|c| c == '│' || c == '|' || c == '┃')
                .map(str::trim)
                .find(|cell| !cell.is_empty())
                .map(str::to_string)
        })
        .collect()
}

pub async fn updates() -> Result<Vec<String>> {
    if !platform::get().await.hermes || installed_map().is_empty() {
        return Ok(Vec::new());
    }
    match hermes::run(&["skills", "check"], Duration::from_secs(120)).await {
        Ok(out) if out.ok => Ok(parse_check(&out.text)),
        Ok(out) => Err(StoreError::Failed(hermes::gist(&out.text))),
        Err(e) => Err(e),
    }
}

pub async fn update(name: Option<&str>) -> Result<Done> {
    let mut args = vec!["skills", "update"];
    if let Some(n) = name {
        args.push(safe_arg(n)?);
    }
    let out = hermes::run(&args, Duration::from_secs(300)).await?;
    if out.ok {
        Ok(Done::default())
    } else {
        Err(StoreError::Failed(hermes::gist(&out.text)))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn e(name: &str, desc: &str, trust: &str) -> Entry {
        Entry { name: name.into(), description: desc.into(), identifier: format!("x/{name}"), trust_level: trust.into(), ..Default::default() }
    }

    #[test]
    fn ranking() {
        let list = vec![e("pdf-tools", "work with PDF files", "community"), e("docs", "make a pdf", "trusted"), e("pdf", "PDFs", "community")];
        let found: Vec<String> = search_in(&list, "pdf", 10).into_iter().map(|e| e.name).collect();
        assert_eq!(found, vec!["pdf", "pdf-tools", "docs"]);
        assert!(search_in(&list, "nothing-like-it", 10).is_empty());
    }

    #[test]
    fn front_matter() {
        let (lic, body) = split_front_matter("---\nname: x\nlicense: MIT\n---\n# Hello\nText");
        assert_eq!(lic, "MIT");
        assert!(body.starts_with("# Hello"));
        let (lic, body) = split_front_matter("# No front matter");
        assert_eq!(lic, "");
        assert_eq!(body, "# No front matter");
    }

    #[test]
    fn install_outputs() {
        assert!(matches!(install_result("a", "  Installed: a  "), Ok(Added::Installed(_))));
        assert!(matches!(
            install_result("a", "the security scan found 3 high-risk pattern(s) in 'a'. Hermes never installs dangerous skills."),
            Ok(Added::Blocked(_))
        ));
        assert!(matches!(install_result("a", "the security scan found 1 caution pattern. Re-run with --force"), Ok(Added::NeedsOk(_))));
    }

    #[test]
    fn check_table() {
        let t = "┃ Name ┃ Source ┃ Status ┃\n│ pdf-tools │ skills.sh │ update_available │\n│ docs │ official │ up_to_date │\n";
        assert_eq!(parse_check(t), vec!["pdf-tools"]);
    }

    #[test]
    fn github_paths() {
        assert_eq!(split_github("anthropics/skills/skills/pdf"), Some(("anthropics/skills".into(), "skills/pdf".into())));
        assert_eq!(split_github("me/one-skill"), Some(("me/one-skill".into(), "".into())));
        let entry = Entry { path: "skills/pdf-tools".into(), name: "PDF".into(), ..Default::default() };
        assert_eq!(folder_name(&entry), "pdf-tools");
    }

    #[test]
    fn hub_skills_only() {
        // CHB-17, D-4.03-3: only what the index lists from a hub, never a link.
        let entry = |source: &str, identifier: &str| Entry { source: source.into(), identifier: identifier.into(), ..Default::default() };
        let list = vec![
            entry("official", "official/research/arxiv"),
            entry("clawhub", "pdf-tools"),
            entry("well-known", "well-known:https://example.com/.well-known/skills/pdf"),
            entry("url", "https://example.com/SKILL.md"),
            entry("well-known", "example/site-skill"),
            entry("github", "https://github.com/me/skill"),
            entry("skills-sh", "skills-sh/me/../skill"),
            entry("github", "me/my skill"),
        ];
        assert!(installable(&list, "official/research/arxiv"));
        assert!(installable(&list, "pdf-tools"));
        // Not in the index.
        assert!(!installable(&list, "official/research/other"));
        assert!(!installable(&list, "https://elsewhere.example/SKILL.md"));
        // In the index, but from a website, a link, or with ".." or a space.
        assert!(!installable(&list, "well-known:https://example.com/.well-known/skills/pdf"));
        assert!(!installable(&list, "https://example.com/SKILL.md"));
        assert!(!installable(&list, "example/site-skill"));
        assert!(!installable(&list, "https://github.com/me/skill"));
        assert!(!installable(&list, "skills-sh/me/../skill"));
        assert!(!installable(&list, "me/my skill"));
        // The listings leave the website rows (and rows without an identifier) out.
        let hub: Vec<&str> = list.iter().filter(|e| from_hub(e)).map(|e| e.identifier.as_str()).collect();
        assert_eq!(hub, vec!["official/research/arxiv", "pdf-tools", "skills-sh/me/../skill", "me/my skill"]);
        assert!(!from_hub(&entry("official", "")));
    }

    #[test]
    fn links() {
        assert!(is_link("HTTPS://example.com/SKILL.md"));
        assert!(is_link("http:example.com"));
        assert!(is_link("well-known:https://example.com/x"));
        assert!(is_link("git+ssh://example.com/x"));
        assert!(!is_link("http-requests"));
        assert!(!is_link("official/web/http-client"));
    }
}
