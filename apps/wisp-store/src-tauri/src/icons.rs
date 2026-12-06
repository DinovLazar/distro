//! Small local pictures (app icons from Flatpak's exports and the distro's
//! AppStream cache, or the desktop's icon theme) sent to the window as
//! data: URLs.

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock};

use base64::Engine;

pub fn data_url(path: &Path) -> Option<String> {
    let meta = std::fs::metadata(path).ok()?;
    if !meta.is_file() || meta.len() > 600_000 {
        return None;
    }
    let mime = match path.extension()?.to_str()? {
        "png" => "image/png",
        "svg" => "image/svg+xml",
        "jpg" | "jpeg" => "image/jpeg",
        _ => return None,
    };
    let bytes = std::fs::read(path).ok()?;
    Some(format!("data:{mime};base64,{}", base64::engine::general_purpose::STANDARD.encode(bytes)))
}

/// The desktop's icon theme (Yaru on Wisp, D-7.03-6), read once.
fn theme() -> Option<&'static str> {
    static THEME: OnceLock<Option<String>> = OnceLock::new();
    THEME
        .get_or_init(|| {
            if let Ok(t) = std::env::var("WISP_STORE_ICON_THEME") {
                return Some(t).filter(|t| !t.is_empty());
            }
            let out = std::process::Command::new("gsettings")
                .args(["get", "org.gnome.desktop.interface", "icon-theme"])
                .output()
                .ok()?;
            let name = String::from_utf8_lossy(&out.stdout).trim().trim_matches('\'').to_string();
            // hicolor is every app's own icon, which the store already shows.
            Some(name).filter(|n| !n.is_empty() && n != "hicolor")
        })
        .as_deref()
}

fn theme_roots() -> Vec<PathBuf> {
    if let Ok(d) = std::env::var("WISP_STORE_ICON_DIR") {
        return vec![PathBuf::from(d)];
    }
    let mut roots = Vec::new();
    if let Some(home) = std::env::var_os("HOME") {
        roots.push(PathBuf::from(home).join(".local/share/icons"));
    }
    roots.push(PathBuf::from("/usr/share/icons"));
    roots
}

/// Where a theme keeps app icons, best first.
const SIZES: [&str; 7] = ["scalable", "256x256@2x", "256x256", "512x512", "128x128@2x", "128x128", "48x48@2x"];

/// The icon the desktop's theme draws for this app, if the theme has its own
/// (Yaru has one for GNOME's and Ubuntu's apps; others keep their own icon),
/// so the store shows the same icon as the app grid.
pub fn themed(id: &str) -> Option<String> {
    static CACHE: OnceLock<Mutex<HashMap<String, Option<String>>>> = OnceLock::new();
    let theme = theme()?;
    let name = id.trim_end_matches(".desktop");
    if name.is_empty() || name.contains('/') {
        return None;
    }
    let cache = CACHE.get_or_init(Default::default);
    if let Some(hit) = cache.lock().ok()?.get(name) {
        return hit.clone();
    }
    let found = find(&theme_roots(), theme, name);
    if let Ok(mut c) = cache.lock() {
        c.insert(name.to_string(), found.clone());
    }
    found
}

fn find(roots: &[PathBuf], theme: &str, name: &str) -> Option<String> {
    roots.iter().find_map(|root| {
        SIZES.iter().find_map(|size| {
            ["svg", "png"].iter().find_map(|ext| data_url(&root.join(theme).join(size).join("apps").join(format!("{name}.{ext}"))))
        })
    })
}

/// The theme's icon when it has one, else the app's own.
pub fn or_themed(id: &str, own: String) -> String {
    themed(id).unwrap_or(own)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn finds_the_best_size_and_follows_links() {
        let root = std::env::temp_dir().join(format!("wisp-store-icons-{}", std::process::id()));
        let big = root.join("Yaru/256x256/apps");
        let small = root.join("Yaru/48x48@2x/apps");
        std::fs::create_dir_all(&big).unwrap();
        std::fs::create_dir_all(&small).unwrap();
        std::fs::write(small.join("org.gnome.Maps.png"), b"small").unwrap();
        std::fs::write(big.join("maps-app.png"), b"big").unwrap();
        #[cfg(unix)]
        std::os::unix::fs::symlink("maps-app.png", big.join("org.gnome.Maps.png")).unwrap();
        let got = find(&[root.clone()], "Yaru", "org.gnome.Maps").unwrap();
        assert_eq!(got, format!("data:image/png;base64,{}", base64::engine::general_purpose::STANDARD.encode(b"big")));
        assert!(find(&[root.clone()], "Yaru", "org.gimp.GIMP").is_none());
        std::fs::remove_dir_all(root).ok();
    }
}
