//! Skill recording (Phase 4.07): show Will a job so he can learn it.
//!
//! The Wisp GNOME Shell extension records (its `recorder.js`): steps,
//! screenshots and the microphone (D-4.07-1), into a folder per recording in
//! `~/.local/share/wisp/recordings/<id>/`. This side:
//! - starts and stops recordings through the extension's D-Bus object, and
//!   waits for one it started (the window steps aside meanwhile);
//! - lists the recordings and shows one step by step, so the user checks
//!   everything before Will sees anything (D-4.07-3). Steps can be left out,
//!   and the recording named;
//! - has `/usr/libexec/wisp/wisp-recording` (run with Hermes's own Python,
//!   for Pillow and the local speech-to-text) make the small pictures, write
//!   down what was said on this PC, and make the pictures Will gets;
//! - writes the message that asks Will to save the job as a skill at once
//!   (D-4.07-2). The app sends it as a new chat, so the user sees exactly
//!   what went to Will.
//!
//! The extension's `recording.json` is never written here; Wisp's own notes
//! on a recording (its name, left-out steps, when it was taught) live beside
//! it in `wisp.json`. Recordings stay on the PC until the user deletes them
//! (D-4.07-3).

use std::collections::{BTreeMap, BTreeSet};
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::Duration;

use serde::{Deserialize, Serialize};
use serde_json::Value;
use tokio::process::Command;

use crate::engine::EngineError;

/// Where recordings live: $XDG_DATA_HOME/wisp/recordings.
pub fn recordings_dir() -> PathBuf {
    if let Some(dir) = std::env::var_os("WISP_RECORDINGS_DIR") {
        return PathBuf::from(dir);
    }
    let data = std::env::var_os("XDG_DATA_HOME")
        .map(PathBuf::from)
        .filter(|p| p.is_absolute())
        .unwrap_or_else(|| {
            std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default().join(".local/share")
        });
    data.join("wisp/recordings")
}

fn helper_bin() -> PathBuf {
    std::env::var_os("WISP_RECORDING_BIN")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/usr/libexec/wisp/wisp-recording"))
}

/// A recording's folder, refusing ids that would reach outside.
fn folder(id: &str) -> Result<PathBuf, EngineError> {
    let ok = id.starts_with("rec-")
        && id.len() < 80
        && id.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_');
    if !ok {
        return Err(EngineError::failed("That recording isn’t there."));
    }
    let dir = recordings_dir().join(id);
    if !dir.join("recording.json").is_file() {
        return Err(EngineError::failed("That recording isn’t there any more."));
    }
    Ok(dir)
}

// ---------------------------------------------------------------------------
// What the extension writes (recorder.js, version 1)

#[derive(Deserialize, Default)]
struct Raw {
    #[serde(default)]
    id: String,
    #[serde(default)]
    started: String,
    #[serde(default)]
    ended: Option<String>,
    #[serde(default)]
    seconds: f64,
    #[serde(default)]
    screen: Screen,
    #[serde(default)]
    mic: bool,
    #[serde(default)]
    voice: Vec<Value>,
    #[serde(default)]
    steps: Vec<RawStep>,
}

#[derive(Deserialize, Serialize, Default, Clone, Copy)]
struct Screen {
    #[serde(default)]
    width: f64,
    #[serde(default)]
    height: f64,
}

#[derive(Deserialize, Default, Clone)]
struct RawStep {
    n: u32,
    #[serde(default)]
    t: f64,
    #[serde(default)]
    kind: String,
    #[serde(default)]
    app: String,
    #[serde(default)]
    window: String,
    #[serde(default)]
    button: String,
    #[serde(default)]
    double: bool,
    x: Option<f64>,
    y: Option<f64>,
    #[serde(default)]
    text: Option<String>,
    #[serde(default)]
    box_now: Option<String>,
    #[serde(default)]
    hidden: bool,
    #[serde(default)]
    keys: String,
    #[serde(default)]
    times: Option<u32>,
    #[serde(default)]
    shot: Option<String>,
}

/// Wisp's own notes on a recording (wisp.json).
#[derive(Deserialize, Serialize, Default, Clone)]
struct Notes {
    #[serde(default)]
    name: String,
    #[serde(default)]
    left_out: BTreeSet<u32>,
    #[serde(default)]
    taught: Vec<Taught>,
}

#[derive(Deserialize, Serialize, Clone)]
pub struct Taught {
    /// The chat Will learned it in.
    pub chat: String,
    /// The skill's name, as Will was asked to save it.
    pub skill: String,
    /// Seconds since 1970.
    pub at: u64,
}

fn read_raw(dir: &Path) -> Result<Raw, EngineError> {
    let text = std::fs::read_to_string(dir.join("recording.json"))
        .map_err(|_| EngineError::failed("That recording isn’t there any more."))?;
    serde_json::from_str(&text).map_err(|_| EngineError::failed("This recording can’t be read."))
}

fn read_notes(dir: &Path) -> Notes {
    std::fs::read_to_string(dir.join("wisp.json"))
        .ok()
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or_default()
}

fn write_notes(dir: &Path, notes: &Notes) -> Result<(), EngineError> {
    let text = serde_json::to_string_pretty(notes).map_err(EngineError::failed)?;
    let tmp = dir.join("wisp.json.tmp");
    std::fs::write(&tmp, text)
        .and_then(|_| std::fs::rename(&tmp, dir.join("wisp.json")))
        .map_err(|e| EngineError::failed(format!("Couldn’t save that ({e}).")))
}

/// What was said around each step (said.json from `wisp-recording transcribe`).
struct Said {
    done: bool,
    steps: BTreeMap<String, String>,
}

fn read_said(dir: &Path) -> Said {
    let v: Value = std::fs::read_to_string(dir.join("said.json"))
        .ok()
        .and_then(|t| serde_json::from_str(&t).ok())
        .unwrap_or(Value::Null);
    let steps = v
        .get("steps")
        .and_then(Value::as_object)
        .map(|m| {
            m.iter()
                .filter_map(|(k, v)| Some((k.clone(), v.as_str()?.to_string())))
                .collect()
        })
        .unwrap_or_default();
    Said { done: v.get("done").and_then(Value::as_bool).unwrap_or(false), steps }
}

// ---------------------------------------------------------------------------
// Steps in plain words

fn quote(text: &str) -> String {
    let one_line: String = text.split_whitespace().collect::<Vec<_>>().join(" ");
    let short: String = one_line.chars().take(160).collect();
    if short.len() < one_line.len() {
        format!("“{short}…”")
    } else {
        format!("“{short}”")
    }
}

/// "Files (Downloads)", or a part of GNOME by its own name.
fn place(s: &RawStep) -> String {
    if s.app == "GNOME" {
        return match s.window.as_str() {
            "Top bar" => "the top bar".into(),
            "Desktop" => "the desktop".into(),
            "Activities overview" => "the Activities overview".into(),
            other if !other.is_empty() => other.to_string(),
            _ => "GNOME".into(),
        };
    }
    let app = if s.app.is_empty() { "an app" } else { &s.app };
    let title = s.window.trim().trim_start_matches('*');
    // Window titles often end with the app's name ("Notes - gedit").
    let title = title
        .strip_suffix(&format!(" - {app}"))
        .or_else(|| title.strip_suffix(&format!(" — {app}")))
        .unwrap_or(title);
    if title.is_empty() || title.eq_ignore_ascii_case(app) {
        app.to_string()
    } else {
        format!("{app} ({title})")
    }
}

/// One step in plain words, as the check page shows it and Will reads it.
fn describe(s: &RawStep) -> String {
    let at = place(s);
    match s.kind.as_str() {
        "click" => {
            let how = match (s.button.as_str(), s.double) {
                ("right", _) => "Right-clicked",
                ("middle", _) => "Middle-clicked",
                (_, true) => "Double-clicked",
                _ => "Clicked",
            };
            format!("{how} in {at}")
        }
        "type" => {
            if s.hidden {
                format!("Typed a password in {at} (not recorded)")
            } else if let Some(text) = s.text.as_deref().filter(|t| !t.trim().is_empty()) {
                format!("Typed {} in {at}", quote(text))
            } else if let Some(now) = &s.box_now {
                if now.trim().is_empty() {
                    format!("Cleared a text box in {at}")
                } else {
                    format!("Changed a text box in {at} to {}", quote(now))
                }
            } else {
                format!("Typed in {at}")
            }
        }
        "keys" => {
            let times = s.times.filter(|t| *t > 1).map(|t| format!(" ×{t}")).unwrap_or_default();
            format!("Pressed {}{times} in {at}", s.keys)
        }
        "window" => format!("A window opened: {at}"),
        _ => format!("Did something in {at}"),
    }
}

fn clock(t: f64) -> String {
    let s = t.max(0.0).round() as u64;
    format!("{}:{:02}", s / 60, s % 60)
}

/// "send-the-weekly-report" from "Send the weekly report!" (Hermes's skill
/// names: lowercase letters, digits, dots, dashes, underscores).
pub fn skill_slug(name: &str) -> String {
    let mut out = String::new();
    for c in name.to_lowercase().chars() {
        if c.is_ascii_alphanumeric() {
            out.push(c);
        } else if !out.ends_with('-') && !out.is_empty() {
            out.push('-');
        }
        if out.len() >= 48 {
            break;
        }
    }
    let out = out.trim_matches('-').to_string();
    if out.is_empty() {
        "recorded-job".into()
    } else {
        out
    }
}

// ---------------------------------------------------------------------------
// What the page gets

#[derive(Serialize)]
pub struct Summary {
    pub id: String,
    pub name: String,
    pub started: String,
    pub seconds: u64,
    /// Steps that would go to Will (left-out ones not counted).
    pub steps: usize,
    pub shots: usize,
    /// The first screenshot's small picture, for the list.
    pub thumb: Option<String>,
    pub taught: Option<Taught>,
    /// Still being recorded (no end time yet).
    pub recording: bool,
}

#[derive(Serialize)]
pub struct StepView {
    pub n: u32,
    /// "0:42" into the recording.
    pub at: String,
    pub kind: String,
    pub text: String,
    pub shot: Option<String>,
    pub thumb: Option<String>,
    /// Where the click was, as a share of the screenshot (0..1), for the ring.
    pub mark: Option<(f64, f64)>,
    pub left_out: bool,
    /// What the user said around this step, once written down.
    pub said: Option<String>,
}

#[derive(Serialize)]
pub struct RecordingView {
    pub id: String,
    pub name: String,
    pub started: String,
    pub seconds: u64,
    pub steps: Vec<StepView>,
    /// What was said after the last step.
    pub said_end: Option<String>,
    /// The microphone was on for some of it.
    pub has_voice: bool,
    /// What was said is written down (or there was nothing to write).
    pub transcribed: bool,
    pub taught: Vec<Taught>,
    pub skill: String,
}

fn summary(dir: &Path) -> Option<Summary> {
    let raw = read_raw(dir).ok()?;
    let notes = read_notes(dir);
    let kept: Vec<&RawStep> = raw.steps.iter().filter(|s| !notes.left_out.contains(&s.n)).collect();
    let first_shot = kept.iter().find_map(|s| s.shot.as_deref());
    let thumb = first_shot
        .map(|shot| dir.join("thumbs").join(Path::new(shot).with_extension("jpg").file_name().unwrap_or_default()))
        .filter(|p| p.is_file())
        .map(|p| p.to_string_lossy().into_owned());
    Some(Summary {
        id: if raw.id.is_empty() { dir.file_name()?.to_string_lossy().into_owned() } else { raw.id.clone() },
        name: notes.name.clone(),
        started: raw.started.clone(),
        seconds: raw.seconds.max(0.0).round() as u64,
        steps: kept.len(),
        shots: kept.iter().filter(|s| s.shot.is_some()).count(),
        thumb,
        taught: notes.taught.last().cloned(),
        recording: raw.ended.is_none(),
    })
}

fn view(dir: &Path) -> Result<RecordingView, EngineError> {
    let raw = read_raw(dir)?;
    let notes = read_notes(dir);
    let said = read_said(dir);
    let has_voice = !raw.voice.is_empty() && raw.mic;
    let screen = raw.screen;
    let steps = raw
        .steps
        .iter()
        .map(|s| {
            let shot = s.shot.as_ref().map(|p| dir.join(p)).filter(|p| p.is_file());
            let thumb = s
                .shot
                .as_ref()
                .map(|p| dir.join("thumbs").join(Path::new(p).with_extension("jpg").file_name().unwrap_or_default()))
                .filter(|p| p.is_file());
            let mark = match (s.kind.as_str(), s.x, s.y) {
                ("click", Some(x), Some(y)) if screen.width > 0.0 && screen.height > 0.0 && shot.is_some() => {
                    Some(((x / screen.width).clamp(0.0, 1.0), (y / screen.height).clamp(0.0, 1.0)))
                }
                _ => None,
            };
            StepView {
                n: s.n,
                at: clock(s.t),
                kind: s.kind.clone(),
                text: describe(s),
                shot: shot.map(|p| p.to_string_lossy().into_owned()),
                thumb: thumb.map(|p| p.to_string_lossy().into_owned()),
                mark,
                left_out: notes.left_out.contains(&s.n),
                said: said.steps.get(&s.n.to_string()).cloned(),
            }
        })
        .collect();
    let id = dir.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
    Ok(RecordingView {
        id,
        skill: skill_slug(&notes.name),
        name: notes.name,
        started: raw.started,
        seconds: raw.seconds.max(0.0).round() as u64,
        steps,
        said_end: said.steps.get("end").cloned(),
        has_voice,
        transcribed: !has_voice || said.done,
        taught: notes.taught,
    })
}

/// The message that asks Will to learn the job (D-4.07-2: he saves the
/// skill at once). `pictures` maps a step to the number of its picture.
fn teach_text(view: &RecordingView, pictures: &BTreeMap<u32, usize>) -> String {
    let name = if view.name.trim().is_empty() { "A job I recorded" } else { view.name.trim() };
    let mut lines = vec![
        format!("I recorded myself doing a job on this computer so you can learn it as a skill: “{name}”."),
        String::new(),
        "Here is every step I kept, in order. A picture is attached for the steps that say so (in the same order), \
         with a red ring where I clicked. What I said out loud while working is under the step it belongs to."
            .to_string(),
        String::new(),
    ];
    let mut k = 0;
    for step in view.steps.iter().filter(|s| !s.left_out) {
        k += 1;
        let pic = pictures.get(&step.n).map(|p| format!(" [picture {p}]")).unwrap_or_default();
        lines.push(format!("{k}. ({}) {}{pic}", step.at, step.text));
        if let Some(said) = &step.said {
            lines.push(format!("   I said: {}", quote(said)));
        }
    }
    if let Some(end) = &view.said_end {
        lines.push(format!("At the end I said: {}", quote(end)));
    }
    let taught_before = !view.taught.is_empty();
    lines.extend([
        String::new(),
        format!(
            "Please save this now as a skill named `{}` with skill_manage{}, without asking me first.",
            view.skill,
            if taught_before { " (it may already exist from an earlier recording: update it)" } else { "" }
        ),
        "Write it so you can do the job yourself next time: the goal, what has to be true before starting, then \
         numbered steps in plain words that say what to look for on screen rather than where to click, so it still \
         works if windows move. Use keyboard shortcuts or commands where they are surer than clicks. Note any choice \
         that changes from one time to the next. Leave out anything private you can see in the pictures (names, \
         addresses, numbers, messages) unless the job needs it."
            .to_string(),
        "Then tell me in two or three lines what you saved and how to ask you for it.".to_string(),
    ]);
    lines.join("\n")
}

// ---------------------------------------------------------------------------
// The helper

async fn helper(args: &[&str], timeout: Duration) -> Result<Value, EngineError> {
    let python = crate::voice::hermes_python();
    let mut cmd = Command::new(&python);
    if python.starts_with(crate::voice::IMAGE_HERMES) {
        cmd.env("PYTHONPATH", crate::voice::IMAGE_HERMES);
    }
    cmd.arg(helper_bin())
        .args(args)
        .env("HERMES_HOME", crate::engine::hermes_home())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true);
    let out = tokio::time::timeout(timeout, cmd.output())
        .await
        .map_err(|_| EngineError::failed("That took too long."))?
        .map_err(|e| EngineError::failed(format!("Couldn’t start the recording helper ({e}).")))?;
    let text = String::from_utf8_lossy(&out.stdout);
    let value: Value = text
        .lines()
        .rev()
        .find_map(|l| serde_json::from_str(l).ok())
        .ok_or_else(|| EngineError::failed("The recording helper gave no answer."))?;
    if value.get("ok").and_then(Value::as_bool) != Some(true) {
        let e = value.get("error").and_then(Value::as_str).unwrap_or("Something went wrong.");
        if e == "local-missing" {
            return Err(EngineError::failed(
                "Speech-to-text on this PC isn’t installed yet, so what you said can’t be written down.",
            ));
        }
        return Err(EngineError::failed(e));
    }
    Ok(value)
}

// ---------------------------------------------------------------------------
// Commands

/// Start recording: this window steps aside until it stops.
#[tauri::command]
pub async fn recording_start() -> Result<String, EngineError> {
    let id = crate::link::shell_start_recording().await.ok_or_else(|| {
        EngineError::failed("Recording needs Wisp’s desktop add-on, which isn’t running.")
    })?;
    if id.is_empty() {
        return Err(EngineError::failed("A recording is already running. Stop it from the red button at the top."));
    }
    Ok(id)
}

/// {state, id, seconds, steps} from the extension, or idle without it.
#[tauri::command]
pub async fn recording_state() -> Value {
    crate::link::shell_recording_state()
        .await
        .and_then(|s| serde_json::from_str(&s).ok())
        .unwrap_or_else(|| serde_json::json!({"state": "idle", "id": ""}))
}

#[tauri::command]
pub async fn recording_stop() -> bool {
    crate::link::shell_stop_recording().await
}

/// Every recording, newest first.
#[tauri::command]
pub async fn list_recordings() -> Vec<Summary> {
    let Ok(entries) = std::fs::read_dir(recordings_dir()) else {
        return Vec::new();
    };
    let mut list: Vec<Summary> = entries
        .flatten()
        .filter(|e| e.file_name().to_string_lossy().starts_with("rec-"))
        .filter_map(|e| summary(&e.path()))
        .collect();
    list.sort_by(|a, b| b.started.cmp(&a.started).then(b.id.cmp(&a.id)));
    list
}

/// One recording, step by step. Makes its small pictures first.
#[tauri::command]
pub async fn get_recording(id: String) -> Result<RecordingView, EngineError> {
    let dir = folder(&id)?;
    let path = dir.to_string_lossy().into_owned();
    // Without Pillow the page still works, with the full screenshots.
    let _ = helper(&["thumbs", &path], Duration::from_secs(60)).await;
    view(&dir)
}

/// Write down what was said, on this PC. Can take a minute the first time
/// (the speech model downloads once).
#[tauri::command]
pub async fn transcribe_recording(id: String) -> Result<RecordingView, EngineError> {
    let dir = folder(&id)?;
    helper(&["transcribe", &dir.to_string_lossy()], Duration::from_secs(900)).await?;
    view(&dir)
}

#[tauri::command]
pub async fn rename_recording(id: String, name: String) -> Result<(), EngineError> {
    let dir = folder(&id)?;
    let mut notes = read_notes(&dir);
    notes.name = name.split_whitespace().collect::<Vec<_>>().join(" ").chars().take(80).collect();
    write_notes(&dir, &notes)
}

/// Leave a step out of what goes to Will, or put it back.
#[tauri::command]
pub async fn set_step_left_out(id: String, n: u32, left_out: bool) -> Result<(), EngineError> {
    let dir = folder(&id)?;
    let mut notes = read_notes(&dir);
    if left_out {
        notes.left_out.insert(n);
    } else {
        notes.left_out.remove(&n);
    }
    write_notes(&dir, &notes)
}

/// Delete a recording for good (D-4.07-3: they stay until the user does).
#[tauri::command]
pub async fn delete_recording(id: String) -> Result<(), EngineError> {
    let dir = folder(&id)?;
    std::fs::remove_dir_all(&dir).map_err(|e| EngineError::failed(format!("Couldn’t delete it ({e}).")))
}

#[derive(Serialize)]
pub struct Lesson {
    /// The chat's title.
    pub title: String,
    pub text: String,
    /// The pictures, in the order the message numbers them.
    pub images: Vec<String>,
    pub skill: String,
}

/// What goes to Will: the kept steps in words, and their pictures.
#[tauri::command]
pub async fn teach_recording(id: String) -> Result<Lesson, EngineError> {
    let dir = folder(&id)?;
    let v = view(&dir)?;
    let kept: Vec<&StepView> = v.steps.iter().filter(|s| !s.left_out).collect();
    if kept.is_empty() {
        return Err(EngineError::failed("Every step is left out, so there is nothing to teach."));
    }
    let with_shots: Vec<String> = kept.iter().filter(|s| s.shot.is_some()).map(|s| s.n.to_string()).collect();
    let mut images = Vec::new();
    let mut pictures = BTreeMap::new();
    if !with_shots.is_empty() {
        let out = helper(&["teach", &dir.to_string_lossy(), &with_shots.join(",")], Duration::from_secs(120)).await?;
        for item in out.get("images").and_then(Value::as_array).into_iter().flatten() {
            let (Some(n), Some(path)) = (item.get("n").and_then(Value::as_u64), item.get("path").and_then(Value::as_str))
            else {
                continue;
            };
            images.push(path.to_string());
            pictures.insert(n as u32, images.len());
        }
    }
    let name = if v.name.trim().is_empty() { "a recorded job".to_string() } else { v.name.trim().to_string() };
    Ok(Lesson { title: format!("Learn: {name}"), text: teach_text(&v, &pictures), images, skill: v.skill.clone() })
}

/// Remember that Will was taught this recording in that chat.
#[tauri::command]
pub async fn recording_taught(id: String, chat: String, skill: String) -> Result<(), EngineError> {
    let dir = folder(&id)?;
    let mut notes = read_notes(&dir);
    let at = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0);
    notes.taught.push(Taught { chat, skill, at });
    write_notes(&dir, &notes)
}

// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    fn step(json: &str) -> RawStep {
        serde_json::from_str(json).unwrap()
    }

    #[test]
    fn steps_in_plain_words() {
        let s = step(r#"{"n":1,"kind":"click","button":"left","app":"gedit","window":"*notes.txt - gedit","x":5,"y":5}"#);
        assert_eq!(describe(&s), "Clicked in gedit (notes.txt)");
        let s = step(r#"{"n":2,"kind":"click","button":"left","double":true,"app":"Files","window":"Files"}"#);
        assert_eq!(describe(&s), "Double-clicked in Files");
        let s = step(r#"{"n":3,"kind":"click","button":"left","app":"GNOME","window":"Top bar"}"#);
        assert_eq!(describe(&s), "Clicked in the top bar");
        let s = step(r#"{"n":4,"kind":"type","app":"Firefox","window":"Sign in","hidden":true}"#);
        assert_eq!(describe(&s), "Typed a password in Firefox (Sign in) (not recorded)");
        let s = step(r#"{"n":5,"kind":"type","app":"gedit","window":"Save As","box_now":"notes.txt"}"#);
        assert_eq!(describe(&s), "Changed a text box in gedit (Save As) to “notes.txt”");
        let s = step(r#"{"n":6,"kind":"keys","keys":"Down","times":3,"app":"GNOME","window":"Activities overview"}"#);
        assert_eq!(describe(&s), "Pressed Down ×3 in the Activities overview");
        let s = step(r#"{"n":7,"kind":"type","app":"GNOME","window":"Activities overview","text":"files\n"}"#);
        assert_eq!(describe(&s), "Typed “files” in the Activities overview");
    }

    #[test]
    fn slugs_fit_hermes_names() {
        assert_eq!(skill_slug("Send the weekly report!"), "send-the-weekly-report");
        assert_eq!(skill_slug("  Ölçek & más  "), "l-ek-m-s");
        assert_eq!(skill_slug("…"), "recorded-job");
        assert!(skill_slug(&"word ".repeat(40)).len() <= 48);
    }

    #[test]
    fn a_recording_from_check_page_to_lesson() {
        let root = std::env::temp_dir().join(format!("wisp-rec-test-{}", std::process::id()));
        let dir = root.join("rec-20261206-120000-abcd");
        std::fs::create_dir_all(dir.join("shots")).unwrap();
        std::fs::write(dir.join("shots/0001.png"), b"png").unwrap();
        std::fs::write(
            dir.join("recording.json"),
            r#"{"version":1,"id":"rec-20261206-120000-abcd","started":"2026-12-06T12:00:00Z","ended":"2026-12-06T12:01:00Z",
               "seconds":60,"screen":{"width":1000,"height":500},"mic":true,"voice":[{"file":"voice-1.wav","start":0,"end":60}],
               "steps":[{"n":1,"t":3.2,"kind":"click","button":"left","x":250,"y":100,"app":"Files","window":"Home","shot":"shots/0001.png"},
                        {"n":2,"t":5,"kind":"type","app":"Files","window":"Home","text":"secret plan"},
                        {"n":3,"t":9,"kind":"keys","keys":"Ctrl+S","app":"Files","window":"Home"}]}"#,
        )
        .unwrap();
        std::fs::write(dir.join("said.json"), r#"{"done":true,"steps":{"1":"open your home folder","end":"that's it"}}"#)
            .unwrap();
        let v = view(&dir).unwrap();
        assert!(v.transcribed && v.has_voice);
        assert_eq!(v.steps[0].mark, Some((0.25, 0.2)));
        assert_eq!(v.steps[0].at, "0:03");
        assert_eq!(v.steps[0].said.as_deref(), Some("open your home folder"));
        assert_eq!(v.skill, "recorded-job");

        // The user names it and leaves step 2 out.
        let mut notes = read_notes(&dir);
        notes.name = "Save the plan".into();
        notes.left_out.insert(2);
        write_notes(&dir, &notes).unwrap();
        let v = view(&dir).unwrap();
        assert!(v.steps[1].left_out);
        let text = teach_text(&v, &BTreeMap::from([(1, 1)]));
        assert!(text.contains("“Save the plan”"));
        assert!(text.contains("1. (0:03) Clicked in Files (Home) [picture 1]"));
        assert!(text.contains("   I said: “open your home folder”"));
        assert!(text.contains("2. (0:09) Pressed Ctrl+S in Files (Home)"));
        assert!(!text.contains("secret plan"), "a left-out step never goes to Will");
        assert!(text.contains("At the end I said: “that's it”"));
        assert!(text.contains("named `save-the-plan`"));

        let s = summary(&dir).unwrap();
        assert_eq!((s.steps, s.shots, s.name.as_str()), (2, 1, "Save the plan"));
        std::fs::remove_dir_all(&root).unwrap();
    }
}
