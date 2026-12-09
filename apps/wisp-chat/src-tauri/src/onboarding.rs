//! Wisp's first-run setup and "Meet Will" (Phase 7.06, D-7.06-2 to 7).
//!
//! The installer already asked for the language, keyboard, disk and the
//! account, and with an account made there GNOME's own Initial Setup never
//! runs (upstream has no "existing user" mode since GNOME 40). So at the
//! first login `/usr/libexec/wisp/wisp-first-run` opens `wisp-chat --setup`:
//! a full-screen Wisp setup (Welcome, Wi-Fi and Time zone only when needed,
//! Look, Connect AI, Try the Super key, Ready), then "Meet Will", a chat in
//! which Will really talks and Wisp gives the answer buttons (D-7.06-6).
//!
//! What lives here: the small state file `~/.config/wisp/onboarding.json`;
//! the person's first name; Wi-Fi through NetworkManager and the time zone
//! through systemd-timedated (both over D-Bus, never a command line with a
//! password in it); the Look page's GNOME settings and Wisp colours; and the
//! answers of Meet Will that go into files in `~/Will`. The careful level
//! and the memory switch use Settings' and Memory's own commands.

use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::time::Duration;

use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use zbus::zvariant::{OwnedObjectPath, Value as ZValue};

use crate::engine::EngineError;

// --- Where things are ----------------------------------------------------------

fn home() -> PathBuf {
    std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default()
}

fn config_dir() -> PathBuf {
    std::env::var_os("XDG_CONFIG_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| home().join(".config"))
}

fn state_path() -> PathBuf {
    config_dir().join("wisp").join("onboarding.json")
}

/// Will's folder (D-6.01-1). Fixed, like wisp-agent-folder's.
fn will_dir() -> PathBuf {
    home().join("Will")
}

/// Write a file through a temporary one, so a crash never leaves half of it.
fn write_atomic(path: &Path, text: &str) -> Result<(), EngineError> {
    if let Some(dir) = path.parent() {
        std::fs::create_dir_all(dir).map_err(EngineError::failed)?;
    }
    let name = path.file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default();
    let tmp = path.with_file_name(format!(".{name}.tmp"));
    std::fs::write(&tmp, text).map_err(EngineError::failed)?;
    std::fs::rename(&tmp, path).map_err(EngineError::failed)
}

// --- The state file ------------------------------------------------------------

/// `~/.config/wisp/onboarding.json`. Missing means nothing was done yet.
#[derive(Serialize, Deserialize, Default, Clone, Debug, PartialEq)]
pub struct Progress {
    /// Part 1, the setup, finished or skipped.
    #[serde(default)]
    pub setup_done: bool,
    /// Part 2, Meet Will, finished or skipped.
    #[serde(default)]
    pub intro_done: bool,
    /// The Meet Will chat, to open it again.
    #[serde(default)]
    pub intro_chat: Option<String>,
    /// AI setup was skipped: Meet Will waits until AI is set up.
    #[serde(default)]
    pub ai_skipped: bool,
}

pub fn parse_progress(text: &str) -> Progress {
    serde_json::from_str(text).unwrap_or_default()
}

fn read_progress() -> Progress {
    std::fs::read_to_string(state_path()).map(|t| parse_progress(&t)).unwrap_or_default()
}

fn save_progress(p: &Progress) -> Result<(), EngineError> {
    let text = serde_json::to_string_pretty(p).map_err(EngineError::failed)?;
    write_atomic(&state_path(), &format!("{text}\n"))
}

#[derive(Serialize)]
pub struct Start {
    progress: Progress,
    /// The person's first name, from their account ("" when it has none).
    name: String,
    /// The internet works (NetworkManager says "full"). True when that
    /// can't be asked, so the Wi-Fi page doesn't show for nothing.
    online: bool,
    /// This PC has Wi-Fi hardware.
    wifi: bool,
    /// The time zone now, such as "Europe/Skopje".
    timezone: String,
    /// The time zone was never set (UTC): the setup shows its page.
    timezone_needed: bool,
}

/// Everything the setup needs to decide which pages to show.
#[tauri::command]
pub async fn onboarding_start() -> Start {
    let (online, wifi) = match zbus::Connection::system().await {
        Ok(conn) => (connectivity_full(&conn).await.unwrap_or(true), wifi_device(&conn).await.is_some()),
        Err(_) => (true, false),
    };
    let timezone = current_timezone();
    Start {
        progress: read_progress(),
        name: first_name(),
        online,
        wifi,
        timezone_needed: timezone_unset(&timezone),
        timezone,
    }
}

#[tauri::command]
pub fn onboarding_progress() -> Progress {
    read_progress()
}

/// Mark a part as done ("setup" or "intro"), or AI as skipped.
#[tauri::command]
pub fn onboarding_mark(part: String, done: bool) -> Result<Progress, EngineError> {
    let mut p = read_progress();
    match part.as_str() {
        "setup" => p.setup_done = done,
        "intro" => p.intro_done = done,
        "ai-skipped" => p.ai_skipped = done,
        _ => return Err(EngineError::Failed(format!("Unknown part {part}."))),
    }
    save_progress(&p)?;
    Ok(p)
}

#[tauri::command]
pub fn onboarding_set_intro_chat(chat: String) -> Result<(), EngineError> {
    if chat.is_empty() || !chat.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_') {
        return Err(EngineError::Failed("That chat id isn't valid.".into()));
    }
    let mut p = read_progress();
    p.intro_chat = Some(chat);
    save_progress(&p)
}

/// "Set up Wisp again" in Settings: the setup opens in a window of its own.
#[tauri::command]
pub fn onboarding_open(part: String) -> Result<(), EngineError> {
    let flag = match part.as_str() {
        "setup" => "--setup",
        "intro" => "--intro",
        _ => return Err(EngineError::Failed(format!("Unknown part {part}."))),
    };
    let exe = std::env::current_exe().map_err(EngineError::failed)?;
    std::process::Command::new(exe).arg(flag).spawn().map_err(EngineError::failed)?;
    Ok(())
}

// --- The person's name ---------------------------------------------------------

/// The first word of the account's full name (the GECOS field the installer
/// fills in), else nothing: "Lazar Dinov,,," -> "Lazar".
pub fn first_name_from_gecos(gecos: &str) -> String {
    let full = gecos.split(',').next().unwrap_or("").trim();
    full.split_whitespace().next().unwrap_or("").to_string()
}

fn first_name() -> String {
    // SAFETY: getpwuid returns a pointer into static storage or null; it is
    // read at once, before any other call could change it.
    unsafe {
        let pw = libc::getpwuid(libc::getuid());
        if pw.is_null() || (*pw).pw_gecos.is_null() {
            return String::new();
        }
        let gecos = std::ffi::CStr::from_ptr((*pw).pw_gecos).to_string_lossy().to_string();
        first_name_from_gecos(&gecos)
    }
}

// --- Time zone -----------------------------------------------------------------

/// The zone /etc/localtime points at, such as "Europe/Skopje".
fn current_timezone() -> String {
    std::fs::read_link("/etc/localtime")
        .ok()
        .and_then(|p| {
            let s = p.to_string_lossy().to_string();
            s.split("zoneinfo/").nth(1).map(str::to_string)
        })
        .unwrap_or_else(|| "UTC".to_string())
}

/// UTC is what a PC has when nobody chose: the installer hides its time
/// page (D-7.05-4), so only a network guess during the install sets it.
pub fn timezone_unset(zone: &str) -> bool {
    matches!(zone, "" | "UTC" | "Etc/UTC" | "Etc/UCT" | "UCT" | "Universal" | "Zulu" | "Etc/Universal" | "Etc/Zulu" | "GMT" | "Etc/GMT")
}

#[derive(Serialize, Debug, PartialEq)]
pub struct Zone {
    /// "Europe/Skopje"
    id: String,
    /// "Skopje"
    city: String,
    /// "Europe"
    region: String,
}

/// Every zone in tzdata's zone1970.tab, by city.
pub fn zones_from_tab(tab: &str) -> Vec<Zone> {
    let mut zones: Vec<Zone> = tab
        .lines()
        .filter(|l| !l.starts_with('#'))
        .filter_map(|l| l.split('\t').nth(2))
        .filter(|id| id.contains('/'))
        .map(|id| {
            let (region, city) = id.split_once('/').unwrap_or(("", id));
            let city = city.rsplit('/').next().unwrap_or(city).replace('_', " ");
            Zone { id: id.to_string(), city, region: region.replace('_', " ") }
        })
        .collect();
    zones.sort_by(|a, b| a.city.cmp(&b.city));
    zones.dedup_by(|a, b| a.id == b.id);
    zones
}

#[tauri::command]
pub fn time_zones() -> Vec<Zone> {
    let tab = std::fs::read_to_string("/usr/share/zoneinfo/zone1970.tab").unwrap_or_default();
    zones_from_tab(&tab)
}

fn valid_zone(zone: &str) -> bool {
    !zone.is_empty()
        && !zone.contains("..")
        && zone.chars().all(|c| c.is_ascii_alphanumeric() || "/_-+".contains(c))
        && Path::new("/usr/share/zoneinfo").join(zone).is_file()
}

/// Set the time zone through systemd-timedated, which asks for the
/// password itself when the account needs one.
#[tauri::command]
pub async fn set_time_zone(zone: String) -> Result<(), EngineError> {
    if !valid_zone(&zone) {
        return Err(EngineError::Failed(format!("Wisp doesn't know the time zone {zone}.")));
    }
    let conn = zbus::Connection::system().await.map_err(EngineError::failed)?;
    conn.call_method(
        Some("org.freedesktop.timedate1"),
        "/org/freedesktop/timedate1",
        Some("org.freedesktop.timedate1"),
        "SetTimezone",
        &(zone.as_str(), true),
    )
    .await
    .map_err(|e| EngineError::Failed(format!("Couldn't set the time zone. {e}")))?;
    Ok(())
}

/// GNOME's own "Automatic Time Zone", which needs Location Services.
#[tauri::command]
pub async fn set_automatic_time_zone(on: bool) -> Result<(), EngineError> {
    let v = if on { "true" } else { "false" };
    if on {
        gsettings(&["set", "org.gnome.system.location", "enabled", "true"]).await?;
    }
    gsettings(&["set", "org.gnome.desktop.datetime", "automatic-timezone", v]).await
}

// --- Wi-Fi (NetworkManager over D-Bus) ---------------------------------------------

const NM: &str = "org.freedesktop.NetworkManager";
const NM_PATH: &str = "/org/freedesktop/NetworkManager";
const NM_DEVICE: &str = "org.freedesktop.NetworkManager.Device";
const NM_WIRELESS: &str = "org.freedesktop.NetworkManager.Device.Wireless";
const NM_AP: &str = "org.freedesktop.NetworkManager.AccessPoint";
const NM_DEVICE_TYPE_WIFI: u32 = 2;
const NM_CONNECTIVITY_FULL: u32 = 4;
/// NM_802_11_AP_SEC_KEY_MGMT_802_1X: a work or school network with a user name.
const SEC_8021X: u32 = 0x200;

async fn proxy<'a>(conn: &zbus::Connection, path: &'a str, iface: &'a str) -> zbus::Result<zbus::Proxy<'a>> {
    zbus::Proxy::new(conn, NM, path.to_string(), iface).await
}

async fn connectivity_full(conn: &zbus::Connection) -> zbus::Result<bool> {
    let nm = proxy(conn, NM_PATH, NM).await?;
    Ok(nm.get_property::<u32>("Connectivity").await? == NM_CONNECTIVITY_FULL)
}

async fn wifi_device(conn: &zbus::Connection) -> Option<OwnedObjectPath> {
    let nm = proxy(conn, NM_PATH, NM).await.ok()?;
    let devices: Vec<OwnedObjectPath> = nm.call("GetDevices", &()).await.ok()?;
    for d in devices {
        let dev = proxy(conn, d.as_str(), NM_DEVICE).await.ok()?;
        if dev.get_property::<u32>("DeviceType").await.ok() == Some(NM_DEVICE_TYPE_WIFI) {
            return Some(d);
        }
    }
    None
}

#[derive(Serialize, Debug, PartialEq, Clone)]
pub struct Network {
    ssid: String,
    /// 0 to 100
    strength: u8,
    /// Needs a password.
    secure: bool,
    /// A work or school network (a user name too): GNOME Settings sets it up.
    enterprise: bool,
    /// The one this PC is on.
    active: bool,
}

/// One row per network name, the strongest first; hidden names left out.
pub fn merge_networks(mut seen: Vec<Network>) -> Vec<Network> {
    seen.retain(|n| !n.ssid.trim().is_empty());
    seen.sort_by(|a, b| b.active.cmp(&a.active).then(b.strength.cmp(&a.strength)));
    let mut out: Vec<Network> = Vec::new();
    for n in seen {
        if !out.iter().any(|o| o.ssid == n.ssid) {
            out.push(n);
        }
    }
    out
}

/// The Wi-Fi networks in reach. Asks for a new scan; the next call sees it.
#[tauri::command]
pub async fn wifi_networks() -> Result<Vec<Network>, EngineError> {
    let conn = zbus::Connection::system().await.map_err(EngineError::failed)?;
    let Some(dev) = wifi_device(&conn).await else { return Ok(Vec::new()) };
    let wl = proxy(&conn, dev.as_str(), NM_WIRELESS).await.map_err(EngineError::failed)?;
    let _ = wl.call_method("RequestScan", &(HashMap::<&str, ZValue>::new(),)).await;
    let active: Option<OwnedObjectPath> = wl.get_property("ActiveAccessPoint").await.ok();
    let aps: Vec<OwnedObjectPath> = wl.call("GetAllAccessPoints", &()).await.map_err(EngineError::failed)?;
    let mut seen = Vec::new();
    for ap in aps {
        let Ok(p) = proxy(&conn, ap.as_str(), NM_AP).await else { continue };
        let ssid: Vec<u8> = p.get_property("Ssid").await.unwrap_or_default();
        let strength: u8 = p.get_property("Strength").await.unwrap_or(0);
        let flags: u32 = p.get_property("Flags").await.unwrap_or(0);
        let wpa: u32 = p.get_property("WpaFlags").await.unwrap_or(0);
        let rsn: u32 = p.get_property("RsnFlags").await.unwrap_or(0);
        seen.push(Network {
            ssid: String::from_utf8_lossy(&ssid).to_string(),
            strength,
            secure: flags & 1 == 1 || wpa != 0 || rsn != 0,
            enterprise: (wpa | rsn) & SEC_8021X != 0,
            active: active.as_ref().is_some_and(|a| a.as_str() == ap.as_str()),
        });
    }
    Ok(merge_networks(seen))
}

/// Join a network. The password goes to NetworkManager over D-Bus only;
/// it never shows in a process list.
#[tauri::command]
pub async fn wifi_connect(ssid: String, password: Option<String>) -> Result<(), EngineError> {
    if ssid.is_empty() || ssid.len() > 32 {
        return Err(EngineError::Failed("That network name isn't valid.".into()));
    }
    let conn = zbus::Connection::system().await.map_err(EngineError::failed)?;
    let dev = wifi_device(&conn).await.ok_or_else(|| EngineError::failed("This computer has no Wi-Fi."))?;
    let mut settings: HashMap<&str, HashMap<&str, ZValue>> = HashMap::new();
    settings.insert("connection", HashMap::from([("type", ZValue::from("802-11-wireless")), ("id", ZValue::from(ssid.as_str()))]));
    settings.insert(
        "802-11-wireless",
        HashMap::from([("ssid", ZValue::from(ssid.as_bytes().to_vec())), ("mode", ZValue::from("infrastructure"))]),
    );
    if let Some(pw) = password.as_deref().filter(|p| !p.is_empty()) {
        if pw.len() < 8 || pw.len() > 63 {
            return Err(EngineError::Failed("Wi-Fi passwords are 8 to 63 characters long.".into()));
        }
        settings.insert("802-11-wireless-security", HashMap::from([("key-mgmt", ZValue::from("wpa-psk")), ("psk", ZValue::from(pw))]));
    }
    let root = OwnedObjectPath::try_from("/").map_err(EngineError::failed)?;
    let nm = proxy(&conn, NM_PATH, NM).await.map_err(EngineError::failed)?;
    nm.call_method("AddAndActivateConnection", &(settings, dev, root))
        .await
        .map_err(|e| EngineError::Failed(format!("Couldn't join {ssid}. {e}")))?;
    // Wait up to 20 s for the internet to work.
    for _ in 0..20 {
        tokio::time::sleep(Duration::from_secs(1)).await;
        if connectivity_full(&conn).await.unwrap_or(false) {
            return Ok(());
        }
    }
    Err(EngineError::Failed(format!("Joined {ssid}, but the internet isn't working yet. Check the password, or try again.")))
}

/// GNOME Settings' Wi-Fi page, for hidden and work or school networks.
#[tauri::command]
pub fn open_wifi_settings() -> Result<(), EngineError> {
    std::process::Command::new("gnome-control-center").arg("wifi").spawn().map_err(EngineError::failed)?;
    Ok(())
}

// --- Look ----------------------------------------------------------------------

async fn gsettings(args: &[&str]) -> Result<(), EngineError> {
    let out = tokio::process::Command::new("gsettings").args(args).output().await.map_err(EngineError::failed)?;
    if out.status.success() {
        Ok(())
    } else {
        Err(EngineError::Failed(String::from_utf8_lossy(&out.stderr).trim().to_string()))
    }
}

/// Wisp's colours (D-7.04-7): "follow" or a theme, saved by appearance.rs
/// in the file the Wisp app, Wisp Store and the shell read.
pub const WISP_THEMES: [&str; 5] = ["follow", "paper", "night", "forest", "dusk"];

/// The Look page (D-7.06-4): light, dark or automatic for GNOME and every
/// Wisp part; Wisp's colours; larger text. Automatic is a Wisp setting the
/// shell extension follows (autodark.js): dark during Night Light's hours.
#[tauri::command]
pub async fn set_look(scheme: String, theme: String, large_text: bool) -> Result<(), EngineError> {
    let (color, auto) = match scheme.as_str() {
        "light" => ("default", false),
        "dark" => ("prefer-dark", false),
        "auto" => ("", true),
        _ => return Err(EngineError::Failed(format!("Unknown style {scheme}."))),
    };
    if !WISP_THEMES.contains(&theme.as_str()) {
        return Err(EngineError::Failed(format!("Unknown theme {theme}.")));
    }
    gsettings(&["set", "org.gnome.shell.extensions.wisp-spotlight", "auto-dark", if auto { "true" } else { "false" }]).await?;
    if !auto {
        gsettings(&["set", "org.gnome.desktop.interface", "color-scheme", color]).await?;
    }
    let scale = if large_text { "1.25" } else { "1.0" };
    gsettings(&["set", "org.gnome.desktop.interface", "text-scaling-factor", scale]).await?;
    crate::appearance::appearance_set(theme).await.map(|_| ()).map_err(EngineError::Failed)
}

// --- Meet Will: answers into ~/Will --------------------------------------------------

/// Put `body` between Wisp's markers in `text`, replacing what was there
/// before, or add it at the end. Everything else in the file stays.
pub fn put_section(text: &str, key: &str, body: &str) -> String {
    let start = format!("<!-- wisp:{key} -->");
    let end = format!("<!-- /wisp:{key} -->");
    let block = format!("{start}\n{}\n{end}", body.trim());
    if let (Some(a), Some(b)) = (text.find(&start), text.find(&end)) {
        if a < b {
            return format!("{}{}{}", &text[..a], block, &text[b + end.len()..]);
        }
    }
    let base = text.trim_end();
    if base.is_empty() {
        format!("{block}\n")
    } else {
        format!("{base}\n\n{block}\n")
    }
}

/// The four styles of the first question, in words Will reads.
pub fn style_text(style: &str, own_words: &str, name: &str) -> String {
    let who = if name.trim().is_empty() { "the person".to_string() } else { name.trim().to_string() };
    let how = match style {
        "calm" => "Calm and short: straight answers with no fluff. Keep replies brief unless asked for more.".to_string(),
        "friendly" => "Friendly and warm: chatty, and explain things kindly, step by step when it helps.".to_string(),
        "professional" => "Professional: clear, formal and precise. No jokes and no emoji.".to_string(),
        "playful" => "Playful: light-hearted, with the odd joke or emoji, but never in the middle of serious work.".to_string(),
        _ => format!("In {who}'s own words: {}", own_words.trim()),
    };
    format!("## How to talk with {who}\n\n{how}\n\n(Chosen in Meet Will. Change it here any time.)")
}

fn edit_will_file(file: &str, key: &str, body: &str) -> Result<(), EngineError> {
    let path = will_dir().join(file);
    let text = std::fs::read_to_string(&path).unwrap_or_default();
    write_atomic(&path, &put_section(&text, key, body))
}

/// The first answer: how Will talks, in Personality.md (Hermes's SOUL.md).
#[tauri::command]
pub fn intro_save_style(style: String, own_words: String, name: String) -> Result<(), EngineError> {
    if style == "own" && own_words.trim().is_empty() {
        return Err(EngineError::Failed("Say how Will should talk first.".into()));
    }
    edit_will_file("Personality.md", "talk", &style_text(&style, &own_words, &name))
}

/// The person's name and a bit about them, then what they use Wisp for, in
/// How I use Wisp.md: Will reads it in every chat, even with memory off.
#[tauri::command]
pub fn intro_save_about(name: String, about: String) -> Result<(), EngineError> {
    let mut body = String::from("## About me\n\n");
    if !name.trim().is_empty() {
        body.push_str(&format!("Call me {}.", name.trim()));
    }
    if !about.trim().is_empty() {
        body.push_str(&format!(" {}", about.trim()));
    }
    edit_will_file("How I use Wisp.md", "about", body.trim())
}

#[tauri::command]
pub fn intro_save_uses(uses: Vec<String>, own_words: String) -> Result<(), EngineError> {
    let mut body = String::from("## What I use Wisp for\n\n");
    for u in uses.iter().map(|u| u.trim()).filter(|u| !u.is_empty()) {
        body.push_str(&format!("- {u}\n"));
    }
    if !own_words.trim().is_empty() {
        body.push_str(&format!("\n{}\n", own_words.trim()));
    }
    edit_will_file("How I use Wisp.md", "uses", body.trim())
}

// --- Meet Will: what Will hears with each answer ------------------------------------------

/// What Wisp shows first, before Will has said anything (his greeting is
/// Wisp's own words, so it is there at once). Will is told he said it.
pub fn greeting(name: &str) -> String {
    let hi = if name.trim().is_empty() { "Hi!".to_string() } else { format!("Hi {}!", name.trim()) };
    format!(
        "{hi} I'm **Will**, the fox who lives in Wisp. I can open apps, find files, change settings, install things and build projects with you. Press **Super** any time and just type.\n\n\
         A few quick questions so I work the way you like. Your answers go in my folder, **~/Will**, and you can change them any time.\n\n\
         **First: how should I talk to you?**"
    )
}

const INTRO_BASE: &str = "This chat is Wisp's first-run introduction, \"Meet Will\". You opened it with a greeting \
(you said who you are, that the answers go in ~/Will, and asked how you should talk to the person). \
Wisp shows the person buttons for each question and has already saved their answer itself; do not write files, \
run commands, use tools or change settings in this chat. Reply in two or three short sentences at most. \
Never list the answer options: Wisp shows them under your message.";

/// The steps, in order, and what Will is asked to do after each answer.
pub const INTRO_STEPS: [&str; 5] = ["style", "about", "uses", "careful", "memory"];

pub fn intro_instructions(step: &str) -> Option<String> {
    let next = match step {
        "style" => "The person just told you how you should talk; talk that way from now on. React in one short sentence, \
            then ask what you should call them and a little about them, such as what they do. Wisp shows a short form.",
        "about" => "The person just told you their name and maybe a bit about themselves. Greet them by name in one sentence, \
            then ask what they will use this computer for. Wisp shows choices; they can pick several.",
        "uses" => "React to what they will use the computer for in one sentence. Then ask how careful you should be: \
            on Careful you ask before almost everything, on Balanced (the usual choice) you ask before anything risky, \
            on Free you only ask before deleting things, admin steps and payments. Keep it short; Wisp shows the three choices.",
        "careful" => "Confirm the level they picked in one sentence. Then ask whether you should remember things about them \
            between chats, and keep a short list of what you did together lately (~/Will/Current.md), so they never have to \
            explain twice. Say that memory is on unless they say no, and that they can read and change everything you \
            remember in ~/Will.",
        "memory" => "Confirm their memory choice in one sentence. Then say that everything they told you is saved in ~/Will, \
            where they can read and change it any time, and ask if they would like you to do something for them right now. \
            Wisp shows a few ideas. This is the last question of the introduction.",
        _ => return None,
    };
    Some(format!("{INTRO_BASE}\n\n{next}"))
}

/// What Wisp shows if Will can't answer (no AI reached, a failed run): the
/// next question in Wisp's own words, so the introduction never gets stuck.
pub fn intro_fallback(step: &str) -> Option<&'static str> {
    Some(match step {
        "style" => "Got it. **What should I call you?** And if you like, tell me a little about yourself.",
        "about" => "Nice to meet you! **What will you use this computer for?** Pick as many as you like.",
        "uses" => "Thanks. **How careful should I be?** I always ask before deleting things, admin steps and payments.",
        "careful" => "Done. **Should I remember things about you, and what we did lately, between chats?** Memory is on unless you say no.",
        "memory" => "All set. Everything you told me is in **~/Will**, and you can change it any time. **Want me to do something for you now?**",
        _ => return None,
    })
}

#[tauri::command]
pub fn intro_texts(name: String) -> Value {
    let fallbacks: HashMap<&str, &str> = INTRO_STEPS.iter().filter_map(|s| intro_fallback(s).map(|f| (*s, f))).collect();
    json!({"greeting": greeting(&name), "fallbacks": fallbacks})
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names_come_from_the_full_name() {
        assert_eq!(first_name_from_gecos("Lazar Dinov,,,"), "Lazar");
        assert_eq!(first_name_from_gecos("  Ana  "), "Ana");
        assert_eq!(first_name_from_gecos(""), "");
        assert_eq!(first_name_from_gecos(",,,"), "");
    }

    #[test]
    fn utc_counts_as_unset() {
        assert!(timezone_unset("UTC"));
        assert!(timezone_unset("Etc/UTC"));
        assert!(!timezone_unset("Europe/Skopje"));
        assert!(!timezone_unset("America/New_York"));
    }

    #[test]
    fn zones_are_read_from_the_tab() {
        let tab = "# comment\nMK\t+4159+02126\tEurope/Skopje\nUS\t+404251-0740023\tAmerica/New_York\tEastern\nAR\t-3436-05827\tAmerica/Argentina/Buenos_Aires\n";
        let z = zones_from_tab(tab);
        assert_eq!(z.len(), 3);
        assert_eq!(z[0], Zone { id: "America/Argentina/Buenos_Aires".into(), city: "Buenos Aires".into(), region: "America".into() });
        assert_eq!(z[1].city, "New York");
        assert_eq!(z[2].id, "Europe/Skopje");
    }

    #[test]
    fn networks_merge_by_name() {
        let n = |ssid: &str, strength: u8, active: bool| Network { ssid: ssid.into(), strength, secure: true, enterprise: false, active };
        let out = merge_networks(vec![n("Home", 40, false), n("", 90, false), n("Cafe", 70, false), n("Home", 80, false), n("Office", 20, true)]);
        let names: Vec<_> = out.iter().map(|x| (x.ssid.as_str(), x.strength)).collect();
        assert_eq!(names, vec![("Office", 20), ("Home", 80), ("Cafe", 70)]);
    }

    #[test]
    fn sections_are_replaced_not_repeated() {
        let start = "# How I use Wisp\n\n<!--\nnotes\n-->\n";
        let once = put_section(start, "about", "## About me\n\nCall me Ana.");
        assert!(once.starts_with(start.trim_end()));
        assert!(once.contains("<!-- wisp:about -->\n## About me\n\nCall me Ana.\n<!-- /wisp:about -->"));
        let twice = put_section(&once, "about", "## About me\n\nCall me Lazar.");
        assert_eq!(twice.matches("wisp:about -->").count(), 2);
        assert!(twice.contains("Call me Lazar.") && !twice.contains("Call me Ana."));
        let other = put_section(&twice, "uses", "## What I use Wisp for\n\n- Coding");
        assert!(other.contains("Call me Lazar.") && other.contains("- Coding"));
        assert_eq!(put_section("", "talk", "x"), "<!-- wisp:talk -->\nx\n<!-- /wisp:talk -->\n");
    }

    #[test]
    fn styles_read_well() {
        assert!(style_text("calm", "", "Ana").starts_with("## How to talk with Ana\n\nCalm and short"));
        assert!(style_text("own", "Like a pirate", "").contains("In the person's own words: Like a pirate"));
    }

    #[test]
    fn every_step_has_words() {
        for s in INTRO_STEPS {
            assert!(intro_instructions(s).is_some(), "{s}");
            assert!(intro_fallback(s).is_some(), "{s}");
        }
        assert!(intro_instructions("anything else").is_none());
        assert!(greeting("").starts_with("Hi! I'm **Will**"));
        assert!(greeting("Ana").starts_with("Hi Ana!"));
    }

    #[test]
    fn progress_reads_old_and_broken_files() {
        assert_eq!(parse_progress("not json"), Progress::default());
        assert!(parse_progress("{\"setup_done\": true}").setup_done);
    }
}
