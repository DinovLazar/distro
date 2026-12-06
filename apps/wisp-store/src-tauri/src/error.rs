//! What a store command gives back when something goes wrong: a short,
//! plain sentence the window can show as it is.

use serde::Serialize;

#[derive(Debug, Serialize)]
#[serde(tag = "kind", content = "message", rename_all = "kebab-case")]
pub enum StoreError {
    /// No internet, or the source didn't answer.
    Offline(String),
    /// This computer can't do it (no Flatpak, no PackageKit, no Will).
    Unavailable(String),
    /// The user said no to the password or install prompt.
    Cancelled(String),
    Failed(String),
}

impl StoreError {
    pub fn failed(e: impl std::fmt::Display) -> Self {
        StoreError::Failed(e.to_string())
    }
}

impl std::fmt::Display for StoreError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            StoreError::Offline(m) | StoreError::Unavailable(m) | StoreError::Cancelled(m) | StoreError::Failed(m) => {
                f.write_str(m)
            }
        }
    }
}

impl From<zbus::Error> for StoreError {
    fn from(e: zbus::Error) -> Self {
        let text = e.to_string();
        if text.contains("NotAuthorized") || text.contains("not authorized") || text.contains("dismissed") {
            StoreError::Cancelled("You said no to the password prompt, so nothing changed.".into())
        } else {
            StoreError::Failed(text)
        }
    }
}

pub type Result<T> = std::result::Result<T, StoreError>;
