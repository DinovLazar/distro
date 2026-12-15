//! Add-ons (D-5.01-8), two rows:
//! - Desktop add-ons: GNOME Shell extensions from extensions.gnome.org
//!   (whose rules already require an open-source licence), only those that
//!   support the running GNOME Shell, installed through GNOME Shell's own
//!   extensions service, which shows GNOME's install prompt. Only on GNOME.
//! - Will's plugins: Hermes's plugin catalog, the same list as the Wisp
//!   app's Plugins page, installed the same way. Only on Wisp.

use std::collections::HashMap;
use std::time::Duration;

use serde::Serialize;
use serde_json::Value;
use tokio::sync::OnceCell;
use zbus::zvariant::OwnedValue;
use zbus::{Connection, Proxy};

use crate::error::{Result, StoreError};
use crate::model::{Card, Done, Installed, Update};
use crate::{hermes, net, platform};

fn ego() -> String {
    // `WISP_STORE_EGO` counts in development builds only: in a release,
    // Will could set it and point the store at a site he chose (SEC-06).
    std::env::var("WISP_STORE_EGO")
        .ok()
        .filter(|_| cfg!(debug_assertions))
        .unwrap_or_else(|| "https://extensions.gnome.org".into())
}

async fn shell_major() -> Option<String> {
    let v = &platform::get().await.gnome_shell;
    (!v.is_empty()).then(|| v.split('.').next().unwrap_or(v).to_string())
}

fn s(v: &Value, k: &str) -> String {
    v.get(k).and_then(Value::as_str).unwrap_or("").to_string()
}

fn ego_url(path: &str) -> String {
    if path.is_empty() || path.contains("/static/images/plugin.png") {
        String::new()
    } else if path.starts_with("http") {
        path.to_string()
    } else {
        format!("{}{}", ego(), path)
    }
}

pub fn extension_card(v: &Value) -> Card {
    Card {
        kind: "extension",
        id: s(v, "uuid"),
        name: s(v, "name"),
        summary: s(v, "description").lines().next().unwrap_or("").to_string(),
        icon: ego_url(&s(v, "icon")),
        source: "gnome",
        by: s(v, "creator"),
        verified: false,
    }
}

async fn query(search: &str, n: u32) -> Result<Vec<Card>> {
    let Some(shell) = shell_major().await else {
        return Ok(Vec::new());
    };
    let url = format!(
        "{}/extension-query/?search={}&sort=popularity&page=1&n_per_page={n}&shell_version={shell}",
        ego(),
        net::enc(search)
    );
    let res: Value = net::get_json(&url, "extensions.gnome.org").await?;
    Ok(res.get("extensions").and_then(Value::as_array).into_iter().flatten().map(extension_card).collect())
}

// --- Will's plugins -----------------------------------------------------------

#[derive(Serialize, Clone, Debug, Default)]
pub struct PluginEntry {
    pub name: String,
    pub title: String,
    pub description: String,
    pub category: String,
    /// "official" or "community"
    pub tier: String,
    pub maintainer: String,
    pub version: String,
    pub repo: String,
    pub docs: String,
    pub screenshots: Vec<String>,
    pub tools: Vec<String>,
    /// Needs a newer Hermes than the one here.
    pub too_new: bool,
    /// The catalog's own icon (an https URL), or the icon of the app the
    /// plugin is for (Spotify's for the Spotify plugin), filled in by
    /// `with_icons`. "" for the plugin placeholder.
    pub icon: String,
}

pub fn parse_catalog(v: &Value) -> Vec<PluginEntry> {
    v.get("results")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .map(|r| PluginEntry {
            name: s(r, "name"),
            title: s(r, "title"),
            description: s(r, "description").split_whitespace().collect::<Vec<_>>().join(" "),
            category: s(r, "category"),
            tier: s(r, "tier"),
            maintainer: s(r, "maintainer"),
            version: s(r, "version"),
            repo: s(r, "repo"),
            docs: s(r, "docs_url"),
            screenshots: r
                .get("screenshots")
                .and_then(Value::as_array)
                .into_iter()
                .flatten()
                .filter_map(Value::as_str)
                .map(str::to_string)
                .collect(),
            tools: r
                .get("capabilities")
                .and_then(|c| c.get("provides_tools"))
                .and_then(Value::as_array)
                .into_iter()
                .flatten()
                .filter_map(Value::as_str)
                .map(str::to_string)
                .collect(),
            too_new: r.get("needs_newer_hermes").is_some_and(|v| !v.is_null() && v != &Value::Bool(false)),
            icon: ["icon", "icon_url", "logo"]
                .iter()
                .map(|k| s(r, k))
                .find(|u| u.starts_with("https://"))
                .unwrap_or_default(),
        })
        .filter(|p| !p.name.is_empty())
        .collect()
}

async fn catalog() -> Result<&'static [PluginEntry]> {
    static CATALOG: OnceCell<Vec<PluginEntry>> = OnceCell::const_new();
    if !platform::get().await.wisp {
        return Ok(&[]);
    }
    let list = CATALOG
        .get_or_try_init(|| async {
            let out = hermes::run(&["plugins", "search", "", "--json"], Duration::from_secs(90)).await?;
            let v = hermes::json(&out.text).ok_or_else(|| StoreError::Failed(hermes::gist(&out.text)))?;
            let mut list = parse_catalog(&v);
            with_icons(&mut list).await;
            Ok::<_, StoreError>(list)
        })
        .await?;
    Ok(list)
}

/// Plugins for an app that has an icon: a word of the plugin's name, and
/// that app's Flathub id. The icon itself comes from the icon theme, the
/// installed app or Flathub (`flathub::app_icon`).
const PLUGIN_APPS: &[(&str, &str)] = &[
    ("spotify", "com.spotify.Client"),
    ("discord", "com.discordapp.Discord"),
    ("telegram", "org.telegram.desktop"),
    ("slack", "com.slack.Slack"),
    ("signal", "org.signal.Signal"),
    ("teams", "com.github.IsmaelMartinez.teams_for_linux"),
    ("zoom", "us.zoom.Zoom"),
    ("obsidian", "md.obsidian.Obsidian"),
    ("thunderbird", "org.mozilla.Thunderbird"),
    ("firefox", "org.mozilla.firefox"),
    ("chromium", "org.chromium.Chromium"),
    ("chrome", "com.google.Chrome"),
    ("gimp", "org.gimp.GIMP"),
    ("blender", "org.blender.Blender"),
    ("inkscape", "org.inkscape.Inkscape"),
    ("krita", "org.kde.krita"),
    ("obs", "com.obsproject.Studio"),
    ("vlc", "org.videolan.VLC"),
    ("libreoffice", "org.libreoffice.LibreOffice"),
    ("vscode", "com.visualstudio.code"),
    ("vscodium", "com.vscodium.codium"),
    ("steam", "com.valvesoftware.Steam"),
    ("anki", "net.ankiweb.Anki"),
    ("zotero", "org.zotero.Zotero"),
    ("joplin", "net.cozic.joplin_desktop"),
    ("logseq", "com.logseq.Logseq"),
    ("nextcloud", "com.nextcloud.desktopclient.nextcloud"),
    ("bitwarden", "com.bitwarden.desktop"),
];

/// The app a plugin is for, by a whole word of its name or title
/// ("spotify", "teams_pipeline" → Teams), so "image_gen" or "browser" match
/// nothing.
pub fn plugin_app(name: &str, title: &str) -> Option<&'static str> {
    let words: Vec<String> = format!("{name} {title}")
        .to_lowercase()
        .split(|c: char| !c.is_ascii_alphanumeric())
        .filter(|w| !w.is_empty())
        .map(str::to_string)
        .collect();
    PLUGIN_APPS.iter().find(|(word, _)| words.iter().any(|w| w == word)).map(|(_, id)| *id)
}

/// Fill in each plugin's icon: the catalog's own, else the icon theme's for
/// its name, else its app's.
async fn with_icons(list: &mut [PluginEntry]) {
    let jobs = list.iter().map(|p| {
        let (own, name, title) = (p.icon.clone(), p.name.clone(), p.title.clone());
        async move {
            if !own.is_empty() {
                return own;
            }
            if let Some(themed) = crate::icons::themed(&name) {
                return themed;
            }
            match plugin_app(&name, &title) {
                Some(id) => crate::flathub::app_icon(id).await,
                None => String::new(),
            }
        }
    });
    let icons = futures_util::future::join_all(jobs).await;
    for (p, icon) in list.iter_mut().zip(icons) {
        p.icon = icon;
    }
}

fn plugin_card(p: &PluginEntry) -> Card {
    Card {
        kind: "plugin",
        id: p.name.clone(),
        name: if p.title.is_empty() { p.name.clone() } else { p.title.clone() },
        summary: p.description.split(". ").next().unwrap_or("").trim_end_matches('.').to_string(),
        icon: p.icon.clone(),
        source: "hermes",
        by: p.maintainer.clone(),
        verified: p.tier == "official",
    }
}

#[derive(Serialize)]
pub struct AddonsHome {
    pub errors: Vec<String>,
    /// On GNOME: popular desktop add-ons for this GNOME Shell.
    pub desktop: Option<Vec<Card>>,
    /// On Wisp: Will's plugins, official ones first.
    pub plugins: Option<Vec<Card>>,
}

#[tauri::command]
pub async fn addons_home() -> Result<AddonsHome> {
    let p = platform::get().await;
    let mut errors = Vec::new();
    let desktop = if p.gnome_shell.is_empty() { None } else { Some(match query("", 24).await { Ok(v) => v, Err(e) => { errors.push(e.to_string()); Vec::new() } }) };
    let plugins = if p.wisp {
        let list = match catalog().await { Ok(v) => v, Err(e) => { errors.push(e.to_string()); &[] } };
        let mut sorted: Vec<&PluginEntry> = list.iter().filter(|p| !p.too_new).collect();
        sorted.sort_by_key(|p| (p.tier != "official", 0));
        Some(sorted.into_iter().take(24).map(plugin_card).collect())
    } else {
        None
    };
    Ok(AddonsHome { desktop, plugins, errors })
}

#[derive(Serialize, Default)]
pub struct AddonsFound {
    pub desktop: Vec<Card>,
    pub plugins: Vec<Card>,
}

#[tauri::command]
pub async fn search_addons(query_text: String) -> Result<AddonsFound> {
    let q = query_text.trim().to_lowercase();
    if q.is_empty() {
        return Ok(AddonsFound::default());
    }
    let desktop = query(&q, 24).await.unwrap_or_default();
    let plugins = catalog()
        .await
        .unwrap_or(&[])
        .iter()
        .filter(|p| {
            format!("{} {} {} {}", p.name, p.title, p.description, p.tools.join(" ")).to_lowercase().contains(&q)
        })
        .take(24)
        .map(plugin_card)
        .collect();
    Ok(AddonsFound { desktop, plugins })
}

#[derive(Serialize)]
pub struct ExtensionDetails {
    pub uuid: String,
    pub name: String,
    pub description: String,
    pub creator: String,
    pub icon: String,
    pub screenshot: String,
    pub homepage: String,
    pub page: String,
    pub downloads: u64,
    pub version: String,
}

#[tauri::command]
pub async fn extension_details(uuid: String) -> Result<ExtensionDetails> {
    let shell = shell_major().await.unwrap_or_default();
    let url = format!("{}/extension-info/?uuid={}&shell_version={}", ego(), net::enc(&uuid), net::enc(&shell));
    let v: Value = net::get_json(&url, "extensions.gnome.org").await?;
    let version = v
        .get("shell_version_map")
        .and_then(|m| m.get(&shell))
        .and_then(|e| e.get("version"))
        .map(|x| x.to_string())
        .unwrap_or_default();
    Ok(ExtensionDetails {
        uuid: s(&v, "uuid"),
        name: s(&v, "name"),
        description: s(&v, "description"),
        creator: s(&v, "creator"),
        icon: ego_url(&s(&v, "icon")),
        screenshot: ego_url(&s(&v, "screenshot")),
        homepage: s(&v, "url"),
        page: ego_url(&s(&v, "link")),
        downloads: v.get("downloads").and_then(Value::as_u64).unwrap_or(0),
        version,
    })
}

async fn shell_extensions() -> Result<Proxy<'static>> {
    let conn = Connection::session().await?;
    Proxy::new(&conn, "org.gnome.Shell.Extensions", "/org/gnome/Shell/Extensions", "org.gnome.Shell.Extensions")
        .await
        .map_err(|_| StoreError::Unavailable("Desktop add-ons need GNOME.".into()))
}

fn num(v: Option<&OwnedValue>) -> f64 {
    v.and_then(|v| f64::try_from(v).ok()).unwrap_or(0.0)
}

fn text(v: Option<&OwnedValue>) -> String {
    v.and_then(|v| v.try_clone().ok()).and_then(|v| String::try_from(v).ok()).unwrap_or_default()
}

fn flag(v: Option<&OwnedValue>) -> bool {
    v.and_then(|v| bool::try_from(v).ok()).unwrap_or(false)
}

/// Every extension GNOME Shell knows: uuid → its info.
async fn list_extensions() -> Result<HashMap<String, HashMap<String, OwnedValue>>> {
    let proxy = shell_extensions().await?;
    Ok(proxy.call("ListExtensions", &()).await?)
}

#[tauri::command]
pub async fn extension_installed(uuid: String) -> bool {
    list_extensions().await.map(|m| m.contains_key(&uuid)).unwrap_or(false)
}

#[tauri::command]
pub async fn install_extension(uuid: String) -> Result<Done> {
    let proxy = shell_extensions().await?;
    let result: String = proxy.call("InstallRemoteExtension", &(uuid.as_str(),)).await?;
    match result.as_str() {
        "successful" => Ok(Done::default()),
        "cancelled" => Err(StoreError::Cancelled("You said no in GNOME's prompt, so nothing changed.".into())),
        other => Err(StoreError::Failed(format!("GNOME couldn't add it ({other})."))),
    }
}

#[tauri::command]
pub async fn remove_extension(uuid: String) -> Result<Done> {
    let proxy = shell_extensions().await?;
    let ok: bool = proxy.call("UninstallExtension", &(uuid.as_str(),)).await?;
    if ok {
        Ok(Done::default())
    } else {
        Err(StoreError::Failed("GNOME couldn't remove it. Add-ons that came with the system can't be removed.".into()))
    }
}

/// The user's own desktop add-ons (type 2), for the Installed page.
pub async fn installed_extensions() -> Vec<Installed> {
    let Ok(map) = list_extensions().await else { return Vec::new() };
    let mut out: Vec<Installed> = map
        .into_iter()
        .filter(|(_, info)| num(info.get("type")) as i64 == 2)
        .map(|(uuid, info)| Installed {
            card: Card {
                kind: "extension",
                id: uuid,
                name: text(info.get("name")),
                summary: text(info.get("description")).lines().next().unwrap_or("").to_string(),
                source: "gnome",
                ..Default::default()
            },
            version: {
                let v = num(info.get("version"));
                if v > 0.0 { format!("{v}") } else { text(info.get("version")) }
            },
            locked: false,
            pending_restart: false,
        })
        .collect();
    out.sort_by_key(|i| i.card.name.to_lowercase());
    out
}

/// Add-ons GNOME has downloaded an update for; it applies them at the next
/// login by itself.
pub async fn extension_updates() -> Result<Vec<Update>> {
    if platform::get().await.gnome_shell.is_empty() { return Ok(Vec::new()); }
    let proxy = shell_extensions().await?;
    proxy.call_method("CheckForUpdates", &()).await?;
    let map = list_extensions().await?;
    Ok(map.into_iter()
        .filter(|(_, info)| flag(info.get("hasUpdate")))
        .map(|(uuid, info)| Update {
            card: Card { kind: "extension", id: uuid, name: text(info.get("name")), source: "gnome", ..Default::default() },
            from: String::new(),
            to: String::new(),
            automatic: true,
        })
        .collect())
}

// --- Will's plugins: pages and installs ---------------------------------------

#[tauri::command]
pub async fn plugin_details(name: String) -> Result<PluginEntry> {
    catalog()
        .await?
        .iter()
        .find(|p| p.name == name)
        .cloned()
        .ok_or_else(|| StoreError::Failed("Hermes's catalog doesn't list this plugin any more.".into()))
}

fn safe_name(s: &str) -> Result<&str> {
    let s = s.trim();
    if s.is_empty() || s.starts_with('-') || s.contains(char::is_whitespace) {
        Err(StoreError::Failed("That isn't a plugin name.".into()))
    } else {
        Ok(s)
    }
}

async fn plugins_cmd(args: &[&str], secs: u64) -> Result<String> {
    let out = hermes::run(args, Duration::from_secs(secs)).await?;
    if out.ok {
        Ok(out.text)
    } else {
        Err(StoreError::Failed(hermes::gist(&out.text)))
    }
}

/// Plugins added from the catalog or a link: (name, version).
async fn added_plugins_checked() -> Result<Vec<(String, String, String)>> {
    let text = plugins_cmd(&["plugins", "list", "--json"], 60).await?;
    Ok(hermes::json(&text)
        .and_then(|v| v.as_array().cloned())
        .ok_or_else(|| StoreError::Failed("Will’s plugin list could not be read. Try again.".into()))?
        .iter()
        .filter(|r| {
            let source = s(r, "source");
            source != "bundled" && !s(r, "name").starts_with("wisp-")
        })
        .map(|r| (s(r, "name"), s(r, "version"), s(r, "description")))
        .collect())
}

async fn added_plugins() -> Vec<(String, String, String)> { added_plugins_checked().await.unwrap_or_default() }

#[tauri::command]
pub async fn plugin_installed(name: String) -> bool {
    added_plugins().await.iter().any(|(n, _, _)| n == &name)
}

#[tauri::command]
pub async fn install_plugin(name: String) -> Result<Done> {
    let name = safe_name(&name)?.to_string();
    plugins_cmd(&["plugins", "install", &name, "--enable", "--yes-deps"], 300).await?;
    Ok(Done::default())
}

#[tauri::command]
pub async fn remove_plugin(name: String) -> Result<Done> {
    let name = safe_name(&name)?.to_string();
    plugins_cmd(&["plugins", "remove", &name], 60).await?;
    Ok(Done::default())
}

pub async fn installed_plugins() -> Vec<Installed> {
    if !platform::get().await.wisp {
        return Vec::new();
    }
    let list = catalog().await.unwrap_or(&[]);
    added_plugins()
        .await
        .into_iter()
        .map(|(name, version, description)| {
            let card = list.iter().find(|p| p.name == name).map(plugin_card).unwrap_or_else(|| Card {
                kind: "plugin",
                id: name.clone(),
                name: name.clone(),
                summary: description,
                source: "hermes",
                ..Default::default()
            });
            Installed { card, version, locked: false, pending_restart: false }
        })
        .collect()
}

/// A newer version in the catalog than the one added.
pub fn newer(installed: &str, catalog: &str) -> bool {
    let parse = |v: &str| {
        let v = v.trim().trim_start_matches('v');
        let core_end = v.find(['-', '+']).unwrap_or(v.len());
        let core = &v[..core_end];
        let padded = format!("{}{}{}", core, ".0".repeat(3usize.saturating_sub(core.split('.').count())), &v[core_end..]);
        semver::Version::parse(&padded).ok()
    };
    match (parse(installed), parse(catalog)) {
        (Some(a), Some(b)) => b.cmp_precedence(&a).is_gt(),
        _ => false,
    }
}

pub async fn plugin_updates() -> Result<Vec<Update>> {
    if !platform::get().await.wisp {
        return Ok(Vec::new());
    }
    let list = catalog().await?;
    Ok(added_plugins_checked()
        .await?
        .into_iter()
        .filter_map(|(name, version, _)| {
            let entry = list.iter().find(|p| p.name == name)?;
            newer(&version, &entry.version).then(|| Update { card: plugin_card(entry), from: version, to: entry.version.clone(), automatic: false })
        })
        .collect())
}

pub async fn update_plugin(name: &str) -> Result<Done> {
    let name = safe_name(name)?.to_string();
    plugins_cmd(&["plugins", "update", &name], 300).await?;
    Ok(Done::default())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn extension_cards() {
        let v: Value = serde_json::json!({
            "uuid": "blur-my-shell@aunetx", "name": "Blur my Shell", "creator": "aunetx",
            "description": "Adds a blur look.\nMore text.", "icon": "/extension-data/icons/icon_3193.png"
        });
        let c = extension_card(&v);
        assert_eq!(c.summary, "Adds a blur look.");
        assert!(c.icon.ends_with("/extension-data/icons/icon_3193.png") && c.icon.starts_with("http"));
        let plain = extension_card(&serde_json::json!({"uuid": "x@y", "icon": "/static/images/plugin.png"}));
        assert_eq!(plain.icon, "");
    }

    #[test]
    fn plugin_catalog() {
        let v: Value = serde_json::json!({"query": "", "results": [
            {"name": "a11y-lens", "title": "A11Y Lens", "description": "Autonomous website accessibility testing.  And more.",
             "tier": "community", "maintainer": "J", "version": "0.1.0", "capabilities": {"provides_tools": ["a11y_scan"]},
             "needs_newer_hermes": null}
        ]});
        let list = parse_catalog(&v);
        assert_eq!(list[0].tools, vec!["a11y_scan"]);
        assert!(!list[0].too_new);
        assert_eq!(plugin_card(&list[0]).summary, "Autonomous website accessibility testing");
    }

    #[test]
    fn versions() {
        assert!(newer("0.1.0", "0.2.0"));
        assert!(!newer("1.0.0", "1.0.0-beta"));
        assert!(newer("1.0.0-beta.1", "1.0.0-beta.2"));
        assert!(!newer("1.0.0+old", "1.0.0+new"));
        assert!(newer("1.9", "1.10"));
        assert!(!newer("1.0.0", "1.0.0"));
        assert!(!newer("", "1.0"));
    }

    #[test]
    fn plugins_for_apps_get_that_app() {
        assert_eq!(plugin_app("spotify", "Spotify"), Some("com.spotify.Client"));
        assert_eq!(plugin_app("teams_pipeline", ""), Some("com.github.IsmaelMartinez.teams_for_linux"));
        assert_eq!(plugin_app("gimp-batch", "GIMP batch edits"), Some("org.gimp.GIMP"));
        assert_eq!(plugin_app("image_gen", "Image generation"), None);
        assert_eq!(plugin_app("browser", "Browser"), None);
        assert_eq!(plugin_app("google_meet", "Google Meet"), None);
        assert_eq!(plugin_app("disk-cleanup", ""), None);
    }

    #[test]
    fn catalog_icon_only_https() {
        let v = serde_json::json!({"results": [
            {"name": "a", "icon": "https://example.org/a.png"},
            {"name": "b", "icon": "Puzzle"},
        ]});
        let list = parse_catalog(&v);
        assert_eq!(list[0].icon, "https://example.org/a.png");
        assert_eq!(list[1].icon, "");
    }
}
