//! Running a program and following what it prints, for the package tools
//! that have no better way to report progress (Flatpak, Hermes).

use std::process::Stdio;

use tokio::io::AsyncReadExt;
use tokio::process::Command;

use crate::error::{Result, StoreError};
use crate::model::Progress;

pub struct Finished {
    pub ok: bool,
    pub text: String,
}

/// The last percentage in a piece of output ("…  45%"), if any.
pub fn percent(chunk: &str) -> Option<u8> {
    let bytes = chunk.as_bytes();
    let mut found = None;
    for (i, b) in bytes.iter().enumerate() {
        if *b != b'%' {
            continue;
        }
        let digits: String = chunk[..i].chars().rev().take_while(|c| c.is_ascii_digit()).collect();
        if digits.is_empty() || digits.len() > 3 {
            continue;
        }
        let n: u32 = digits.chars().rev().collect::<String>().parse().unwrap_or(0);
        if n <= 100 {
            found = Some(n as u8);
        }
    }
    found
}

/// Run `program args`, call `on_progress` for each line or progress-bar
/// redraw, and give back everything it printed.
pub async fn run(program: &str, args: &[String], mut on_progress: impl FnMut(Progress)) -> Result<Finished> {
    let mut child = Command::new(program)
        .args(args)
        .env("LC_ALL", "C.UTF-8")
        .env("NO_COLOR", "1")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()
        .map_err(|e| StoreError::Unavailable(format!("Couldn't run {program} ({e}).")))?;
    let mut out = child.stdout.take().expect("piped");
    let mut err = child.stderr.take().expect("piped");
    let mut text = String::new();
    let (mut a, mut b) = ([0u8; 4096], [0u8; 4096]);
    let (mut out_open, mut err_open) = (true, true);
    while out_open || err_open {
        let chunk = tokio::select! {
            n = out.read(&mut a), if out_open => match n { Ok(0) | Err(_) => { out_open = false; continue } Ok(n) => String::from_utf8_lossy(&a[..n]).to_string() },
            n = err.read(&mut b), if err_open => match n { Ok(0) | Err(_) => { err_open = false; continue } Ok(n) => String::from_utf8_lossy(&b[..n]).to_string() },
        };
        text.push_str(&chunk);
        for piece in chunk.split(['\r', '\n']) {
            let line = crate::hermes::plain(piece).trim().to_string();
            if line.is_empty() {
                continue;
            }
            on_progress(Progress { percent: percent(&line), text: line });
        }
    }
    let status = child.wait().await.map_err(StoreError::failed)?;
    Ok(Finished { ok: status.success(), text: crate::hermes::plain(&text) })
}

/// Run and only keep the output.
pub async fn output(program: &str, args: &[&str]) -> Result<Finished> {
    let out = Command::new(program)
        .args(args)
        .env("LC_ALL", "C.UTF-8")
        .stdin(Stdio::null())
        .kill_on_drop(true)
        .output()
        .await
        .map_err(|e| StoreError::Unavailable(format!("Couldn't run {program} ({e}).")))?;
    let mut text = String::from_utf8_lossy(&out.stdout).to_string();
    let err = String::from_utf8_lossy(&out.stderr);
    if !out.status.success() && !err.trim().is_empty() {
        text.push('\n');
        text.push_str(&err);
    }
    Ok(Finished { ok: out.status.success(), text })
}

#[cfg(test)]
mod tests {
    use super::percent;
    #[test]
    fn percentages() {
        assert_eq!(percent("Installing 1/2… ████▍  45%  3.1 MB/s"), Some(45));
        assert_eq!(percent("100%"), Some(100));
        assert_eq!(percent("no number %"), None);
        assert_eq!(percent("Downloading 12% then 30%"), Some(30));
        assert_eq!(percent("1234%"), None);
    }
}

/// Serialize changes even when separate pages issue commands concurrently.
pub async fn mutation_guard() -> tokio::sync::MutexGuard<'static, ()> {
    static MUTATION: tokio::sync::Mutex<()> = tokio::sync::Mutex::const_new(());
    MUTATION.lock().await
}
