//! Distro packages through PackageKit (D-5.01-6): the same layer GNOME
//! Software and KDE Discover use, with a back end for each package manager
//! (dnf5 on Fedora, apt on Debian and Ubuntu, zypper on openSUSE, …).
//! PackageKit asks for a password through the desktop's own prompt.
//!
//! Written for the PackageKit 1.x D-Bus API that distros ship today
//! (interface `org.freedesktop.PackageKit`, `Package` signal, the 1.x enum
//! numbers). PackageKit 2.0 renames the interfaces; the store will need a
//! second path then.

use std::collections::HashSet;

use futures_util::StreamExt;
use zbus::zvariant::{DynamicType, OwnedObjectPath};
use zbus::{Connection, Proxy};

use crate::error::{Result, StoreError};
use crate::model::{Done, Progress};

const DEST: &str = "org.freedesktop.PackageKit";

// PackageKit 1.x bitfields: 1 << enum value.
const FILTER_NONE: u64 = 1 << 1;
const FILTER_INSTALLED: u64 = 1 << 2;
const FILTER_NOT_INSTALLED: u64 = 1 << 3;
const FILTER_NEWEST: u64 = 1 << 16;
const FLAG_ONLY_TRUSTED: u64 = 1 << 1;
const INFO_INSTALLED: u32 = 1;
const EXIT_SUCCESS: u32 = 1;
const EXIT_CANCELLED: u32 = 3;

#[derive(Debug, Clone)]
pub struct Pkg {
    pub info: u32,
    /// "name;version;arch;repo"
    pub id: String,
    #[allow(dead_code)]
    pub summary: String,
}

impl Pkg {
    pub fn name(&self) -> &str {
        self.id.split(';').next().unwrap_or("")
    }
    pub fn version(&self) -> &str {
        self.id.split(';').nth(1).unwrap_or("")
    }
}

/// Pick the package id to install from what Resolve found: this computer's
/// architecture first, then noarch.
pub fn best(pkgs: &[Pkg], name: &str) -> Option<String> {
    let arch = std::env::consts::ARCH;
    let mine: Vec<&Pkg> = pkgs.iter().filter(|p| p.name() == name && p.info != INFO_INSTALLED).collect();
    mine.iter()
        .find(|p| p.id.split(';').nth(2) == Some(arch))
        .or_else(|| mine.iter().find(|p| p.id.split(';').nth(2) == Some("noarch")))
        .or_else(|| mine.first())
        .map(|p| p.id.clone())
}

fn error_text(code: u32, details: &str) -> StoreError {
    match code {
        // PackageKit 1.x error enum: not-authorized, transaction-cancelled
        48 | 17 => StoreError::Cancelled("You said no to the password prompt, so nothing changed.".into()),
        // no-network, package-download-failed, no-cache, repo-not-available,
        // no-more-mirrors-to-try, cannot-fetch-sources
        2 | 10 | 18 | 37 | 43 | 64 => StoreError::Offline("The distro's package servers didn't answer. Check the internet connection.".into()),
        _ => StoreError::Failed(details.lines().next().unwrap_or("The package manager refused.").to_string()),
    }
}

async fn transaction<B>(method: &str, body: &B, interactive: bool, mut on: impl FnMut(Progress)) -> Result<Vec<Pkg>>
where
    B: serde::Serialize + DynamicType,
{
    let conn = Connection::system().await?;
    let pk = Proxy::new(&conn, DEST, "/org/freedesktop/PackageKit", "org.freedesktop.PackageKit").await?;
    let tid: OwnedObjectPath = pk
        .call("CreateTransaction", &())
        .await
        .map_err(|e| StoreError::Unavailable(format!("PackageKit isn't working on this computer ({e}).")))?;
    let tx = Proxy::new(&conn, DEST, tid.as_str().to_string(), "org.freedesktop.PackageKit.Transaction").await?;
    let mut hints = vec!["background=false".to_string(), format!("interactive={interactive}")];
    if let Ok(lang) = std::env::var("LANG") {
        hints.push(format!("locale={lang}"));
    }
    let _ = tx.call_method("SetHints", &(hints,)).await;

    let mut package = tx.receive_signal("Package").await?;
    let mut packages = tx.receive_signal("Packages").await?;
    let mut finished = tx.receive_signal("Finished").await?;
    let mut errors = tx.receive_signal("ErrorCode").await?;
    let mut percent = tx.receive_property_changed::<u32>("Percentage").await;

    tx.call_method(method, body).await?;

    let mut found = Vec::new();
    let mut failed: Option<StoreError> = None;
    loop {
        tokio::select! {
            Some(msg) = package.next() => {
                if let Ok((info, id, summary)) = msg.body().deserialize::<(u32, String, String)>() {
                    if interactive {
                        on(Progress { percent: None, text: format!("Working on {}", id.split(';').next().unwrap_or("")) });
                    }
                    found.push(Pkg { info, id, summary });
                }
            }
            Some(msg) = packages.next() => {
                if let Ok((list,)) = msg.body().deserialize::<(Vec<(u32, u32, String, String)>,)>() {
                    found.extend(list.into_iter().map(|(info, _, id, summary)| Pkg { info, id, summary }));
                }
            }
            Some(change) = percent.next() => {
                if let Ok(p) = change.get().await {
                    // 101 means "can't tell".
                    on(Progress { percent: (p <= 100).then_some(p as u8), text: "Installing".into() });
                }
            }
            Some(msg) = errors.next() => {
                if let Ok((code, details)) = msg.body().deserialize::<(u32, String)>() {
                    failed = Some(error_text(code, &details));
                }
            }
            Some(msg) = finished.next() => {
                let (exit, _runtime) = msg.body().deserialize::<(u32, u32)>().unwrap_or((0, 0));
                if exit == EXIT_SUCCESS {
                    return Ok(found);
                }
                if exit == EXIT_CANCELLED {
                    return Err(StoreError::Cancelled("Stopped before it finished, so nothing changed.".into()));
                }
                return Err(failed.unwrap_or_else(|| StoreError::Failed("The package manager couldn't finish.".into())));
            }
            else => return Err(failed.unwrap_or_else(|| StoreError::Failed("PackageKit stopped answering.".into()))),
        }
    }
}

/// Which of these package names are installed.
pub async fn installed_names(names: &[String]) -> HashSet<String> {
    let mut out = HashSet::new();
    for chunk in names.chunks(400) {
        if let Ok(pkgs) = transaction("Resolve", &(FILTER_INSTALLED, chunk.to_vec()), false, |_| {}).await {
            out.extend(pkgs.iter().filter(|p| p.info == INFO_INSTALLED).map(|p| p.name().to_string()));
        }
    }
    out
}

pub async fn is_installed(name: &str) -> bool {
    installed_names(&[name.to_string()]).await.contains(name)
}

pub async fn install(name: &str, mut on: impl FnMut(Progress)) -> Result<Done> {
    on(Progress { percent: None, text: "Finding the package".into() });
    let pkgs = transaction("Resolve", &(FILTER_NOT_INSTALLED | FILTER_NEWEST, vec![name.to_string()]), false, |_| {}).await?;
    let Some(id) = best(&pkgs, name) else {
        if is_installed(name).await {
            return Ok(Done::default());
        }
        return Err(StoreError::Failed(format!("The distro's packages don't have {name} any more.")));
    };
    transaction("InstallPackages", &(FLAG_ONLY_TRUSTED, vec![id]), true, on).await?;
    Ok(Done::default())
}

pub async fn remove(name: &str, on: impl FnMut(Progress)) -> Result<Done> {
    let pkgs = transaction("Resolve", &(FILTER_INSTALLED, vec![name.to_string()]), false, |_| {}).await?;
    let ids: Vec<String> = pkgs.iter().filter(|p| p.info == INFO_INSTALLED && p.name() == name).map(|p| p.id.clone()).collect();
    if ids.is_empty() {
        return Err(StoreError::Failed("It isn't installed any more.".into()));
    }
    transaction("RemovePackages", &(FLAG_ONLY_TRUSTED, ids, true, false), true, on).await?;
    Ok(Done::default())
}

/// Every package with an update waiting.
pub async fn updates() -> Result<Vec<Pkg>> {
    transaction("GetUpdates", &(FILTER_NONE,), false, |_| {}).await
}

pub async fn update(ids: Vec<String>, on: impl FnMut(Progress)) -> Result<Done> {
    if ids.is_empty() {
        return Ok(Done::default());
    }
    transaction("UpdatePackages", &(FLAG_ONLY_TRUSTED, ids), true, on).await?;
    Ok(Done::default())
}

/// The version that would be installed (for an app's page).
pub async fn available_version(name: &str) -> Option<String> {
    let pkgs = transaction("Resolve", &(FILTER_NEWEST, vec![name.to_string()]), false, |_| {}).await.ok()?;
    pkgs.iter().find(|p| p.name() == name).map(|p| p.version().to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn picks_this_arch() {
        let p = |id: &str| Pkg { info: 2, id: id.into(), summary: String::new() };
        let list = vec![p("gimp;3.0;i686;fedora"), p(&format!("gimp;3.0;{};fedora", std::env::consts::ARCH)), p("gimp-help;1;noarch;fedora")];
        assert_eq!(best(&list, "gimp").unwrap(), format!("gimp;3.0;{};fedora", std::env::consts::ARCH));
        let noarch = vec![p("fonts;1;noarch;fedora")];
        assert_eq!(best(&noarch, "fonts").unwrap(), "fonts;1;noarch;fedora");
        assert_eq!(list[1].version(), "3.0");
    }
}
