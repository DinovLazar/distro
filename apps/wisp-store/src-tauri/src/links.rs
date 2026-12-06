//! Store links and Flatpak install files (Phase 5.03). Wisp Store is the
//! default app for `appstream://` links (the "Install" links on app
//! websites), `flatpak+https://` links and `.flatpakref` files (what
//! flathub.org's Install button downloads), while GNOME Software stays in
//! the app grid too (D-5.03-1, D-5.03-2).
//!
//! The store only offers open-source apps from Flathub and the distro's own
//! packages (D-5.01-3, Flathub first D-5.01-4). A link to anything else opens
//! a short page saying why, with a button that hands it to GNOME Software
//! when that is installed.

use std::path::{Path, PathBuf};
use std::sync::Mutex;

use serde::Serialize;
use tauri::{AppHandle, Emitter, Manager};

use crate::error::{Result, StoreError};
use crate::model::Card;
use crate::{appstream, flathub, net, platform};

/// What the store was asked to open.
#[derive(Debug, Clone, PartialEq)]
pub enum Request {
    /// `appstream://org.gimp.GIMP`: an app by its AppStream id.
    App(String),
    /// A `.flatpakref` file on this computer.
    RefFile(PathBuf),
    /// `flatpak+https://…`: a `.flatpakref` file on the web.
    RefUrl(String),
}

/// The command-line arguments the store started with, absolute, until the
/// window asks for them once.
pub struct Startup(pub Mutex<Vec<String>>);

/// `%20` and friends in a URI.
fn unescape(s: &str) -> String {
    let bytes = s.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            let hex = std::str::from_utf8(&bytes[i + 1..i + 3]).ok().and_then(|h| u8::from_str_radix(h, 16).ok());
            if let Some(b) = hex {
                out.push(b);
                i += 3;
                continue;
            }
        }
        out.push(bytes[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

/// A plain path given on the command line, made absolute against the folder
/// it was given in. Links and URIs are left as they are.
pub fn absolute(arg: &str, cwd: &Path) -> String {
    if arg.contains("://") || arg.starts_with("appstream:") || Path::new(arg).is_absolute() || arg.is_empty() {
        arg.to_string()
    } else {
        cwd.join(arg).to_string_lossy().into_owned()
    }
}

/// What one argument asks for, or None for anything the store doesn't open.
pub fn parse_arg(arg: &str) -> Option<Request> {
    let arg = arg.trim();
    if let Some(rest) = arg.strip_prefix("appstream:") {
        // appstream://org.gimp.GIMP, appstream:org.gimp.GIMP, with or
        // without a trailing slash or query.
        let id = rest.trim_start_matches('/').split(['?', '#']).next().unwrap_or("").trim_end_matches('/');
        let id = appstream::norm_id(&unescape(id));
        let ok = !id.is_empty() && id.chars().all(|c| c.is_ascii_alphanumeric() || "._-".contains(c));
        return ok.then_some(Request::App(id));
    }
    if let Some(rest) = arg.strip_prefix("flatpak+https://") {
        return (!rest.is_empty()).then(|| Request::RefUrl(format!("https://{rest}")));
    }
    let path = match arg.strip_prefix("file://") {
        // file:///home/…, or file://localhost/home/…
        Some(rest) => unescape(rest.strip_prefix("localhost").unwrap_or(rest)),
        None if arg.contains("://") => return None,
        None => arg.to_string(),
    };
    path.to_lowercase().ends_with(".flatpakref").then(|| Request::RefFile(PathBuf::from(path)))
}

/// The `[Flatpak Ref]` group of a `.flatpakref` file.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct FlatpakRef {
    pub name: String,
    pub title: String,
    /// An https URL to the app's icon, when the file has one.
    pub icon: String,
    pub url: String,
    pub is_runtime: bool,
}

pub fn parse_ref(text: &str) -> Option<FlatpakRef> {
    let mut r = FlatpakRef::default();
    let mut in_group = false;
    for line in text.lines() {
        let line = line.trim();
        if line.starts_with('[') {
            in_group = line == "[Flatpak Ref]";
            continue;
        }
        if !in_group || line.starts_with('#') {
            continue;
        }
        let Some((k, v)) = line.split_once('=') else { continue };
        let v = v.trim().to_string();
        match k.trim() {
            "Name" => r.name = v,
            "Title" => r.title = v,
            "Icon" if v.starts_with("https://") => r.icon = v,
            "Url" => r.url = v,
            "IsRuntime" => r.is_runtime = v.eq_ignore_ascii_case("true"),
            _ => {}
        }
    }
    (!r.name.is_empty() && !r.url.is_empty()).then_some(r)
}

/// The host part of a URL ("dl.flathub.org").
pub fn host(url: &str) -> String {
    let rest = url.split_once("://").map(|(_, r)| r).unwrap_or(url);
    let authority = rest.split(['/', '?', '#']).next().unwrap_or("").rsplit('@').next().unwrap_or("");
    authority.split(':').next().unwrap_or("").to_lowercase()
}

/// Flathub's main repository (not its beta one).
pub fn is_flathub(url: &str) -> bool {
    let h = host(url);
    (h == "dl.flathub.org" || h == "flathub.org") && !url.contains("beta-repo")
}

/// What the window shows for a link.
#[derive(Serialize, Debug, Clone)]
#[serde(tag = "kind", rename_all = "kebab-case")]
pub enum Opened {
    /// An app the store has: its page opens.
    App { card: Card },
    /// Something the store doesn't offer: why, and whether GNOME Software
    /// can take it.
    Elsewhere {
        name: String,
        /// The app's icon when there is one (Flathub's, the icon theme's or
        /// the install file's own).
        icon: String,
        reason: String,
        /// For the hand-off: an app id (`gnome-software --details`)...
        app: String,
        /// ...or the install file (`gnome-software --local-filename`).
        file: String,
        can_hand_off: bool,
    },
}

fn elsewhere(name: &str, icon: String, reason: String, app: &str, file: Option<&Path>) -> Opened {
    Opened::Elsewhere {
        name: name.to_string(),
        icon,
        reason,
        app: if file.is_some() { String::new() } else { app.to_string() },
        file: file.map(|f| f.to_string_lossy().into_owned()).unwrap_or_default(),
        can_hand_off: platform::in_path("gnome-software"),
    }
}

fn app_card(id: &str, name: &str, source: &'static str) -> Card {
    Card { kind: "app", id: id.to_string(), name: name.to_string(), source, ..Default::default() }
}

/// An app by id: Flathub first, then the distro's packages.
async fn resolve_app(id: &str, name: &str, file: Option<&Path>) -> Result<Opened> {
    let id = appstream::norm_id(id);
    let mut shown = if name.is_empty() { id.clone() } else { name.to_string() };
    let p = platform::get().await;
    let on_flathub = flathub::lookup(&id).await;
    match &on_flathub {
        Ok(Some(found)) if found.free => return Ok(Opened::App { card: app_card(&id, name, "flathub") }),
        Ok(Some(found)) => {
            if name.is_empty() && !found.name.is_empty() {
                shown = found.name.clone();
            }
            let icon = crate::icons::or_themed(&id, found.icon.clone());
            return Ok(elsewhere(
                &shown,
                icon,
                "It's on Flathub, but it isn't open source, so Wisp Store doesn't offer it.".into(),
                &id,
                file,
            ));
        }
        _ => {}
    }
    if !p.packages.is_empty() {
        if let Some(c) = appstream::find(&id).await {
            return Ok(Opened::App { card: appstream::card(c) });
        }
    }
    match on_flathub {
        Err(e) => Err(e),
        _ => Ok(elsewhere(&shown, crate::icons::themed(&id).unwrap_or_default(), "Wisp Store couldn't find it on Flathub or among this computer's own apps.".into(), &id, file)),
    }
}

/// A `.flatpakref` file's own folder for the ones that come from the web.
fn download_dir() -> PathBuf {
    let base = std::env::var_os("XDG_CACHE_HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("HOME").map(|h| PathBuf::from(h).join(".cache")))
        .unwrap_or_else(std::env::temp_dir);
    base.join("wisp-store").join("links")
}

async fn resolve_ref(path: &Path) -> Result<Opened> {
    let meta = std::fs::metadata(path).map_err(|_| StoreError::Failed("That install file isn't there any more.".into()))?;
    if meta.len() > 1_000_000 {
        return Err(StoreError::Failed("That isn't a Flatpak install file.".into()));
    }
    let text = std::fs::read_to_string(path).map_err(|_| StoreError::Failed("That isn't a Flatpak install file.".into()))?;
    let r = parse_ref(&text).ok_or_else(|| StoreError::Failed("That isn't a Flatpak install file.".into()))?;
    let shown = if r.title.is_empty() { r.name.clone() } else { r.title.clone() };
    let icon = crate::icons::themed(&r.name).unwrap_or_else(|| r.icon.clone());
    if r.is_runtime {
        return Ok(elsewhere(&shown, icon, "It's a runtime, a part that apps use, not an app.".into(), &r.name, Some(path)));
    }
    if is_flathub(&r.url) {
        return resolve_app(&r.name, &r.title, Some(path)).await;
    }
    Ok(elsewhere(
        &shown,
        icon,
        format!(
            "It comes from {}, not Flathub. Wisp Store only adds open-source apps from Flathub and {}.",
            host(&r.url),
            platform::get().await.distro
        ),
        &r.name,
        Some(path),
    ))
}

async fn fetch_ref(url: &str) -> Result<PathBuf> {
    let bytes = net::get_bytes(url, &host(url)).await?;
    if bytes.len() > 1_000_000 || parse_ref(&String::from_utf8_lossy(&bytes)).is_none() {
        return Err(StoreError::Failed("That link doesn't lead to a Flatpak install file.".into()));
    }
    let dir = download_dir();
    std::fs::create_dir_all(&dir).map_err(StoreError::failed)?;
    let name: String = url
        .rsplit('/')
        .next()
        .unwrap_or("app")
        .chars()
        .filter(|c| c.is_ascii_alphanumeric() || "._-".contains(*c))
        .collect();
    let name = if name.to_lowercase().ends_with(".flatpakref") { name } else { format!("{name}.flatpakref") };
    let path = dir.join(name);
    std::fs::write(&path, &bytes).map_err(StoreError::failed)?;
    Ok(path)
}

pub async fn resolve(req: Request) -> Result<Opened> {
    match req {
        Request::App(id) => resolve_app(&id, "", None).await,
        Request::RefFile(path) => resolve_ref(&path).await,
        Request::RefUrl(url) => {
            let path = fetch_ref(&url).await?;
            resolve_ref(&path).await
        }
    }
}

/// The arguments the store started with (once).
#[tauri::command]
pub fn startup_links(state: tauri::State<'_, Startup>) -> Vec<String> {
    std::mem::take(&mut *state.0.lock().unwrap_or_else(|e| e.into_inner()))
}

/// What a link or install file opens in the window.
#[tauri::command]
pub async fn open_link(link: String) -> Result<Opened> {
    let req = parse_arg(&link).ok_or_else(|| StoreError::Failed("Wisp Store can't open that.".into()))?;
    resolve(req).await
}

/// Give an app or install file the store doesn't offer to GNOME Software.
#[tauri::command]
pub fn open_elsewhere(app: String, file: String) -> Result<()> {
    let arg = if !file.is_empty() {
        let path = Path::new(&file);
        if !path.is_absolute() || !file.to_lowercase().ends_with(".flatpakref") || !path.is_file() {
            return Err(StoreError::Failed("That install file isn't there any more.".into()));
        }
        format!("--local-filename={file}")
    } else if !app.is_empty() && app.chars().all(|c| c.is_ascii_alphanumeric() || "._-".contains(c)) {
        format!("--details={app}")
    } else {
        return Err(StoreError::Failed("Nothing to open.".into()));
    };
    std::process::Command::new("gnome-software")
        .arg(arg)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .map(|_| ())
        .map_err(|e| StoreError::Unavailable(format!("Couldn't open GNOME Software ({e}).")))
}

/// A second `wisp-store` run (a link clicked while the store is open): bring
/// the window forward and hand it the new links.
pub fn second_run(app: &AppHandle, argv: Vec<String>, cwd: String) {
    let cwd = PathBuf::from(cwd);
    let links: Vec<String> = argv.iter().skip(1).map(|a| absolute(a, &cwd)).filter(|a| parse_arg(a).is_some()).collect();
    if let Some(w) = app.get_webview_window("main") {
        let _ = w.unminimize();
        let _ = w.show();
        let _ = w.set_focus();
    }
    if !links.is_empty() {
        let _ = app.emit("open-links", links);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn appstream_links() {
        assert_eq!(parse_arg("appstream://org.gimp.GIMP"), Some(Request::App("org.gimp.GIMP".into())));
        assert_eq!(parse_arg("appstream:org.gnome.Maps.desktop"), Some(Request::App("org.gnome.Maps".into())));
        assert_eq!(parse_arg("appstream://org.videolan.VLC/"), Some(Request::App("org.videolan.VLC".into())));
        assert_eq!(parse_arg("appstream://org.x.Y?utm=1"), Some(Request::App("org.x.Y".into())));
        assert_eq!(parse_arg("appstream://"), None);
        assert_eq!(parse_arg("appstream://a b;rm"), None);
    }

    #[test]
    fn flatpak_links_and_files() {
        assert_eq!(
            parse_arg("flatpak+https://dl.flathub.org/repo/appstream/org.gimp.GIMP.flatpakref"),
            Some(Request::RefUrl("https://dl.flathub.org/repo/appstream/org.gimp.GIMP.flatpakref".into()))
        );
        assert_eq!(
            parse_arg("file:///home/me/Downloads/My%20App.flatpakref"),
            Some(Request::RefFile("/home/me/Downloads/My App.flatpakref".into()))
        );
        assert_eq!(parse_arg("/tmp/x.flatpakref"), Some(Request::RefFile("/tmp/x.flatpakref".into())));
        assert_eq!(parse_arg("/tmp/x.rpm"), None);
        assert_eq!(parse_arg("https://flathub.org/apps/org.gimp.GIMP"), None);
    }

    #[test]
    fn absolute_paths() {
        let cwd = Path::new("/home/me/Downloads");
        assert_eq!(absolute("a.flatpakref", cwd), "/home/me/Downloads/a.flatpakref");
        assert_eq!(absolute("/tmp/a.flatpakref", cwd), "/tmp/a.flatpakref");
        assert_eq!(absolute("appstream:org.x.Y", cwd), "appstream:org.x.Y");
        assert_eq!(absolute("file:///tmp/a.flatpakref", cwd), "file:///tmp/a.flatpakref");
    }

    #[test]
    fn reads_flatpakref() {
        let text = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/test-fixtures/gimp.flatpakref")).unwrap();
        let r = parse_ref(&text).unwrap();
        assert_eq!(r.name, "org.gimp.GIMP");
        assert_eq!(r.title, "GNU Image Manipulation Program");
        assert!(is_flathub(&r.url));
        assert!(!r.is_runtime);
        assert_eq!(parse_ref("[Flatpak Repo]\nUrl=https://x\n"), None);
    }

    #[test]
    fn flathub_or_not() {
        assert!(is_flathub("https://dl.flathub.org/repo/"));
        assert!(!is_flathub("https://dl.flathub.org/beta-repo/"));
        assert!(!is_flathub("https://registry.fedoraproject.org/"));
        assert!(!is_flathub("https://dl.flathub.org.evil.example/repo/"));
        assert_eq!(host("https://user@dl.flathub.org:443/repo/"), "dl.flathub.org");
        assert!(is_flathub("https://dl.flathub.org:443/repo/"));
    }
}
