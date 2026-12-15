//! Apps: Flathub and the distro's own packages merged into one list,
//! open-source only (D-5.01-3), Flathub first when an app is in both
//! (D-5.01-4). The first page shows Flathub's popular, trending and new rows
//! (D-5.02-2).

use std::collections::HashSet;

use serde::Serialize;
use tauri::ipc::Channel;
use tokio::sync::OnceCell;

use crate::error::{Result, StoreError};
use crate::model::{AppDetails, Card, Done, Progress, State};
use crate::{appstream, flathub, flatpak, packagekit, platform, rpmostree};

/// Every app id on Flathub, to drop distro copies of Flathub apps.
async fn flathub_ids() -> &'static HashSet<String> {
    static IDS: OnceCell<HashSet<String>> = OnceCell::const_new();
    IDS.get_or_try_init(|| async {
        let url = format!(
            "{}/appstream",
            std::env::var("WISP_STORE_FLATHUB_API").unwrap_or_else(|_| "https://flathub.org/api/v2".into())
        );
        crate::net::get_json::<Vec<String>>(&url, "Flathub").await.map(|v| v.into_iter().collect())
    })
    .await.unwrap_or_else(|_| {
        static EMPTY: std::sync::OnceLock<HashSet<String>> = std::sync::OnceLock::new();
        EMPTY.get_or_init(HashSet::new)
    })
}

/// Distro apps only when the distro can install them here.
async fn distro_enabled() -> bool {
    !platform::get().await.packages.is_empty()
}

/// Distro apps Flathub doesn't have.
async fn distro_only(list: impl Iterator<Item = &'static appstream::Component>) -> Vec<&'static appstream::Component> {
    let ids = flathub_ids().await;
    list.filter(|c| !ids.contains(&c.id)).collect()
}

#[derive(Serialize)]
pub struct Home {
    pub popular: Vec<Card>,
    pub trending: Vec<Card>,
    pub new: Vec<Card>,
}

#[tauri::command]
pub async fn home() -> Result<Home> {
    let (popular, trending, new) = tokio::join!(
        flathub::collection("popular", 18),
        flathub::collection("trending", 18),
        flathub::collection("recently-added", 18),
    );
    let popular = popular?;
    Ok(Home { popular, trending: trending.unwrap_or_default(), new: new.unwrap_or_default() })
}

#[derive(Serialize)]
pub struct CategoryPage {
    pub apps: Vec<Card>,
    pub pages: u32,
    /// The distro's own apps in this category that Flathub doesn't have.
    pub distro: Vec<Card>,
}

#[tauri::command]
pub async fn category_apps(category: String, page: u32) -> Result<CategoryPage> {
    let (apps, pages) = flathub::category(&category, page, 36).await?;
    let mut distro = Vec::new();
    if page <= 1 && distro_enabled().await {
        let cat = appstream::catalog().await.iter().filter(|c| !c.console && appstream::in_category(c, &category));
        distro = distro_only(cat).await.into_iter().take(60).map(appstream::card).collect();
    }
    Ok(CategoryPage { apps, pages, distro })
}

#[tauri::command]
pub async fn search_apps(query: String) -> Result<Vec<Card>> {
    let query = query.trim().to_string();
    if query.is_empty() {
        return Ok(Vec::new());
    }
    let flathub = flathub::search(&query, 30).await;
    let mut cards = match &flathub {
        Ok(list) => list.clone(),
        Err(_) => Vec::new(),
    };
    if distro_enabled().await {
        let shown: HashSet<String> = cards.iter().map(|c| c.id.clone()).collect();
        let mut hits: Vec<(&appstream::Component, u32)> = appstream::catalog()
            .await
            .iter()
            .map(|c| (c, appstream::score(c, &query)))
            .filter(|(c, s)| *s > 0 && !shown.contains(&c.id))
            .collect();
        hits.sort_by(|a, b| b.1.cmp(&a.1));
        let only = distro_only(hits.into_iter().map(|(c, _)| c)).await;
        cards.extend(only.into_iter().take(20).map(appstream::card));
    }
    if cards.is_empty() {
        flathub?;
    }
    Ok(cards)
}

#[tauri::command]
pub async fn app_details(id: String, source: String) -> Result<AppDetails> {
    if source == "distro" {
        let c = appstream::find(&id).await.ok_or_else(|| StoreError::Failed("This app isn't in the distro's list any more.".into()))?;
        let mut d = appstream::details(c);
        if platform::get().await.packages == "packagekit" {
            if let Some(v) = packagekit::available_version(&c.pkgname).await {
                if !v.is_empty() {
                    d.version = v;
                }
            }
        }
        return Ok(d);
    }
    let (raw, scope) = flatpak::split_identity(&id);
    let mut details = flathub::details(raw).await?;
    if scope.is_some() { details.id = id; }
    Ok(details)
}

#[tauri::command]
pub async fn app_state(id: String, source: String, package: String) -> State {
    if source == "flathub" {
        let installed = flatpak::find(&id).await.is_some();
        return State { installed, can_open: installed, ..Default::default() };
    }
    let p = platform::get().await;
    let name = if package.is_empty() {
        appstream::find(&id).await.map(|c| c.pkgname.clone()).unwrap_or_default()
    } else {
        package
    };
    let can_open = appstream::find(&id).await.is_some_and(|c| !c.console);
    match p.packages {
        "rpm-ostree" => {
            let (installed, pending) = rpmostree::state(&name).await;
            State { installed, pending_restart: pending, can_open: installed && !pending && can_open, update: false }
        }
        "packagekit" => {
            let installed = packagekit::is_installed(&name).await;
            State { installed, can_open: installed && can_open, ..Default::default() }
        }
        _ => State::default(),
    }
}

async fn package_of(id: &str, package: String) -> Result<String> {
    if !package.is_empty() {
        return Ok(package);
    }
    appstream::find(id)
        .await
        .map(|c| c.pkgname.clone())
        .ok_or_else(|| StoreError::Failed("This app isn't in the distro's list any more.".into()))
}

pub async fn install(id: &str, source: &str, package: String, on: impl FnMut(Progress)) -> Result<Done> {
    match source {
        "flathub" => {
            if !platform::get().await.flatpak {
                return Err(StoreError::Unavailable("Flatpak isn't installed, so Flathub apps can't be added here.".into()));
            }
            flatpak::install(id, on).await
        }
        "distro" => {
            let name = package_of(id, package).await?;
            match platform::get().await.packages {
                "rpm-ostree" => rpmostree::install(&name, on).await,
                "packagekit" => packagekit::install(&name, on).await,
                _ => Err(StoreError::Unavailable("This distro's packages can't be installed from the store.".into())),
            }
        }
        _ => Err(StoreError::Failed("Unknown source.".into())),
    }
}

pub async fn remove(id: &str, source: &str, package: String, on: impl FnMut(Progress)) -> Result<Done> {
    match source {
        "flathub" => flatpak::remove(id, on).await,
        "distro" => {
            let name = package_of(id, package).await?;
            match platform::get().await.packages {
                "rpm-ostree" => rpmostree::remove(&name, on).await,
                "packagekit" => packagekit::remove(&name, on).await,
                _ => Err(StoreError::Unavailable("This distro's packages can't be removed from the store.".into())),
            }
        }
        _ => Err(StoreError::Failed("Unknown source.".into())),
    }
}

#[tauri::command]
pub async fn install_app(id: String, source: String, package: String, progress: Channel<Progress>) -> Result<Done> {
    let _mutation = crate::proc::mutation_guard().await;
    install(&id, &source, package, |p| {
        let _ = progress.send(p);
    })
    .await
}

#[tauri::command]
pub async fn remove_app(id: String, source: String, package: String, progress: Channel<Progress>) -> Result<Done> {
    let _mutation = crate::proc::mutation_guard().await;
    remove(&id, &source, package, |p| {
        let _ = progress.send(p);
    })
    .await
}

#[tauri::command]
pub async fn open_app(id: String, source: String) -> Result<()> {
    if source == "flathub" {
        return flatpak::launch(&id);
    }
    let c = appstream::find(&id).await.ok_or_else(|| StoreError::Failed("Couldn't find how to open it.".into()))?;
    let desktop = if c.desktop_id.is_empty() { format!("{}.desktop", c.id) } else { c.desktop_id.clone() };
    std::process::Command::new("gtk-launch")
        .arg(desktop.trim_end_matches(".desktop"))
        .stdin(std::process::Stdio::null())
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .map(|_| ())
        .map_err(|e| StoreError::Failed(format!("Couldn't open it ({e}).")))
}
