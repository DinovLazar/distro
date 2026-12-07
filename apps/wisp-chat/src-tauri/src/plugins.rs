//! Plugins (Phase 4.03): add-ons that change how Will works, like Wisp's own
//! rules for when Will asks first (`wisp-autonomy`, D-2.05-3). They are
//! Hermes Agent plugins, handled through `hermes plugins ...`.
//!
//! Hermes also ships ~90 plugins that are really AI providers, phone-chat
//! connections and search or memory back ends. Those belong to Settings and
//! Phone chat (Phase 4.04), so this page lists only the add-ons: whatever
//! the user added, plus Hermes's few stand-alone ones.
//!
//! New plugins come from Hermes's catalog (each one reviewed by a Nous
//! maintainer and pinned to an exact commit), or from a GitHub link the user
//! pastes, with a warning that nobody reviewed it (D-4.03-4).

use std::time::Duration;

use serde::Serialize;
use serde_json::Value;

use crate::engine::EngineError;
use crate::hermes;

/// Hermes's bundled plugins that are add-ons rather than back ends.
const BUNDLED_ADDONS: [&str; 2] = ["disk-cleanup", "security-guidance"];

#[derive(Serialize)]
pub struct Plugin {
    name: String,
    description: String,
    version: String,
    enabled: bool,
    /// "wisp" (comes with Wisp), "hermes" (comes with Hermes), "catalog"
    /// (from the catalog) or "link" (from a link the user pasted).
    origin: &'static str,
    /// Taken off the catalog since: a good one to remove.
    removed: bool,
}

fn origin(name: &str, source: &str) -> &'static str {
    if name.starts_with("wisp-") {
        "wisp"
    } else if source == "bundled" {
        "hermes"
    } else if source.starts_with("catalog") {
        "catalog"
    } else {
        "link"
    }
}

fn safe_arg(s: &str) -> Result<&str, EngineError> {
    let s = s.trim();
    if s.is_empty() || s.starts_with('-') || s.contains(char::is_whitespace) {
        Err(EngineError::Failed("That isn't a plugin name.".into()))
    } else {
        Ok(s)
    }
}

async fn plugins_cmd(args: &[&str], secs: u64) -> Result<String, EngineError> {
    let out = hermes::run(args, Duration::from_secs(secs)).await?;
    if out.ok {
        Ok(out.text)
    } else {
        Err(EngineError::Failed(hermes::gist(&out.text)))
    }
}

/// Will's add-ons, on or off.
#[tauri::command]
pub async fn list_plugins() -> Result<Vec<Plugin>, EngineError> {
    let text = plugins_cmd(&["plugins", "list", "--json"], 60).await?;
    let rows = hermes::json(&text).unwrap_or(Value::Null);
    let s = |v: &Value, k: &str| v.get(k).and_then(Value::as_str).unwrap_or("").to_string();
    let mut list: Vec<Plugin> = rows
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|r| {
            let name = s(r, "name");
            let source = s(r, "source");
            if source == "bundled" && !BUNDLED_ADDONS.contains(&name.as_str()) {
                return None;
            }
            Some(Plugin {
                origin: origin(&name, &source),
                description: s(r, "description"),
                version: s(r, "version"),
                enabled: s(r, "status") == "enabled",
                removed: r.get("removed").is_some_and(|v| !v.is_null() && v != &Value::Bool(false) && v != ""),
                name,
            })
        })
        .collect();
    // Wisp's own first, then the rest by name.
    list.sort_by_key(|p| (p.origin != "wisp", p.name.to_lowercase()));
    Ok(list)
}

/// Switch a plugin on or off. Hermes reloads a running Will by itself.
#[tauri::command]
pub async fn set_plugin_enabled(name: String, enabled: bool) -> Result<(), EngineError> {
    let name = safe_arg(&name)?;
    if enabled {
        // Never let a plugin quietly replace Will's own tools.
        plugins_cmd(&["plugins", "enable", name, "--no-allow-tool-override"], 60).await?;
    } else {
        plugins_cmd(&["plugins", "disable", name], 60).await?;
    }
    Ok(())
}

#[derive(Serialize)]
pub struct CatalogPlugin {
    name: String,
    title: String,
    description: String,
    category: String,
    /// "official" or "community".
    tier: String,
    maintainer: String,
    /// Needs a newer Hermes than the one installed.
    too_new: bool,
}

/// Search Hermes's plugin catalog.
#[tauri::command]
pub async fn search_plugins(query: String) -> Result<Vec<CatalogPlugin>, EngineError> {
    let query = query.trim().to_string();
    if query.starts_with('-') {
        return Err(EngineError::Failed("Try other words.".into()));
    }
    let text = plugins_cmd(&["plugins", "search", &query, "--json"], 60).await?;
    let data = hermes::json(&text).unwrap_or(Value::Null);
    let s = |v: &Value, k: &str| v.get(k).and_then(Value::as_str).unwrap_or("").to_string();
    Ok(data
        .get("results")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .take(30)
        .map(|r| CatalogPlugin {
            name: s(r, "name"),
            title: s(r, "title"),
            description: s(r, "description").split_whitespace().collect::<Vec<_>>().join(" "),
            category: s(r, "category"),
            tier: s(r, "tier"),
            maintainer: s(r, "maintainer"),
            too_new: r.get("needs_newer_hermes").is_some_and(|v| !v.is_null() && v != &Value::Bool(false)),
        })
        .collect())
}

/// A name from Hermes's plugin catalog: 1 to 64 of a-z, 0-9 and `. _ -`,
/// starting with a letter or digit (CHB-17). Links and owner/repo never
/// pass, so they take the GitHub path with its warning (D-4.03-4).
fn catalog_name(name: &str) -> bool {
    let b = name.as_bytes();
    let ok = |c: u8| c.is_ascii_lowercase() || c.is_ascii_digit();
    !b.is_empty() && b.len() <= 64 && ok(b[0]) && b.iter().all(|&c| ok(c) || b"._-".contains(&c))
}

/// `owner/repo`, `https://github.com/owner/repo(.git)`, nothing else.
fn github_link(link: &str) -> Option<String> {
    let link = link.trim().trim_end_matches('/');
    let rest = link
        .strip_prefix("https://github.com/")
        .or_else(|| link.strip_prefix("github.com/"))
        .unwrap_or(link);
    let rest = rest.trim_end_matches(".git");
    let mut parts = rest.split('/');
    let (owner, repo) = (parts.next()?, parts.next()?);
    let ok = |p: &str| !p.is_empty() && !p.starts_with('-') && p.chars().all(|c| c.is_ascii_alphanumeric() || "-_.".contains(c));
    (parts.next().is_none() && ok(owner) && ok(repo)).then(|| format!("https://github.com/{owner}/{repo}"))
}

/// Add a plugin from the catalog (by name) or from a GitHub link, and turn
/// it on. Python packages it needs come with it: the user pressed Install.
#[tauri::command]
pub async fn install_plugin(name: Option<String>, link: Option<String>) -> Result<(), EngineError> {
    let target = match (name, link) {
        (Some(n), _) => {
            let n = n.trim();
            if !catalog_name(n) {
                return Err(EngineError::Failed(
                    "That plugin isn’t in the list. To add one from GitHub, use its link.".into(),
                ));
            }
            n.to_string()
        }
        (None, Some(l)) => github_link(&l)
            .ok_or_else(|| EngineError::Failed("Paste a GitHub link like github.com/owner/plugin.".into()))?,
        _ => return Err(EngineError::Failed("Pick a plugin first.".into())),
    };
    plugins_cmd(&["plugins", "install", &target, "--enable", "--yes-deps"], 300).await?;
    Ok(())
}

/// Remove a plugin the user added. Hermes's own and Wisp's own stay.
#[tauri::command]
pub async fn remove_plugin(name: String) -> Result<(), EngineError> {
    let name = safe_arg(&name)?;
    if name.starts_with("wisp-") || BUNDLED_ADDONS.contains(&name) {
        return Err(EngineError::Failed("This plugin comes with Wisp. You can turn it off instead.".into()));
    }
    plugins_cmd(&["plugins", "remove", name], 60).await?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{catalog_name, github_link};

    #[test]
    fn links() {
        assert_eq!(github_link("owner/repo").as_deref(), Some("https://github.com/owner/repo"));
        assert_eq!(github_link("https://github.com/o/r.git/").as_deref(), Some("https://github.com/o/r"));
        assert_eq!(github_link("github.com/o/r").as_deref(), Some("https://github.com/o/r"));
        assert!(github_link("https://evil.com/o/r").is_none());
        assert!(github_link("o/r/extra").is_none());
        assert!(github_link("--force/r").is_none());
        assert!(github_link("o").is_none());

        // CHB-17: a catalog name is never a link.
        assert!(catalog_name("a11y-lens"));
        assert!(catalog_name("disk-cleanup"));
        let long = "a".repeat(65);
        for bad in ["https://evil.example/x.git", "owner/repo", "Caps", "-x", "", "a b", "..", long.as_str()] {
            assert!(!catalog_name(bad), "{bad:?}");
        }
        assert!(catalog_name(&"a".repeat(64)));
    }
}
