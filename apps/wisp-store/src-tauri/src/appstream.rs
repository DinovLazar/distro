//! The distro's own apps, from its AppStream catalog (D-5.01-3, D-5.01-6):
//! the names, icons, descriptions and licences GNOME Software and KDE
//! Discover show too. Fedora ships it as gzipped XML, Debian and Ubuntu as
//! DEP-11 YAML; both are read here. Only apps with an open-source licence
//! are kept, and only desktop and console apps (not fonts, drivers or
//! add-ons).

use std::collections::HashMap;
use std::io::{BufRead, BufReader, Read};
use std::path::{Path, PathBuf};

use quick_xml::escape::resolve_predefined_entity;
use quick_xml::events::{BytesRef, Event};
use quick_xml::{Reader, XmlVersion};
use serde_json::Value;
use tokio::sync::OnceCell;

use crate::model::{AppDetails, Card};

#[derive(Debug, Clone, Default)]
pub struct Component {
    /// The AppStream id without a trailing ".desktop" ("org.gnome.Calculator").
    pub id: String,
    pub pkgname: String,
    pub name: String,
    pub summary: String,
    pub description: String,
    /// A local icon file or a remote URL.
    pub icon: String,
    pub categories: Vec<String>,
    pub keywords: Vec<String>,
    pub license: String,
    pub homepage: String,
    pub developer: String,
    pub screenshots: Vec<String>,
    pub version: String,
    pub released: i64,
    pub desktop_id: String,
    pub console: bool,
}

/// Strip ".desktop" so ids match Flathub's.
pub fn norm_id(id: &str) -> String {
    id.trim().trim_end_matches(".desktop").to_string()
}

// --- Licences ---------------------------------------------------------------

/// SPDX ids of licences that count as open source (OSI or FSF approved, plus
/// the public-domain-like ones), the ones distro catalogs actually use.
const FREE: &[&str] = &[
    "0BSD", "AFL", "AGPL", "Apache", "APSL-2", "Artistic", "BSD", "BSL-1.0", "CC0", "CC-BY", "CC-BY-SA", "CDDL",
    "CECILL", "CPAL", "CPL", "ECL", "EFL", "EPL", "EUPL", "FSFAP", "FSFUL", "FTL", "GFDL", "GPL", "HPND", "ICU",
    "IJG", "IPA", "ISC", "LGPL", "LPPL", "LPL", "MIT", "MPL", "MS-PL", "MS-RL", "NCSA", "Nokia", "OFL", "OLDAP",
    "OpenSSL", "OSL", "PHP", "PostgreSQL", "Python", "QPL", "Ruby", "SGI-B-2", "Sleepycat", "SMLNJ", "SPL",
    "Unicode", "Unlicense", "UPL", "Vim", "W3C", "WTFPL", "X11", "XFree86", "Xnet", "Zend", "Zlib", "ZPL",
    "LicenseRef-public-domain", "public-domain", "PSF", "Libpng", "curl", "MirOS", "NTP", "Qhull", "TCL",
    "BlueOak", "MulanPSL", "Imlib2", "bzip2", "blessing", "IJG",
];

fn free_id(token: &str) -> bool {
    let t = token.trim().trim_matches(|c| c == '(' || c == ')').trim_end_matches('+');
    let t = t.split(" WITH ").next().unwrap_or(t).trim();
    if t.is_empty() {
        return false;
    }
    if t.to_ascii_lowercase().contains("proprietary") || t.contains("NonFree") || t.contains("-NC") || t.contains("-ND") {
        return false;
    }
    FREE.iter().any(|f| t == *f || t.starts_with(&format!("{f}-")) || t.starts_with(&format!("{f}_")))
}

/// Whether an SPDX expression is open source: "A OR B" needs one free side,
/// "A AND B" needs both.
pub fn is_free_license(expr: &str) -> bool {
    let expr = expr.replace(" and ", " AND ").replace(" or ", " OR ").replace(" with ", " WITH ");
    let expr = expr.replace(['(', ')'], " ");
    let expr = expr.trim();
    if expr.is_empty() {
        return false;
    }
    expr.split(" OR ").any(|alt| alt.split(" AND ").all(free_id))
}

// --- Where the catalogs are ------------------------------------------------

fn dirs(kind: &str) -> Vec<PathBuf> {
    if let Some(d) = std::env::var_os("WISP_STORE_APPSTREAM_DIR") {
        return vec![PathBuf::from(d).join(kind)];
    }
    match kind {
        "xml" => vec![
            "/usr/share/swcatalog/xml",
            "/var/cache/swcatalog/xml",
            "/var/lib/swcatalog/xml",
            "/usr/share/app-info/xmls",
            "/var/cache/app-info/xmls",
        ],
        _ => vec!["/var/lib/swcatalog/yaml", "/usr/share/swcatalog/yaml", "/var/lib/app-info/yaml", "/var/cache/app-info/yaml"],
    }
    .into_iter()
    .map(PathBuf::from)
    .collect()
}

fn icon_roots() -> Vec<PathBuf> {
    if let Some(d) = std::env::var_os("WISP_STORE_APPSTREAM_DIR") {
        return vec![PathBuf::from(d).join("icons")];
    }
    ["/usr/share/swcatalog/icons", "/var/lib/swcatalog/icons", "/var/cache/swcatalog/icons", "/usr/share/app-info/icons", "/var/lib/app-info/icons"]
        .into_iter()
        .map(PathBuf::from)
        .collect()
}

fn open(path: &Path) -> Option<Box<dyn BufRead>> {
    let file = std::fs::File::open(path).ok()?;
    let name = path.file_name()?.to_string_lossy().to_string();
    if name.ends_with(".gz") {
        Some(Box::new(BufReader::new(flate2::read::GzDecoder::new(file))))
    } else {
        Some(Box::new(BufReader::new(file)))
    }
}

/// A cached icon's file: icons/<origin>/<size>/<name>.
fn cached_icon(origin: &str, name: &str) -> String {
    for root in icon_roots() {
        for size in ["128x128", "64x64", "128x128@2", "64x64@2", "48x48"] {
            let p = root.join(origin).join(size).join(name);
            if p.is_file() {
                return p.to_string_lossy().to_string();
            }
        }
    }
    String::new()
}

/// The origin a catalog file is for, skipping Flatpak's own catalogs (those
/// apps come from Flathub's API instead).
fn skip_origin(origin: &str) -> bool {
    let o = origin.to_ascii_lowercase();
    o.contains("flatpak") || o.contains("flathub")
}

// --- XML (Fedora, openSUSE, Arch) -------------------------------------------

fn keep(c: &Component, kind: &str) -> bool {
    (kind == "desktop-application" || kind == "desktop" || kind == "console-application")
        && !c.id.is_empty()
        && !c.pkgname.is_empty()
        && !c.name.is_empty()
        && is_free_license(&c.license)
}

pub fn parse_xml(reader: impl BufRead) -> Vec<Component> {
    let mut xml = Reader::from_reader(reader);
    xml.config_mut().trim_text(false);
    // `<release …/>` becomes a start and an end, so every element closes
    // the same way and the path below stays right.
    xml.config_mut().expand_empty_elements = true;
    // A stray `&` (not `&amp;`) stays plain text instead of an error that
    // would end the whole catalog there.
    xml.config_mut().allow_dangling_amp = true;
    let mut buf = Vec::new();
    let mut out = Vec::new();
    let mut origin = String::new();
    let mut cur: Option<(Component, String)> = None;
    let mut path: Vec<String> = Vec::new();
    let mut lang_ok = true;
    let mut icon_kind = String::new();
    let mut icon_width = 0u32;
    let mut url_kind = String::new();
    let mut image_kind = String::new();
    let mut in_default_shot = false;
    let mut shot_url = String::new();
    let mut desc = String::new();
    let mut release_done = false;
    let mut pending = String::new();

    loop {
        let ev = match xml.read_event_into(&mut buf) {
            Ok(ev) => ev,
            Err(_) => break,
        };
        // A run of text can come in pieces: plain text, and each entity
        // reference (`&amp;`, `&#233;`) as an event of its own. Gather the
        // pieces and handle the whole run when anything else comes next.
        match &ev {
            Event::Text(t) => pending.push_str(&t.decode().unwrap_or_default()),
            Event::GeneralRef(r) => pending.push_str(&entity_text(r)),
            _ if !pending.is_empty() => {
                let raw = std::mem::take(&mut pending);
                'text: {
                    let Some((c, _)) = cur.as_mut() else { break 'text };
                    let here = path.last().map(String::as_str).unwrap_or("");
                    let parent = path.iter().rev().nth(1).map(String::as_str).unwrap_or("");
                    if path.iter().any(|p| p == "description") {
                        if lang_ok {
                            desc.push_str(&html_escape(&collapse(&raw)));
                        }
                        break 'text;
                    }
                    let text = raw.trim().to_string();
                    if text.is_empty() {
                        break 'text;
                    }
                    if !lang_ok {
                        break 'text;
                    }
                    match (parent, here) {
                        ("component", "id") => c.id = norm_id(&text),
                        ("component", "pkgname") if c.pkgname.is_empty() => c.pkgname = text,
                        ("component", "name") if c.name.is_empty() => c.name = text,
                        ("component", "summary") if c.summary.is_empty() => c.summary = text,
                        ("component", "project_license") => c.license = text,
                        ("component", "developer_name") if c.developer.is_empty() => c.developer = text,
                        ("developer", "name") if c.developer.is_empty() => c.developer = text,
                        ("component", "url") if url_kind == "homepage" => c.homepage = text,
                        ("categories", "category") => c.categories.push(text),
                        ("keywords", "keyword") => c.keywords.push(text.to_lowercase()),
                        ("component", "launchable") if c.desktop_id.is_empty() => c.desktop_id = text,
                        ("component", "icon") => {
                            let better = c.icon.is_empty() || icon_kind == "cached" && icon_width >= 64 && !c.icon.starts_with('/');
                            match icon_kind.as_str() {
                                "cached" if better => {
                                    let p = cached_icon(&origin, &text);
                                    if !p.is_empty() {
                                        c.icon = p;
                                    }
                                }
                                "remote" if c.icon.is_empty() => c.icon = text,
                                _ => {}
                            }
                        }
                        ("screenshot", "image") if in_default_shot || c.screenshots.len() < 6 => {
                            if image_kind == "source" || shot_url.is_empty() {
                                shot_url = text;
                            }
                        }
                        _ => {}
                    }
                }
            }
            _ => {}
        }
        match ev {
            Event::Eof => break,
            Event::Start(e) => {
                let tag = String::from_utf8_lossy(e.name().as_ref()).to_string();
                let attr = |key: &str| -> String {
                    e.attributes()
                        .flatten()
                        .find(|a| a.key.as_ref() == key.as_bytes())
                        .and_then(|a| a.normalized_value(XmlVersion::Implicit1_0).ok().map(|v| v.to_string()))
                        .unwrap_or_default()
                };
                match tag.as_str() {
                    "components" => origin = attr("origin"),
                    "component" if path.last().map(String::as_str) == Some("components") || path.is_empty() => {
                        let kind = attr("type");
                        cur = Some((Component::default(), if kind.is_empty() { "generic".into() } else { kind }));
                        release_done = false;
                    }
                    _ => {}
                }
                if let Some((c, _)) = cur.as_mut() {
                    let lang = attr("xml:lang");
                    lang_ok = lang.is_empty() || lang == "C" || lang.starts_with("en");
                    match tag.as_str() {
                        "icon" => {
                            icon_kind = attr("type");
                            icon_width = attr("width").parse().unwrap_or(0);
                        }
                        "url" => url_kind = attr("type"),
                        "screenshot" => {
                            in_default_shot = attr("type") == "default" || c.screenshots.is_empty();
                            shot_url.clear();
                        }
                        "image" => image_kind = attr("type"),
                        "release" if !release_done => {
                            c.version = attr("version");
                            c.released = attr("timestamp").parse().unwrap_or(0);
                            release_done = true;
                        }
                        "p" | "ul" | "ol" | "li" | "em" | "code"
                            if path.iter().any(|p| p == "description") && lang_ok =>
                        {
                            desc.push_str(&format!("<{tag}>"));
                        }
                        _ => {}
                    }
                }
                path.push(tag);
            }
            Event::End(e) => {
                let tag = String::from_utf8_lossy(e.name().as_ref()).to_string();
                path.pop();
                if let Some((c, _)) = cur.as_mut() {
                    match tag.as_str() {
                        "p" | "ul" | "ol" | "li" | "em" | "code" if path.iter().any(|p| p == "description") && lang_ok => {
                            desc.push_str(&format!("</{tag}>"));
                        }
                        "description" => {
                            if c.description.is_empty() && !desc.trim().is_empty() {
                                c.description = tidy_description(&desc);
                            }
                            desc.clear();
                        }
                        "screenshot" => {
                            if !shot_url.is_empty() && c.screenshots.len() < 6 {
                                if in_default_shot {
                                    c.screenshots.insert(0, std::mem::take(&mut shot_url));
                                } else {
                                    c.screenshots.push(std::mem::take(&mut shot_url));
                                }
                            }
                        }
                        _ => {}
                    }
                    lang_ok = true;
                }
                if tag == "component" {
                    if let Some((c, kind)) = cur.take() {
                        if keep(&c, &kind) {
                            let mut c = c;
                            c.console = kind == "console-application";
                            out.push(c);
                        }
                    }
                }
            }
            _ => {}
        }
        buf.clear();
    }
    out
}

/// The text an entity reference stands for: `&amp;` is `&`, `&#233;` is `é`.
/// AppStream uses only XML's five named entities and number references;
/// any other name is kept as written.
fn entity_text(r: &BytesRef) -> String {
    if let Ok(Some(ch)) = r.resolve_char_ref() {
        return ch.to_string();
    }
    let name = r.decode().unwrap_or_default();
    match resolve_predefined_entity(&name) {
        Some(text) => text.to_string(),
        None => format!("&{name};"),
    }
}

/// A description's HTML without the XML's indentation. Spaces next to the
/// block tags (`<p>`, `<ul>`, `<ol>`, `<li>`) only come from the layout of
/// the file; spaces next to `<em>` and `<code>` belong to the sentence
/// ("does <em>not</em> include"), so they stay.
fn tidy_description(html: &str) -> String {
    let mut s = collapse(html.trim());
    for tag in ["p", "ul", "ol", "li"] {
        for t in [format!("<{tag}>"), format!("</{tag}>")] {
            s = s.replace(&format!("{t} "), &t).replace(&format!(" {t}"), &t);
        }
    }
    s
}

/// Runs of spaces and line breaks as one space, as HTML shows them.
fn collapse(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut space = false;
    for ch in s.chars() {
        if ch.is_whitespace() {
            if !space {
                out.push(' ');
            }
            space = true;
        } else {
            out.push(ch);
            space = false;
        }
    }
    out
}

fn html_escape(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
}

// --- DEP-11 YAML (Debian, Ubuntu) ------------------------------------------

fn loc(v: &Value) -> String {
    match v {
        Value::String(s) => s.clone(),
        Value::Object(m) => m
            .get("C")
            .or_else(|| m.get("en"))
            .or_else(|| m.get("en_US"))
            .or_else(|| m.values().next())
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string(),
        _ => String::new(),
    }
}

pub fn parse_yaml(text: &str) -> Vec<Component> {
    let mut out = Vec::new();
    let mut origin = String::new();
    let mut media = String::new();
    for doc in serde_yaml_ng::Deserializer::from_str(text) {
        let Ok(v) = <Value as serde::Deserialize>::deserialize(doc) else { continue };
        if v.get("File").is_some() {
            origin = v.get("Origin").and_then(Value::as_str).unwrap_or("").to_string();
            media = v.get("MediaBaseUrl").and_then(Value::as_str).unwrap_or("").trim_end_matches('/').to_string();
            continue;
        }
        let kind = v.get("Type").and_then(Value::as_str).unwrap_or("");
        let mut c = Component {
            id: norm_id(v.get("ID").and_then(Value::as_str).unwrap_or("")),
            pkgname: v.get("Package").and_then(Value::as_str).unwrap_or("").to_string(),
            name: v.get("Name").map(loc).unwrap_or_default(),
            summary: v.get("Summary").map(loc).unwrap_or_default(),
            description: v.get("Description").map(loc).unwrap_or_default(),
            license: v.get("ProjectLicense").and_then(Value::as_str).unwrap_or("").to_string(),
            developer: v
                .get("DeveloperName")
                .map(loc)
                .or_else(|| v.get("Developer").and_then(|d| d.get("name")).map(loc))
                .unwrap_or_default(),
            homepage: v.get("Url").and_then(|u| u.get("homepage")).and_then(Value::as_str).unwrap_or("").to_string(),
            console: kind == "console-application",
            ..Default::default()
        };
        c.categories = v
            .get("Categories")
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .map(str::to_string)
            .collect();
        c.keywords = v
            .get("Keywords")
            .and_then(|k| k.get("C").or_else(|| k.as_object().and_then(|m| m.values().next())))
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .map(str::to_lowercase)
            .collect();
        c.desktop_id = v
            .get("Launchable")
            .and_then(|l| l.get("desktop-id"))
            .and_then(Value::as_array)
            .and_then(|a| a.first())
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string();
        if let Some(icon) = v.get("Icon") {
            let cached = icon
                .get("cached")
                .and_then(Value::as_array)
                .into_iter()
                .flatten()
                .max_by_key(|i| i.get("width").and_then(Value::as_u64).unwrap_or(0))
                .and_then(|i| i.get("name"))
                .and_then(Value::as_str)
                .map(|n| cached_icon(&origin, n))
                .unwrap_or_default();
            c.icon = if !cached.is_empty() {
                cached
            } else {
                icon.get("remote")
                    .and_then(Value::as_array)
                    .and_then(|a| a.first())
                    .and_then(|r| r.get("url"))
                    .and_then(Value::as_str)
                    .map(|u| if u.starts_with("http") { u.to_string() } else { format!("{media}/{u}") })
                    .unwrap_or_default()
            };
        }
        for shot in v.get("Screenshots").and_then(Value::as_array).into_iter().flatten().take(6) {
            let url = shot
                .get("source-image")
                .and_then(|s| s.get("url"))
                .and_then(Value::as_str)
                .unwrap_or("");
            if !url.is_empty() {
                c.screenshots.push(if url.starts_with("http") { url.to_string() } else { format!("{media}/{url}") });
            }
        }
        if let Some(rel) = v.get("Releases").and_then(Value::as_array).and_then(|a| a.first()) {
            c.version = rel.get("version").map(|v| v.as_str().map(str::to_string).unwrap_or_else(|| v.to_string())).unwrap_or_default();
            c.released = rel.get("unix-timestamp").and_then(Value::as_i64).unwrap_or(0);
        }
        if keep(&c, kind) {
            out.push(c);
        }
    }
    out
}

// --- The catalog ------------------------------------------------------------

fn load() -> Vec<Component> {
    let mut all: HashMap<String, Component> = HashMap::new();
    let mut add = |list: Vec<Component>| {
        for c in list {
            all.entry(c.id.clone()).or_insert(c);
        }
    };
    for dir in dirs("xml") {
        let Ok(entries) = std::fs::read_dir(&dir) else { continue };
        for e in entries.flatten() {
            let p = e.path();
            let name = p.file_name().unwrap_or_default().to_string_lossy().to_string();
            if !(name.ends_with(".xml") || name.ends_with(".xml.gz")) || skip_origin(&name) {
                continue;
            }
            if let Some(r) = open(&p) {
                add(parse_xml(r));
            }
        }
    }
    for dir in dirs("yaml") {
        let Ok(entries) = std::fs::read_dir(&dir) else { continue };
        for e in entries.flatten() {
            let p = e.path();
            let name = p.file_name().unwrap_or_default().to_string_lossy().to_string();
            if !(name.ends_with(".yml") || name.ends_with(".yml.gz") || name.ends_with(".yaml")) || skip_origin(&name) {
                continue;
            }
            let Some(mut r) = open(&p) else { continue };
            let mut text = String::new();
            if r.read_to_string(&mut text).is_ok() {
                add(parse_yaml(&text));
            }
        }
    }
    let mut list: Vec<Component> = all.into_values().collect();
    list.sort_by_key(|c| c.name.to_lowercase());
    list
}

static CATALOG: OnceCell<Vec<Component>> = OnceCell::const_new();

pub async fn catalog() -> &'static [Component] {
    CATALOG
        .get_or_init(|| async { tokio::task::spawn_blocking(load).await.unwrap_or_default() })
        .await
}

pub async fn find(id: &str) -> Option<&'static Component> {
    let id = norm_id(id);
    catalog().await.iter().find(|c| c.id == id)
}

fn icon_url(c: &Component) -> String {
    if let Some(themed) = crate::icons::themed(&c.id) {
        themed
    } else if c.icon.starts_with('/') {
        crate::icons::data_url(Path::new(&c.icon)).unwrap_or_default()
    } else {
        c.icon.clone()
    }
}

pub fn card(c: &Component) -> Card {
    Card {
        kind: "app",
        id: c.id.clone(),
        name: c.name.clone(),
        summary: c.summary.clone(),
        icon: icon_url(c),
        source: "distro",
        by: c.developer.clone(),
        verified: false,
    }
}

pub fn details(c: &Component) -> AppDetails {
    AppDetails {
        id: c.id.clone(),
        name: c.name.clone(),
        summary: c.summary.clone(),
        description: c.description.clone(),
        icon: icon_url(c),
        developer: c.developer.clone(),
        license: c.license.clone(),
        homepage: c.homepage.clone(),
        screenshots: c.screenshots.clone(),
        version: c.version.clone(),
        released: c.released,
        source: "distro",
        download_size: 0,
        installed_size: 0,
        verified: false,
        categories: c.categories.clone(),
        package: c.pkgname.clone(),
    }
}

/// How well a component matches the words typed: 0 for no match.
pub fn score(c: &Component, query: &str) -> u32 {
    let q = query.trim().to_lowercase();
    if q.is_empty() {
        return 0;
    }
    let name = c.name.to_lowercase();
    let mut s = 0;
    if name == q {
        s += 100;
    } else if name.starts_with(&q) {
        s += 60;
    } else if name.contains(&q) {
        s += 40;
    }
    if c.keywords.iter().any(|k| k == &q) {
        s += 30;
    }
    if c.pkgname.to_lowercase() == q {
        s += 30;
    }
    if c.summary.to_lowercase().contains(&q) {
        s += 15;
    }
    if s == 0 && q.split_whitespace().count() > 1 {
        let words: Vec<&str> = q.split_whitespace().collect();
        let hay = format!("{name} {} {}", c.summary.to_lowercase(), c.keywords.join(" "));
        if words.iter().all(|w| hay.contains(w)) {
            s += 10;
        }
    }
    s
}

/// Flathub main categories → the freedesktop categories they cover.
pub fn in_category(c: &Component, flathub_category: &str) -> bool {
    let wanted: &[&str] = match flathub_category {
        "audiovideo" => &["AudioVideo", "Audio", "Video"],
        "development" => &["Development"],
        "education" => &["Education"],
        "game" => &["Game"],
        "graphics" => &["Graphics"],
        "network" => &["Network"],
        "office" => &["Office"],
        "science" => &["Science"],
        "system" => &["System"],
        "utility" => &["Utility"],
        _ => &[],
    };
    c.categories.iter().any(|cat| wanted.contains(&cat.as_str()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn licences() {
        assert!(is_free_license("GPL-3.0+"));
        assert!(is_free_license("GPL-2.0-or-later AND LGPL-2.1-or-later"));
        assert!(is_free_license("MIT OR LicenseRef-proprietary"));
        assert!(is_free_license("(MPL-2.0 OR GPL-2.0-or-later)"));
        assert!(is_free_license("LGPL-2.1-only WITH OCaml-LGPL-linking-exception"));
        assert!(!is_free_license("LicenseRef-proprietary"));
        assert!(!is_free_license("LicenseRef-proprietary=https://example.com/eula"));
        assert!(!is_free_license("MIT AND LicenseRef-proprietary"));
        assert!(!is_free_license("CC-BY-NC-4.0"));
        assert!(!is_free_license(""));
    }

    #[test]
    fn fedora_xml() {
        let xml = include_str!("../test-fixtures/appstream-fedora.xml");
        let list = parse_xml(BufReader::new(xml.as_bytes()));
        let ids: Vec<&str> = list.iter().map(|c| c.id.as_str()).collect();
        assert_eq!(ids, vec!["org.gnome.Calculator", "htop"], "the closed app and the font are left out");
        let calc = &list[0];
        assert_eq!(calc.name, "Calculator");
        assert_eq!(calc.pkgname, "gnome-calculator");
        assert_eq!(calc.summary, "Perform arithmetic, scientific or financial calculations");
        assert!(calc.description.starts_with("<p>Calculator is an application"));
        assert!(calc.description.contains("<li>Financial mode &amp; more</li>"));
        assert!(!calc.description.contains("Rechner"));
        assert_eq!(calc.version, "49.1");
        assert_eq!(calc.homepage, "https://apps.gnome.org/Calculator/");
        assert_eq!(calc.screenshots, vec!["https://example.org/calc-1.png"]);
        assert_eq!(calc.categories, vec!["Utility", "Calculator"]);
        assert!(list[1].console);
    }

    #[test]
    fn entities_in_text() {
        // `&amp;` and `&#233;` come from the reader as events of their own;
        // the text around them must stay one piece.
        let xml = r#"<?xml version="1.0" encoding="UTF-8"?>
<components origin="test">
  <component type="desktop-application">
    <id>org.example.Notes</id>
    <pkgname>notes</pkgname>
    <name>Notes &amp; Lists</name>
    <summary>Caf&#233; menus &lt;and&gt; more</summary>
    <project_license>MIT</project_license>
    <description><p>Tom &amp; Jerry&#x27;s list</p></description>
  </component>
</components>"#;
        let list = parse_xml(BufReader::new(xml.as_bytes()));
        assert_eq!(list.len(), 1);
        assert_eq!(list[0].name, "Notes & Lists");
        assert_eq!(list[0].summary, "Café menus <and> more");
        assert_eq!(list[0].description, "<p>Tom &amp; Jerry's list</p>");
    }

    #[test]
    fn stray_ampersand_and_inline_spaces() {
        // A bare `&` isn't well-formed XML, but it must not cost the apps
        // after it; and the space after `</em>` is part of the sentence.
        let xml = r#"<?xml version="1.0" encoding="UTF-8"?>
<components origin="test">
  <component type="desktop-application">
    <id>org.example.Toons</id>
    <pkgname>toons</pkgname>
    <name>Toons</name>
    <summary>Tom & Jerry, A & B &amp; C</summary>
    <project_license>MIT</project_license>
    <description>
      <p>It does <em>not</em> include <code>data</code> files.</p>
      <ul>
        <li>One</li>
      </ul>
    </description>
  </component>
  <component type="desktop-application">
    <id>org.example.Next</id>
    <pkgname>next</pkgname>
    <name>Next</name>
    <project_license>MIT</project_license>
  </component>
</components>"#;
        let list = parse_xml(BufReader::new(xml.as_bytes()));
        let ids: Vec<&str> = list.iter().map(|c| c.id.as_str()).collect();
        assert_eq!(ids, vec!["org.example.Toons", "org.example.Next"]);
        assert_eq!(list[0].summary, "Tom & Jerry, A & B & C");
        assert_eq!(
            list[0].description,
            "<p>It does <em>not</em> include <code>data</code> files.</p><ul><li>One</li></ul>"
        );
    }

    #[test]
    fn debian_yaml() {
        let yaml = include_str!("../test-fixtures/appstream-debian.yml");
        let list = parse_yaml(yaml);
        assert_eq!(list.len(), 1);
        let c = &list[0];
        assert_eq!(c.id, "org.kde.kate");
        assert_eq!(c.pkgname, "kate");
        assert_eq!(c.name, "Kate");
        assert_eq!(c.developer, "KDE");
        assert!(c.screenshots[0].starts_with("https://appstream.debian.org/media/pool/"));
        assert_eq!(c.version, "24.12.3");
    }

    #[test]
    fn search_scores() {
        let c = Component { name: "Calculator".into(), summary: "Do sums".into(), keywords: vec!["math".into()], ..Default::default() };
        assert!(score(&c, "calc") > score(&c, "sums"));
        assert!(score(&c, "math") > 0);
        assert_eq!(score(&c, "browser"), 0);
    }
}
