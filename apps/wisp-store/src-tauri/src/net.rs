//! One HTTPS client for every web source: Flathub, extensions.gnome.org,
//! the skills index and GitHub. Short timeouts, so a page never hangs.

use std::sync::OnceLock;
use std::time::Duration;

use serde::de::DeserializeOwned;

use crate::error::{Result, StoreError};

pub fn client() -> &'static reqwest::Client {
    static CLIENT: OnceLock<reqwest::Client> = OnceLock::new();
    CLIENT.get_or_init(|| {
        reqwest::Client::builder()
            .user_agent(concat!("wisp-store/", env!("CARGO_PKG_VERSION")))
            .connect_timeout(Duration::from_secs(10))
            .timeout(Duration::from_secs(40))
            .build()
            .expect("an HTTP client")
    })
}

fn offline(e: reqwest::Error, what: &str) -> StoreError {
    if e.is_timeout() || e.is_connect() {
        StoreError::Offline(format!("{what} didn't answer. Check the internet connection."))
    } else {
        StoreError::Failed(format!("{what} sent something the store can't read ({e})."))
    }
}

/// GET a URL and read its JSON. `what` names the source in errors.
pub async fn get_json<T: DeserializeOwned>(url: &str, what: &str) -> Result<T> {
    let resp = client().get(url).send().await.map_err(|e| offline(e, what))?;
    if resp.status() == reqwest::StatusCode::NOT_FOUND {
        return Err(StoreError::Failed(format!("{what} doesn't have that any more.")));
    }
    if !resp.status().is_success() {
        return Err(StoreError::Offline(format!("{what} answered with an error ({}).", resp.status())));
    }
    resp.json::<T>().await.map_err(|e| offline(e, what))
}

/// POST JSON and read the JSON answer.
pub async fn post_json<T: DeserializeOwned>(url: &str, body: &serde_json::Value, what: &str) -> Result<T> {
    let resp = client().post(url).json(body).send().await.map_err(|e| offline(e, what))?;
    if !resp.status().is_success() {
        return Err(StoreError::Offline(format!("{what} answered with an error ({}).", resp.status())));
    }
    resp.json::<T>().await.map_err(|e| offline(e, what))
}

/// GET a URL as text (a SKILL.md, a file of a skill).
pub async fn get_bytes(url: &str, what: &str) -> Result<Vec<u8>> {
    let resp = client().get(url).send().await.map_err(|e| offline(e, what))?;
    if !resp.status().is_success() {
        return Err(StoreError::Offline(format!("{what} answered with an error ({}).", resp.status())));
    }
    Ok(resp.bytes().await.map_err(|e| offline(e, what))?.to_vec())
}

/// Percent-encode one query value.
pub fn enc(s: &str) -> String {
    let mut out = String::new();
    for b in s.bytes() {
        match b {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => out.push(b as char),
            _ => out.push_str(&format!("%{b:02X}")),
        }
    }
    out
}
