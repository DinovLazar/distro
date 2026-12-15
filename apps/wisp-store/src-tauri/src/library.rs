//! The Installed and Updates pages (D-5.02-3): everything the store can
//! install, from every source, in one place.

use std::collections::HashSet;

use serde::Serialize;
use tauri::ipc::Channel;

use crate::error::{Result, StoreError};
use crate::model::{Card, Done, Installed, Progress, Update};
use crate::{addons, appstream, flatpak, packagekit, platform, rpmostree, skills};

#[derive(Serialize, Default)]
pub struct Library {
    pub apps: Vec<Installed>,
    pub skills: Vec<Installed>,
    pub addons: Vec<Installed>,
}

async fn flatpak_apps() -> Vec<Installed> {
    let mut out: Vec<Installed> = flatpak::installed()
        .await
        .into_iter()
        .map(|a| Installed {
            card: Card {
                kind: "app",
                icon: crate::icons::or_themed(&a.id, flatpak::icon(&a.id, &a.installation)),
                name: if a.name.is_empty() { a.id.clone() } else { a.name.clone() },
                id: flatpak::identity(&a),
                source: "flathub",
                ..Default::default()
            },
            version: a.version,
            locked: false,
            pending_restart: false,
        })
        .collect();
    out.sort_by_key(|i| i.card.name.to_lowercase());
    out
}

async fn distro_apps() -> Vec<Installed> {
    let p = platform::get().await;
    let catalog = appstream::catalog().await;
    match p.packages {
        "packagekit" => {
            let names: Vec<String> = catalog.iter().filter(|c| !c.console).map(|c| c.pkgname.clone()).collect::<HashSet<_>>().into_iter().collect();
            let have = packagekit::installed_names(&names).await;
            catalog
                .iter()
                .filter(|c| !c.console && have.contains(&c.pkgname))
                .map(|c| Installed { card: appstream::card(c), ..Default::default() })
                .collect()
        }
        "rpm-ostree" => {
            let Ok((now, next)) = rpmostree::layered().await else { return Vec::new() };
            let all: Vec<String> = next.iter().chain(now.iter()).cloned().collect::<HashSet<_>>().into_iter().collect();
            let mut out: Vec<Installed> = all
                .into_iter()
                .map(|pkg| {
                    let card = catalog.iter().find(|c| c.pkgname == pkg).map(appstream::card).unwrap_or_else(|| Card {
                        kind: "app",
                        id: pkg.clone(),
                        name: pkg.clone(),
                        summary: "A package added to the system".into(),
                        source: "distro",
                        ..Default::default()
                    });
                    Installed {
                        card,
                        pending_restart: next.contains(&pkg) != now.contains(&pkg),
                        ..Default::default()
                    }
                })
                .collect();
            out.sort_by_key(|i| i.card.name.to_lowercase());
            out
        }
        _ => Vec::new(),
    }
}

#[tauri::command]
pub async fn installed() -> Library {
    let (mut apps, distro, skill_cards, extensions, plugins) = tokio::join!(
        flatpak_apps(),
        distro_apps(),
        skills::installed_cards(),
        addons::installed_extensions(),
        addons::installed_plugins(),
    );
    apps.extend(distro);
    let mut addons_list = extensions;
    addons_list.extend(plugins);
    Library {
        apps,
        skills: skill_cards.into_iter().map(|card| Installed { card, ..Default::default() }).collect(),
        addons: addons_list,
    }
}

#[derive(Serialize, Default)]
pub struct Updates {
    pub items: Vec<Update>,
    /// A line about updates the store doesn't do (the system image).
    pub note: String,
}

const SYSTEM_PACKAGES: &str = "system-packages";

#[tauri::command]
pub async fn updates() -> Result<Updates> {
    let p = platform::get().await;
    let (flat, skill_names, plugins, extensions) =
        tokio::join!(flatpak::updates(), skills::updates(), addons::plugin_updates(), addons::extension_updates());
    let mut items: Vec<Update> = flat?
        .into_iter()
        .map(|(a, to)| Update {
            card: Card {
                kind: "app",
                icon: crate::icons::or_themed(&a.id, flatpak::icon(&a.id, &a.installation)),
                name: if a.name.is_empty() { a.id.clone() } else { a.name.clone() },
                id: flatpak::identity(&a),
                source: "flathub",
                ..Default::default()
            },
            from: a.version,
            to,
            automatic: false,
        })
        .collect();
    let mut note = String::new();
    match p.packages {
        "packagekit" => {
            { let pkgs = packagekit::updates().await?;
                if !pkgs.is_empty() {
                    items.push(Update {
                        card: Card {
                            kind: "app",
                            id: SYSTEM_PACKAGES.into(),
                            name: "System packages".into(),
                            summary: format!("{} {} from {}", pkgs.len(), if pkgs.len() == 1 { "package" } else { "packages" }, p.distro),
                            source: "distro",
                            ..Default::default()
                        },
                        ..Default::default()
                    });
                }
            }
        }
        "rpm-ostree" => {
            note = if p.wisp {
                "Wisp itself updates in the background and is ready after a restart.".into()
            } else {
                "The system itself updates in the background and is ready after a restart.".into()
            };
        }
        _ => {}
    }
    let skill_ids = skills::installed_map();
    for name in skill_names? {
        let id = skill_ids.get(&name).cloned().unwrap_or_else(|| name.clone());
        items.push(Update { card: Card { kind: "skill", id, name, source: "hub", ..Default::default() }, ..Default::default() });
    }
    items.extend(plugins?);
    items.extend(extensions?);
    Ok(Updates { items, note })
}

async fn update_one(kind: &str, id: &str, on: &mut impl FnMut(Progress)) -> Result<Done> {
    match kind {
        "app" if id == SYSTEM_PACKAGES => {
            let ids = packagekit::updates().await?.into_iter().map(|p| p.id).collect();
            packagekit::update(ids, &mut *on).await
        }
        "app" => flatpak::update(Some(id), &mut *on).await,
        "skill" => {
            let name = skills::installed_map()
                .into_iter()
                .find(|(n, i)| i == id || n == id)
                .map(|(n, _)| n)
                .ok_or_else(|| StoreError::Failed("It isn't installed any more.".into()))?;
            skills::update(Some(&name)).await
        }
        "plugin" => addons::update_plugin(id).await,
        "extension" => Ok(Done { relogin: true, message: "GNOME applies it the next time you log in.".into(), ..Default::default() }),
        _ => Err(StoreError::Failed("Unknown kind.".into())),
    }
}

#[tauri::command]
pub async fn update_item(kind: String, id: String, progress: Channel<Progress>) -> Result<Done> {
    let _mutation = crate::proc::mutation_guard().await;
    let mut on = |p: Progress| {
        let _ = progress.send(p);
    };
    update_one(&kind, &id, &mut on).await
}

/// Update everything listed. Stops at the first failure and says which.
#[tauri::command]
pub async fn update_all(progress: Channel<Progress>) -> Result<Done> {
    let _mutation = crate::proc::mutation_guard().await;
    let list = updates().await?.items;
    let mut on = |p: Progress| {
        let _ = progress.send(p);
    };
    let mut done = Done::default();
    let mut flatpak_done = false;
    for item in list.iter().filter(|u| !u.automatic) {
        let k = item.card.kind;
        if k == "app" && item.card.source == "flathub" {
            if flatpak_done {
                continue;
            }
            // One run updates every app and the runtimes under them.
            on(Progress { percent: None, text: "Updating apps".into() });
            flatpak::update(None, &mut on).await?;
            flatpak_done = true;
            continue;
        }
        on(Progress { percent: None, text: format!("Updating {}", item.card.name) });
        let r = update_one(k, &item.card.id, &mut on)
            .await
            .map_err(|e| StoreError::Failed(format!("{}: {e}", item.card.name)))?;
        done.restart |= r.restart;
        done.relogin |= r.relogin;
    }
    Ok(done)
}

/// Install or remove anything from one place, for the window's buttons.
#[tauri::command]
pub async fn remove_item(kind: String, id: String, source: String, progress: Channel<Progress>) -> Result<Done> {
    let _mutation = crate::proc::mutation_guard().await;
    let on = |p: Progress| {
        let _ = progress.send(p);
    };
    match kind.as_str() {
        "app" => crate::apps::remove(&id, &source, String::new(), on).await,
        "skill" => skills::remove_skill(id).await,
        "extension" => addons::remove_extension(id).await,
        "plugin" => addons::remove_plugin(id).await,
        _ => Err(StoreError::Failed("Unknown kind.".into())),
    }
}
