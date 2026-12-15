//! Installing, removing and updating Flathub apps with Flatpak itself
//! (D-5.01-6). The store uses the `flatpak` command: it is the same on every
//! distro, asks for a password through the desktop's own prompt when the
//! system needs one, and prints its progress.
//!
//! Apps go into the system installation when Flathub is set up there (as on
//! Wisp and Fedora), otherwise into the user's own, adding Flathub there
//! first.

use std::path::PathBuf;

use crate::error::{Result, StoreError};
use crate::model::{Done, Progress};
use crate::proc;

const FLATHUB_REPO: &str = "https://dl.flathub.org/repo/flathub.flatpakrepo";

#[derive(Debug, Clone, PartialEq)]
pub struct Remote {
    pub name: String,
    /// "system" or "user"
    pub installation: String,
}

/// `flatpak remotes --columns=name,url,options` → the Flathub remote,
/// system first.
pub fn parse_remotes(text: &str) -> Option<Remote> {
    let mut found: Vec<Remote> = text
        .lines()
        .filter_map(|l| {
            let cols: Vec<&str> = l.split('\t').collect();
            let (name, url, options) = (cols.first()?.trim(), cols.get(1).unwrap_or(&"").trim(), cols.get(2).unwrap_or(&"").trim());
            let flathub = reqwest::Url::parse(url).ok().is_some_and(|u| u.scheme() == "https" && u.host_str() == Some("dl.flathub.org"));
            let disabled = options.contains("disabled");
            (flathub && !disabled && !url.contains("flathub-beta")).then(|| Remote {
                name: name.to_string(),
                installation: if options.contains("user") { "user".into() } else { "system".into() },
            })
        })
        .collect();
    found.sort_by_key(|r| r.installation != "system");
    found.into_iter().next()
}

async fn remote(scope: Option<&str>) -> Result<Remote> {
    let mut args = vec!["remotes", "--columns=name,url,options"];
    if let Some(scope) = scope { args.push(if scope == "user" { "--user" } else { "--system" }); }
    let out = proc::output("flatpak", &args).await?;
    if !out.ok { return Err(failure(&out.text)); }
    if let Some(mut r) = parse_remotes(&out.text) {
        if let Some(scope) = scope { r.installation = scope.to_string(); }
        return Ok(r);
    }
    // No Flathub yet: add it for this user only, which needs no password.
    let scope = scope.unwrap_or("user");
    let add = proc::output("flatpak", &["remote-add", if scope == "user" { "--user" } else { "--system" }, "--if-not-exists", "flathub", FLATHUB_REPO]).await?;
    if !add.ok {
        return Err(StoreError::Failed(format!("Couldn't add Flathub: {}", crate::hermes::gist(&add.text))));
    }
    Ok(Remote { name: "flathub".into(), installation: scope.into() })
}

#[derive(Debug, Clone, Default, PartialEq)]
pub struct App {
    pub id: String,
    pub name: String,
    pub version: String,
    /// "system" or "user"
    pub installation: String,
    pub origin: String,
}

/// `flatpak list --app --columns=application,name,version,installation,origin`
pub fn parse_list(text: &str) -> Vec<App> {
    text.lines()
        .filter_map(|l| {
            let c: Vec<&str> = l.split('\t').map(str::trim).collect();
            let id = c.first()?.to_string();
            if id.is_empty() || id.contains(' ') {
                return None;
            }
            Some(App {
                id,
                name: c.get(1).unwrap_or(&"").to_string(),
                version: c.get(2).unwrap_or(&"").to_string(),
                installation: c.get(3).unwrap_or(&"system").to_string(),
                origin: c.get(4).unwrap_or(&"").to_string(),
            })
        })
        .collect()
}

async fn installed_checked() -> Result<Vec<App>> {
    let out = proc::output("flatpak", &["list", "--app", "--columns=application,name,version,installation,origin"]).await?;
    if out.ok { Ok(parse_list(&out.text)) } else { Err(failure(&out.text)) }
}
pub async fn installed() -> Vec<App> { installed_checked().await.unwrap_or_default() }

pub fn identity(app: &App) -> String { format!("{}::{}", app.id, app.installation) }
pub fn split_identity(id: &str) -> (&str, Option<&str>) {
    match id.rsplit_once("::") {
        Some((id, scope @ ("user" | "system"))) => (id, Some(scope)),
        _ => (id, None),
    }
}
pub async fn find(id: &str) -> Option<App> {
    let (id, scope) = split_identity(id);
    installed().await.into_iter().find(|a| a.id == id && scope.is_none_or(|s| a.installation == s))
}

fn flag(installation: &str) -> String {
    if installation == "user" { "--user".into() } else { "--system".into() }
}

/// What a failed flatpak run said, as a sentence.
fn failure(text: &str) -> StoreError {
    let low = text.to_lowercase();
    if low.contains("not allowed") || low.contains("not authorized") || low.contains("authentication") {
        StoreError::Cancelled("You said no to the password prompt, so nothing changed.".into())
    } else if low.contains("could not resolve") || low.contains("unable to connect") || low.contains("while fetching") {
        StoreError::Offline("Flathub didn't answer. Check the internet connection.".into())
    } else {
        StoreError::Failed(crate::hermes::gist(text).trim_start_matches("error: ").trim_start_matches("Error: ").to_string())
    }
}

/// Turns Flatpak's lines into what the window shows.
fn progress(p: Progress) -> Progress {
    let text = if p.text.starts_with("Installing") || p.text.starts_with("Updating") || p.text.starts_with("Uninstalling") {
        p.text.split('…').next().unwrap_or(&p.text).trim().trim_end_matches("...").to_string()
    } else if p.percent.is_some() {
        "Downloading".into()
    } else {
        p.text.clone()
    };
    Progress { percent: p.percent, text }
}

pub async fn install(id: &str, mut on: impl FnMut(Progress)) -> Result<Done> {
    let (id, scope) = split_identity(id);
    let remote = remote(scope).await?;
    on(Progress { percent: None, text: "Getting ready".into() });
    let args = vec!["install".into(), flag(&remote.installation), "-y".into(), remote.name.clone(), id.to_string()];
    let out = proc::run("flatpak", &args, |p| on(progress(p))).await?;
    if out.ok || out.text.contains("is already installed") {
        Ok(Done::default())
    } else {
        Err(failure(&out.text))
    }
}

pub async fn remove(id: &str, mut on: impl FnMut(Progress)) -> Result<Done> {
    let app = find(id).await.ok_or_else(|| StoreError::Failed("It isn't installed any more.".into()))?;
    let args = vec!["uninstall".into(), flag(&app.installation), "-y".into(), app.id.clone()];
    let out = proc::run("flatpak", &args, |p| on(progress(p))).await?;
    if out.ok { Ok(Done::default()) } else { Err(failure(&out.text)) }
}

/// Apps with a newer version: (id, installation, new version).
pub fn parse_updates(text: &str) -> Vec<(String, String)> {
    text.lines()
        .filter_map(|l| {
            let c: Vec<&str> = l.split('\t').map(str::trim).collect();
            let id = c.first()?.to_string();
            (!id.is_empty() && !id.contains(' ')).then(|| (id, c.get(1).unwrap_or(&"").to_string()))
        })
        .collect()
}

pub async fn updates() -> Result<Vec<(App, String)>> {
    if !crate::platform::get().await.flatpak { return Ok(Vec::new()); }
    let apps = installed_checked().await?;
    let mut out = Vec::new();
    for inst in ["--system", "--user"] {
        let res = proc::output("flatpak", &["remote-ls", inst, "--updates", "--app", "--columns=application,version"]).await?;
        if !res.ok { return Err(failure(&res.text)); }
        for (id, version) in parse_updates(&res.text) {
            let installation = inst.trim_start_matches("--");
            if let Some(app) = apps.iter().find(|a| a.id == id && a.installation == installation) {
                if !out.iter().any(|(a, _): &(App, String)| a.id == id && a.installation == installation) {
                    out.push((app.clone(), version));
                }
            }
        }
    }
    Ok(out)
}

/// Update one app, or everything (apps and the runtimes under them).
pub async fn update(id: Option<&str>, mut on: impl FnMut(Progress)) -> Result<Done> {
    let mut runs: Vec<Vec<String>> = Vec::new();
    match id {
        Some(id) => {
            let app = find(id).await.ok_or_else(|| StoreError::Failed("It isn't installed any more.".into()))?;
            runs.push(vec!["update".into(), flag(&app.installation), "-y".into(), app.id.clone()]);
        }
        None => {
            let apps = installed().await;
            for inst in ["system", "user"] {
                if apps.iter().any(|a| a.installation == inst) {
                    runs.push(vec!["update".into(), flag(inst), "-y".into()]);
                }
            }
        }
    }
    for args in runs {
        let out = proc::run("flatpak", &args, |p| on(progress(p))).await?;
        if !out.ok {
            return Err(failure(&out.text));
        }
    }
    Ok(Done::default())
}

pub fn launch(id: &str) -> Result<()> {
    let (id, scope) = split_identity(id);
    std::process::Command::new("flatpak")
        .arg("run")
        .args(scope.map(|s| format!("--{s}")))
        .arg(id)
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .map(|_| ())
        .map_err(|e| StoreError::Failed(format!("Couldn't open it ({e}).")))
}

/// The app's icon from Flatpak's exports, as a data: URL.
pub fn icon(id: &str, installation: &str) -> String {
    let home = std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default();
    let base = if installation == "user" {
        home.join(".local/share/flatpak/exports/share/icons/hicolor")
    } else {
        PathBuf::from("/var/lib/flatpak/exports/share/icons/hicolor")
    };
    for size in ["128x128", "256x256", "scalable", "64x64", "512x512", "48x48"] {
        for ext in ["png", "svg"] {
            let p = base.join(size).join("apps").join(format!("{id}.{ext}"));
            if let Some(url) = crate::icons::data_url(&p) {
                return url;
            }
        }
    }
    String::new()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identities_preserve_installation() {
        let app = App { id: "org.test.App".into(), installation: "user".into(), ..Default::default() };
        assert_eq!(split_identity(&identity(&app)), ("org.test.App", Some("user")));
        assert_eq!(split_identity("org.test.App"), ("org.test.App", None));
    }

    #[test]
    fn remotes() {
        let t = "fedora\toci+https://registry.fedoraproject.org\tsystem,oci\nflathub\thttps://dl.flathub.org/repo/\tsystem\n";
        assert_eq!(parse_remotes(t), Some(Remote { name: "flathub".into(), installation: "system".into() }));
        let u = "flathub\thttps://dl.flathub.org/repo/\tuser\n";
        assert_eq!(parse_remotes(u).unwrap().installation, "user");
        assert_eq!(parse_remotes("fedora\toci+https://x\tsystem\n"), None);
        let both = "flathub\thttps://dl.flathub.org/repo/\tuser\nflathub\thttps://dl.flathub.org/repo/\tsystem\n";
        assert_eq!(parse_remotes(both).unwrap().installation, "system");
    }

    #[test]
    fn list() {
        let t = "org.gimp.GIMP\tGNU Image Manipulation Program\t3.0.4\tsystem\tflathub\norg.gnome.Calculator\tCalculator\t49.0\tuser\tflathub\n";
        let apps = parse_list(t);
        assert_eq!(apps.len(), 2);
        assert_eq!(apps[1].installation, "user");
        assert_eq!(apps[0].version, "3.0.4");
    }

    #[test]
    fn progress_lines() {
        let p = progress(Progress { percent: None, text: "Installing 1/2… org.gimp.GIMP".into() });
        assert_eq!(p.text, "Installing 1/2");
        let q = progress(Progress { percent: Some(40), text: "████  40%  2.0 MB/s".into() });
        assert_eq!(q.text, "Downloading");
    }

    #[test]
    fn failures() {
        assert!(matches!(failure("error: Not authorized"), StoreError::Cancelled(_)));
        assert!(matches!(failure("error: Unable to connect to dl.flathub.org"), StoreError::Offline(_)));
        assert!(matches!(failure("error: No remote refs found for 'x'"), StoreError::Failed(_)));
    }
}
