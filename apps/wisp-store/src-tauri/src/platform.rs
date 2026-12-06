//! What this computer is: Wisp or another distro, GNOME or not, image-based
//! Fedora or a classic package manager. The store shows only what works
//! here: Will's plugins only on Wisp, desktop add-ons only on GNOME
//! (D-5.01-8), and distro packages through PackageKit or rpm-ostree
//! (D-5.01-6).

use std::path::Path;

use serde::Serialize;
use tokio::sync::OnceCell;
use zbus::Connection;

#[derive(Serialize, Clone, Debug)]
pub struct Platform {
    /// Running on Wisp: Will is there, Send to agent starts a chat.
    pub wisp: bool,
    /// Hermes Agent's command line is installed (Wisp, or by hand).
    pub hermes: bool,
    /// GNOME Shell's version ("49.1"), or "" when not on GNOME.
    pub gnome_shell: String,
    /// "Fedora Linux 45 (Silverblue)".
    pub distro: String,
    /// How distro packages install: "packagekit", "rpm-ostree" or "".
    pub packages: &'static str,
    /// Image-based (Silverblue, Wisp): distro packages need a restart.
    pub image_based: bool,
    /// Flatpak is installed.
    pub flatpak: bool,
}

pub fn os_release_value(text: &str, key: &str) -> Option<String> {
    text.lines()
        .find_map(|l| l.strip_prefix(&format!("{key}=")))
        .map(|v| v.trim().trim_matches('"').trim_matches('\'').to_string())
        .filter(|v| !v.is_empty())
}

pub fn in_path(name: &str) -> bool {
    std::env::var_os("PATH")
        .map(|p| std::env::split_paths(&p).any(|d| d.join(name).is_file()))
        .unwrap_or(false)
}

async fn system_name_available(conn: &Connection, name: &str) -> bool {
    let Ok(proxy) = zbus::fdo::DBusProxy::new(conn).await else { return false };
    if let Ok(names) = proxy.list_activatable_names().await {
        if names.iter().any(|n| n.as_str() == name) {
            return true;
        }
    }
    match zbus::names::BusName::try_from(name) {
        Ok(bus) => proxy.name_has_owner(bus).await.unwrap_or(false),
        Err(_) => false,
    }
}

async fn shell_version() -> String {
    let Ok(conn) = Connection::session().await else { return String::new() };
    let Ok(proxy) = zbus::Proxy::new(&conn, "org.gnome.Shell.Extensions", "/org/gnome/Shell/Extensions", "org.gnome.Shell.Extensions").await
    else {
        return String::new();
    };
    proxy.get_property::<String>("ShellVersion").await.unwrap_or_default()
}

async fn detect() -> Platform {
    let release = std::fs::read_to_string("/etc/os-release").or_else(|_| std::fs::read_to_string("/usr/lib/os-release")).unwrap_or_default();
    let image_based = Path::new("/run/ostree-booted").exists();
    let system = Connection::system().await.ok();
    let mut packages = "";
    if let Some(conn) = &system {
        if image_based && system_name_available(conn, "org.projectatomic.rpmostree1").await {
            packages = "rpm-ostree";
        } else if !image_based && system_name_available(conn, "org.freedesktop.PackageKit").await {
            packages = "packagekit";
        }
    }
    let hermes = crate::hermes::binary().is_some();
    Platform {
        wisp: hermes && (Path::new("/usr/share/wisp").is_dir() || std::env::var_os("WISP_STORE_ON_WISP").is_some()),
        hermes,
        gnome_shell: shell_version().await,
        distro: os_release_value(&release, "PRETTY_NAME").unwrap_or_else(|| "Linux".into()),
        packages,
        image_based,
        flatpak: in_path("flatpak"),
    }
}

static PLATFORM: OnceCell<Platform> = OnceCell::const_new();

pub async fn get() -> &'static Platform {
    PLATFORM.get_or_init(detect).await
}

#[tauri::command]
pub async fn platform() -> Platform {
    get().await.clone()
}

#[cfg(test)]
mod tests {
    #[test]
    fn os_release() {
        let t = "NAME=\"Fedora Linux\"\nPRETTY_NAME=\"Fedora Linux 45 (Silverblue)\"\nID=fedora\n";
        assert_eq!(super::os_release_value(t, "PRETTY_NAME").unwrap(), "Fedora Linux 45 (Silverblue)");
        assert_eq!(super::os_release_value(t, "ID").unwrap(), "fedora");
        assert!(super::os_release_value(t, "VARIANT").is_none());
    }
}
