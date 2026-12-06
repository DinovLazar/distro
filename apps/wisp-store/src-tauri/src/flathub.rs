//! Flathub through its public web API (D-5.01-6): the home page rows
//! (popular, trending, new, D-5.02-2), categories, search and each app's
//! page. Only apps Flathub marks as free software are shown (D-5.01-3).

use serde::Deserialize;
use serde_json::Value;

use crate::error::Result;
use crate::model::{AppDetails, Card};
use crate::net;

fn api() -> String {
    std::env::var("WISP_STORE_FLATHUB_API").unwrap_or_else(|_| "https://flathub.org/api/v2".into())
}

/// One app in Flathub's search index.
#[derive(Deserialize, Default, Debug)]
#[serde(default)]
pub struct Hit {
    pub app_id: String,
    pub name: String,
    pub summary: String,
    pub icon: Option<String>,
    pub is_free_license: bool,
    pub developer_name: Option<String>,
    pub verification_verified: bool,
    #[serde(rename = "type")]
    pub kind: String,
}

#[derive(Deserialize, Default, Debug)]
#[serde(default)]
pub struct Page {
    pub hits: Vec<Hit>,
    #[serde(rename = "totalPages")]
    pub total_pages: u32,
}

/// The card for a hit, or None for closed-source apps and runtimes.
pub fn card(hit: &Hit) -> Option<Card> {
    if !hit.is_free_license || hit.app_id.is_empty() {
        return None;
    }
    if !hit.kind.is_empty() && hit.kind != "desktop-application" && hit.kind != "console-application" && hit.kind != "desktop" {
        return None;
    }
    Some(Card {
        kind: "app",
        id: hit.app_id.clone(),
        name: hit.name.clone(),
        summary: hit.summary.clone(),
        icon: crate::icons::or_themed(&hit.app_id, hit.icon.clone().unwrap_or_default()),
        source: "flathub",
        by: hit.developer_name.clone().unwrap_or_default(),
        verified: hit.verification_verified,
    })
}

fn cards(page: &Page, limit: usize) -> Vec<Card> {
    page.hits.iter().filter_map(card).take(limit).collect()
}

/// "popular", "trending", "recently-added" or "recently-updated".
pub async fn collection(name: &str, limit: usize) -> Result<Vec<Card>> {
    // Ask for more than shown: closed apps are dropped afterwards.
    let url = format!("{}/collection/{}?page=1&per_page={}", api(), name, limit + 12);
    let page: Page = net::get_json(&url, "Flathub").await?;
    Ok(cards(&page, limit))
}

/// The apps in a main category ("graphics", "game", …), most installed first.
pub async fn category(category: &str, page: u32, per_page: u32) -> Result<(Vec<Card>, u32)> {
    let url = format!(
        "{}/collection/category/{}?page={}&per_page={}&sort_by=installs_last_month",
        api(),
        net::enc(category),
        page.max(1),
        per_page
    );
    let res: Page = net::get_json(&url, "Flathub").await?;
    Ok((cards(&res, usize::MAX), res.total_pages))
}

pub async fn search(query: &str, limit: usize) -> Result<Vec<Card>> {
    let body = serde_json::json!({
        "query": query,
        "filters": [{"filterType": "is_free_license", "value": "true"}],
        "hits_per_page": limit + 8,
        "page": 1,
    });
    let res: Page = net::post_json(&format!("{}/search", api()), &body, "Flathub").await?;
    Ok(cards(&res, limit))
}

fn s(v: &Value, k: &str) -> String {
    v.get(k).and_then(Value::as_str).unwrap_or("").to_string()
}

/// The biggest screenshot size up to 1248 px wide from Flathub's list.
fn screenshot(shot: &Value) -> Option<String> {
    let sizes = shot.get("sizes")?;
    let mut best: Option<(u32, String)> = None;
    let mut consider = |w: u32, src: String| {
        let better = match &best {
            None => true,
            Some((bw, _)) => (w <= 1248 && (w > *bw || *bw > 1248)) || (*bw > 1248 && w < *bw),
        };
        if better && !src.is_empty() {
            best = Some((w, src));
        }
    };
    match sizes {
        // Newer API: [{width, height, scale, src}]
        Value::Array(list) => {
            for size in list {
                let w = s(size, "width").parse().unwrap_or(0);
                consider(w, s(size, "src"));
            }
        }
        // Older API: {"1248x702": url}
        Value::Object(map) => {
            for (k, v) in map {
                let w = k.split('x').next().and_then(|w| w.parse().ok()).unwrap_or(0);
                consider(w, v.as_str().unwrap_or("").to_string());
            }
        }
        _ => {}
    }
    best.map(|(_, src)| src)
}

pub fn details_from(app: &Value, summary: Option<&Value>) -> AppDetails {
    let release = app.get("releases").and_then(Value::as_array).and_then(|r| r.first());
    let verified = app
        .get("metadata")
        .and_then(|m| m.get("flathub::verification::verified"))
        .map(|v| v.as_bool().unwrap_or(false) || v.as_str() == Some("true"))
        .unwrap_or(false);
    AppDetails {
        id: s(app, "id"),
        name: s(app, "name"),
        summary: s(app, "summary"),
        description: s(app, "description"),
        icon: crate::icons::or_themed(&s(app, "id"), s(app, "icon")),
        developer: app
            .get("developer_name")
            .and_then(Value::as_str)
            .or_else(|| app.get("developer").and_then(|d| d.get("name")).and_then(Value::as_str))
            .unwrap_or("")
            .to_string(),
        license: s(app, "project_license"),
        homepage: app.get("urls").map(|u| s(u, "homepage")).unwrap_or_default(),
        screenshots: app
            .get("screenshots")
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
            .filter_map(screenshot)
            .take(8)
            .collect(),
        version: release.map(|r| s(r, "version")).unwrap_or_default(),
        released: release
            .and_then(|r| r.get("timestamp"))
            .and_then(|t| t.as_i64().or_else(|| t.as_str().and_then(|s| s.parse().ok())))
            .unwrap_or(0),
        source: "flathub",
        download_size: summary.and_then(|s| s.get("download_size")).and_then(Value::as_u64).unwrap_or(0),
        installed_size: summary.and_then(|s| s.get("installed_size")).and_then(Value::as_u64).unwrap_or(0),
        verified,
        categories: app
            .get("categories")
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .map(str::to_string)
            .collect(),
        package: String::new(),
    }
}

/// Whether Flathub has this app as free software (D-5.01-4: Flathub first).
pub async fn has_free(id: &str) -> bool {
    let url = format!("{}/appstream/{}", api(), net::enc(id));
    match net::get_json::<Value>(&url, "Flathub").await {
        Ok(app) => app.get("is_free_license").and_then(Value::as_bool).unwrap_or(false),
        Err(_) => false,
    }
}

/// What Flathub says about an app it has.
#[derive(Debug, Clone, Default)]
pub struct Found {
    pub free: bool,
    pub name: String,
    /// Flathub's icon URL ("" when it has none).
    pub icon: String,
}

/// Whether Flathub has an app: Some(what it says), or None when it doesn't
/// have it. An error only when Flathub didn't answer (Phase 5.03 links).
pub async fn lookup(id: &str) -> Result<Option<Found>> {
    let url = format!("{}/appstream/{}", api(), net::enc(id));
    let resp = net::client()
        .get(&url)
        .send()
        .await
        .map_err(|_| crate::error::StoreError::Offline("Flathub didn't answer. Check the internet connection.".into()))?;
    if resp.status() == reqwest::StatusCode::NOT_FOUND {
        return Ok(None);
    }
    if !resp.status().is_success() {
        return Err(crate::error::StoreError::Offline(format!("Flathub answered with an error ({}).", resp.status())));
    }
    let app: Value = resp.json().await.unwrap_or(Value::Null);
    if app.is_null() {
        return Ok(None);
    }
    Ok(Some(Found {
        free: app.get("is_free_license").and_then(Value::as_bool).unwrap_or(false),
        name: s(&app, "name"),
        icon: s(&app, "icon"),
    }))
}

/// An app's icon from anywhere the store can find one, open source or not:
/// the desktop's icon theme (Yaru), the installed Flatpak's own, then
/// Flathub's. "" when none has one. Kept for the rest of the run.
pub async fn app_icon(id: &str) -> String {
    use std::collections::HashMap;
    use std::sync::Mutex;
    static CACHE: std::sync::OnceLock<Mutex<HashMap<String, String>>> = std::sync::OnceLock::new();
    let cache = CACHE.get_or_init(Default::default);
    if let Some(hit) = cache.lock().ok().and_then(|c| c.get(id).cloned()) {
        return hit;
    }
    let mut icon = crate::icons::themed(id).unwrap_or_default();
    for installation in ["system", "user"] {
        if icon.is_empty() {
            icon = crate::flatpak::icon(id, installation);
        }
    }
    if icon.is_empty() {
        match lookup(id).await {
            Ok(Some(found)) => icon = found.icon,
            Ok(None) => {}
            // Offline: try again next time.
            Err(_) => return String::new(),
        }
    }
    if let Ok(mut c) = cache.lock() {
        c.insert(id.to_string(), icon.clone());
    }
    icon
}

pub async fn details(id: &str) -> Result<AppDetails> {
    let id = net::enc(id);
    let (app_url, summary_url) = (format!("{}/appstream/{id}", api()), format!("{}/summary/{id}", api()));
    let (app, summary) = tokio::join!(
        net::get_json::<Value>(&app_url, "Flathub"),
        net::get_json::<Value>(&summary_url, "Flathub"),
    );
    let app = app?;
    if !app.get("is_free_license").and_then(Value::as_bool).unwrap_or(false) {
        return Err(crate::error::StoreError::Unavailable("This app isn't open source, so the Wisp store doesn't offer it.".into()));
    }
    Ok(details_from(&app, summary.ok().as_ref()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn closed_apps_are_dropped() {
        let page: Page = serde_json::from_str(include_str!("../test-fixtures/flathub-popular.json")).unwrap();
        let shown = cards(&page, 50);
        assert!(shown.iter().all(|c| c.id != "com.spotify.Client"));
        assert!(shown.iter().any(|c| c.id == "org.mozilla.firefox"));
        assert_eq!(shown[0].source, "flathub");
    }

    #[test]
    fn app_page() {
        let app: Value = serde_json::from_str(include_str!("../test-fixtures/flathub-appstream.json")).unwrap();
        let sum = serde_json::json!({"download_size": 1000, "installed_size": 3000});
        let d = details_from(&app, Some(&sum));
        assert_eq!(d.name, "GIMP");
        assert_eq!(d.version, "3.0.4");
        assert_eq!(d.screenshots.len(), 2);
        assert!(d.screenshots[0].contains("1248x702"));
        assert!(d.verified);
        assert_eq!(d.installed_size, 3000);
    }
}
