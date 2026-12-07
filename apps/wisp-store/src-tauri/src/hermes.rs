//! Runs Hermes Agent's own command line, `hermes ...`, for the parts of the
//! harness its API server does not cover yet: turning skills and plugins on
//! and off, and finding and adding new ones (Phase 4.03). Going through
//! Hermes's own commands keeps its safety scans, its catalog pins and its
//! config file rules in one place.

use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::time::Duration;

use serde_json::Value;
use tokio::process::Command;

use crate::error::StoreError as EngineError;

fn executable(p: &Path) -> bool {
    use std::os::unix::fs::PermissionsExt;
    std::fs::metadata(p).map(|m| m.is_file() && m.permissions().mode() & 0o111 != 0).unwrap_or(false)
}

/// Where `hermes` is: `$WISP_HERMES_BIN` (development builds only), then
/// `$PATH`, then the places Hermes's own installer and the Wisp image put it.
pub fn binary() -> Option<PathBuf> {
    // A release build never takes the override: Will could set it and point
    // Wisp at a program he wrote (SEC-06). Tests run as debug builds.
    if cfg!(debug_assertions) {
        if let Some(p) = std::env::var_os("WISP_HERMES_BIN") {
            return Some(PathBuf::from(p));
        }
    }
    if let Some(path) = std::env::var_os("PATH") {
        for dir in std::env::split_paths(&path) {
            let c = dir.join("hermes");
            if executable(&c) {
                return Some(c);
            }
        }
    }
    let home = std::env::var_os("HOME").map(PathBuf::from).unwrap_or_default();
    [
        home.join(".local/bin/hermes"),
        home.join(".hermes/hermes-agent/venv/bin/hermes"),
        PathBuf::from("/usr/bin/hermes"),
        PathBuf::from("/usr/local/bin/hermes"),
    ]
    .into_iter()
    .find(|c| executable(c))
}

pub struct Output {
    pub ok: bool,
    pub text: String,
}

/// Run `hermes <args>` without a terminal and give back what it printed.
pub async fn run(args: &[&str], timeout: Duration) -> Result<Output, EngineError> {
    let bin = binary().ok_or_else(|| EngineError::Unavailable("Will's engine (Hermes Agent) is not installed.".into()))?;
    let mut cmd = Command::new(bin);
    cmd.args(args)
        .env("NO_COLOR", "1")
        .env("TERM", "dumb")
        .env("COLUMNS", "200")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true);
    let out = tokio::time::timeout(timeout, cmd.output())
        .await
        .map_err(|_| EngineError::Failed("Will's engine took too long to answer.".into()))?
        .map_err(|e| EngineError::Failed(format!("Couldn't run Will's engine ({e}).")))?;
    let mut text = String::from_utf8_lossy(&out.stdout).to_string();
    let err = String::from_utf8_lossy(&out.stderr);
    if !err.trim().is_empty() {
        text.push('\n');
        text.push_str(&err);
    }
    Ok(Output { ok: out.status.success(), text: plain(&text) })
}

/// The text without terminal colour codes.
pub fn plain(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let mut chars = text.chars().peekable();
    while let Some(c) = chars.next() {
        if c == '\u{1b}' {
            if chars.peek() == Some(&'[') {
                chars.next();
                for n in chars.by_ref() {
                    if n.is_ascii_alphabetic() {
                        break;
                    }
                }
            }
            continue;
        }
        out.push(c);
    }
    out
}

/// The JSON a `--json` command printed, after any notices before it.
pub fn json(text: &str) -> Option<Value> {
    let start = text
        .lines()
        .scan(0usize, |at, line| {
            let here = *at;
            *at += line.len() + 1;
            Some((here, line))
        })
        .find(|(_, line)| line.starts_with('[') || line.starts_with('{'))
        .map(|(at, _)| at)?;
    let mut stream = serde_json::Deserializer::from_str(&text[start..]).into_iter::<Value>();
    stream.next()?.ok()
}

/// The last few lines that say something, for an error message.
pub fn gist(text: &str) -> String {
    let lines: Vec<&str> = text
        .lines()
        .map(str::trim)
        .filter(|l| !l.is_empty() && !l.chars().all(|c| "─━═-│┃|+ ".contains(c)))
        .collect();
    let tail = &lines[lines.len().saturating_sub(3)..];
    let joined = tail.join(" ");
    if joined.is_empty() {
        "Will's engine refused, without saying why.".into()
    } else {
        joined
    }
}
