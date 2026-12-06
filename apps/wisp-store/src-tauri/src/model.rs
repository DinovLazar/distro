//! The shapes the window gets: a card in a row or list, an app's page, and
//! progress while something installs.

use serde::Serialize;

/// One thing in a row, a list or the search results.
#[derive(Serialize, Clone, Debug, Default)]
pub struct Card {
    /// "app", "skill", "extension" (a desktop add-on) or "plugin" (Will's).
    pub kind: &'static str,
    /// Flathub or AppStream id, skill identifier, extension uuid, plugin name.
    pub id: String,
    pub name: String,
    pub summary: String,
    /// An https URL, a data: URL, or "" for the kind's own placeholder.
    pub icon: String,
    /// "flathub", "distro", "hub" (skills), "gnome" (extensions.gnome.org)
    /// or "hermes" (Hermes's plugin catalog).
    pub source: &'static str,
    /// Developer, extension author or plugin maintainer.
    pub by: String,
    /// Flathub's verified mark, or an official / trusted skill or plugin.
    pub verified: bool,
}

/// An app's own page.
#[derive(Serialize, Clone, Debug, Default)]
pub struct AppDetails {
    pub id: String,
    pub name: String,
    pub summary: String,
    /// AppStream description markup (p, ul, ol, li, em, code); the window
    /// cleans it before showing it.
    pub description: String,
    pub icon: String,
    pub developer: String,
    pub license: String,
    pub homepage: String,
    pub screenshots: Vec<String>,
    pub version: String,
    /// Unix seconds of the newest release, or 0.
    pub released: i64,
    pub source: &'static str,
    pub download_size: u64,
    pub installed_size: u64,
    pub verified: bool,
    pub categories: Vec<String>,
    /// The distro package that holds it ("" for Flathub apps).
    pub package: String,
}

/// Whether something is on this computer.
#[derive(Serialize, Clone, Debug, Default)]
pub struct State {
    pub installed: bool,
    pub update: bool,
    /// Added to the system image; shows after a restart (image-based Fedora).
    pub pending_restart: bool,
    /// Can be opened (an app with a launcher).
    pub can_open: bool,
}

/// Sent to the window while something installs, updates or is removed.
#[derive(Serialize, Clone, Debug, Default)]
pub struct Progress {
    /// 0 to 100, or None while it can't tell.
    pub percent: Option<u8>,
    /// "Downloading…", "Installing GNOME Platform…".
    pub text: String,
}

/// How an install, removal or update ended.
#[derive(Serialize, Clone, Debug, Default)]
pub struct Done {
    /// Takes effect after a restart (layered on image-based Fedora).
    pub restart: bool,
    /// Takes effect after logging out and in (a desktop add-on on Wayland).
    pub relogin: bool,
    pub message: String,
}

/// Something installed, for the Installed page.
#[derive(Serialize, Clone, Debug, Default)]
pub struct Installed {
    #[serde(flatten)]
    pub card: Card,
    pub version: String,
    /// Can't be removed here (it came with the system).
    pub locked: bool,
    pub pending_restart: bool,
}

/// Something with a newer version, for the Updates page.
#[derive(Serialize, Clone, Debug, Default)]
pub struct Update {
    #[serde(flatten)]
    pub card: Card,
    pub from: String,
    pub to: String,
    /// Applied by GNOME at the next login, not by the store.
    pub automatic: bool,
}
