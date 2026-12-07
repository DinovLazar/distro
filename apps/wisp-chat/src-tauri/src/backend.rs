//! Hermes's settings backend (Phase 4.04): `hermes serve`, the headless
//! server Hermes Agent's own desktop app talks to. It has what the
//! gateway's API server lacks: usage numbers, the phone-chat setups
//! (Telegram and WhatsApp by QR code, the rest by form), sign-ins and API
//! keys, the default model and MCP servers. Going through it keeps Hermes's
//! checks and file rules in one place, as `hermes.rs` does for skills.
//!
//! It is big (about 300 MB), so it is not always on: the app starts it the
//! first time a page needs it, on a free port on 127.0.0.1 with a fresh
//! random key, and stops it after ten quiet minutes or when the window that
//! started it closes (D-4.04-5). Only one can run per computer, and every
//! Wisp window is its own process (D-3.02-3), so the windows share it
//! (D-4.04-7): the one that starts it leaves its address and key in a
//! private file under $XDG_RUNTIME_DIR/wisp/, and the others use that.

use std::fs::{File, OpenOptions};
use std::io::Write;
use std::os::unix::fs::{DirBuilderExt, OpenOptionsExt, PermissionsExt};
use std::os::unix::io::AsRawFd;
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::OnceLock;
use std::time::{Duration, Instant, SystemTime};

use serde::{Deserialize, Serialize};
use serde_json::Value;
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::{Child, Command};
use tokio::sync::Mutex;

use crate::engine::{self, EngineError};

const HEADER: &str = "X-Hermes-Session-Token";
const IDLE: Duration = Duration::from_secs(10 * 60);
const START_TIMEOUT: Duration = Duration::from_secs(90);
/// How long a window waits while another one starts the backend.
const LOCK_WAIT: Duration = Duration::from_secs(START_TIMEOUT.as_secs() + 10);
/// How long a shared backend gets to show it is alive and takes its key.
const PROBE_TIMEOUT: Duration = Duration::from_secs(3);

/// The shared file and its lock, in $XDG_RUNTIME_DIR/wisp/ (D-4.04-7).
const SHARED_FILE: &str = "settings-backend.json";
const LOCK_FILE: &str = "settings-backend.lock";

const SLOW_START: &str = "Will's settings took too long to start.";
const DASHBOARD_OPEN: &str = "Hermes's own dashboard is open. Close it (`hermes dashboard --stop`) and try again.";
const IN_USE: &str = "Wisp is using Settings in another window. Try again in a moment.";
/// A saved change that needs an engine restart while Will is working: a
/// note, not a failure (CHB-07). The page puts what was done in front.
const WAITS: &str = "Will is busy, so the change starts working once Will finishes and restarts.";

struct Running {
    child: Child,
    pid: u32,
    port: u16,
    base: String,
    token: String,
    used: Instant,
}

/// The backend this window talks to.
enum Slot {
    /// Started by this window, which stops it once every window leaves it alone.
    Own(Running),
    /// Another Wisp window's, found in the shared file.
    Borrowed { pid: u32, base: String, token: String },
}

fn slot() -> &'static Mutex<Option<Slot>> {
    static SLOT: OnceLock<Mutex<Option<Slot>>> = OnceLock::new();
    SLOT.get_or_init(|| Mutex::new(None))
}

fn random_token() -> String {
    use std::io::Read;
    let mut bytes = [0u8; 32];
    if let Ok(mut f) = std::fs::File::open("/dev/urandom") {
        let _ = f.read_exact(&mut bytes);
    }
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

/// What the first lines of `hermes serve` say when it can't be ours. Only
/// one runs per computer; `is_wisp` tells whether the one already running
/// is another Wisp window's (CHB-03).
fn start_problem(line: &str, is_wisp: impl Fn(u32) -> bool) -> Option<String> {
    // "Hermes backend already running on this host: PID 774, port 9119."
    let (_, rest) = line.split_once("already running on this host")?;
    let pid = rest
        .split_once("PID ")
        .and_then(|(_, p)| p.split(|c: char| !c.is_ascii_digit()).next())
        .and_then(|p| p.parse::<u32>().ok());
    let text = if pid.is_some_and(is_wisp) { IN_USE } else { DASHBOARD_OPEN };
    Some(text.to_string())
}

/// Whether `pid` is a settings backend a Wisp window started: the one the
/// shared file names, or one whose parent is a Wisp window.
fn is_wisp_backend(pid: u32, shared: Option<u32>) -> bool {
    shared == Some(pid) || parent_of(pid).and_then(comm_of).is_some_and(|name| name == "wisp-chat")
}

fn parent_of(pid: u32) -> Option<u32> {
    let stat = std::fs::read_to_string(format!("/proc/{pid}/stat")).ok()?;
    // "pid (name) state ppid …": the name may hold spaces and brackets.
    let (_, rest) = stat.rsplit_once(')')?;
    rest.split_whitespace().nth(1)?.parse().ok()
}

fn comm_of(pid: u32) -> Option<String> {
    Some(std::fs::read_to_string(format!("/proc/{pid}/comm")).ok()?.trim_end().to_string())
}

/// Whether this process still runs.
fn alive(pid: u32) -> bool {
    match libc::pid_t::try_from(pid) {
        // SAFETY: signal 0 sends nothing; it only checks that the process is there.
        Ok(pid) if pid > 1 => unsafe { libc::kill(pid, 0) == 0 },
        _ => false,
    }
}

async fn start(is_wisp: impl Fn(u32) -> bool) -> Result<Running, EngineError> {
    let bin = crate::hermes::binary()
        .ok_or_else(|| EngineError::NotSetUp("Will's engine (Hermes Agent) is not installed.".into()))?;
    let token = random_token();
    let mut cmd = Command::new(bin);
    cmd.args(["serve", "--host", "127.0.0.1", "--port", "0"])
        .env("HERMES_DASHBOARD_SESSION_TOKEN", &token)
        .env("NO_COLOR", "1")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true);
    // Goes when the app goes, even if the app is killed.
    unsafe {
        cmd.pre_exec(|| {
            libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGTERM);
            Ok(())
        });
    }
    let mut child = cmd
        .spawn()
        .map_err(|e| EngineError::Failed(format!("Couldn't start Will's settings ({e}).")))?;
    let pid = child.id().unwrap_or(0);
    let stdout = child.stdout.take().expect("piped");
    let stderr = child.stderr.take().expect("piped");

    // Hermes prints "HERMES_BACKEND_READY port=<n>" once it listens.
    let (tx, mut rx) = tokio::sync::mpsc::unbounded_channel::<String>();
    for stream in [Box::new(stdout) as Box<dyn tokio::io::AsyncRead + Unpin + Send>, Box::new(stderr)] {
        let tx = tx.clone();
        tauri::async_runtime::spawn(async move {
            let mut lines = BufReader::new(stream).lines();
            // Keep reading after start-up too, so a full pipe never stalls it.
            while let Ok(Some(line)) = lines.next_line().await {
                let _ = tx.send(line);
            }
        });
    }
    drop(tx);

    let wait = async {
        let mut last = String::new();
        while let Some(line) = rx.recv().await {
            if let Some(port) = line.trim().strip_prefix("HERMES_BACKEND_READY port=") {
                if let Ok(port) = port.trim().parse::<u16>() {
                    return Ok(port);
                }
            }
            if let Some(problem) = start_problem(&line, &is_wisp) {
                return Err(EngineError::Failed(problem));
            }
            if !line.trim().is_empty() {
                last = line;
            }
        }
        Err(EngineError::Failed(format!(
            "Will's settings stopped while starting. {}",
            crate::hermes::plain(&last)
        )))
    };
    let port = match tokio::time::timeout(START_TIMEOUT, wait).await {
        Ok(Ok(port)) => port,
        Ok(Err(e)) => return Err(e),
        Err(_) => return Err(EngineError::Failed(SLOW_START.into())),
    };
    // Drain whatever it prints from now on.
    tauri::async_runtime::spawn(async move { while rx.recv().await.is_some() {} });
    Ok(Running { child, pid, port, base: format!("http://127.0.0.1:{port}"), token, used: Instant::now() })
}

// --- Sharing the backend between Wisp windows (D-4.04-7) ---------------------

/// What the window that started the backend leaves for the others.
#[derive(Debug, PartialEq, Serialize, Deserialize)]
struct Shared {
    pid: u32,
    port: u16,
    token: String,
}

/// $XDG_RUNTIME_DIR/wisp/, private to this user. None outside a login
/// session: each window then keeps its own backend, as before.
fn shared_dir() -> Option<PathBuf> {
    // A window pointed at another Hermes home (a test run, say) must never
    // change the real one's settings, so it keeps its own backend too.
    if std::env::var_os("HERMES_HOME").is_some() {
        return None;
    }
    let run = std::env::var_os("XDG_RUNTIME_DIR").filter(|d| !d.is_empty())?;
    let dir = PathBuf::from(run).join("wisp");
    private_dir(&dir).ok()?;
    Some(dir)
}

/// Make `dir` if needed, open to this user only.
fn private_dir(dir: &Path) -> std::io::Result<()> {
    std::fs::DirBuilder::new().recursive(true).mode(0o700).create(dir)?;
    let meta = std::fs::symlink_metadata(dir)?;
    if !meta.is_dir() {
        return Err(std::io::Error::other("not a folder"));
    }
    if meta.permissions().mode() & 0o077 != 0 {
        std::fs::set_permissions(dir, std::fs::Permissions::from_mode(0o700))?;
    }
    Ok(())
}

fn read_shared(dir: &Path) -> Option<Shared> {
    let text = std::fs::read_to_string(dir.join(SHARED_FILE)).ok()?;
    let s: Shared = serde_json::from_str(&text).ok()?;
    (s.pid > 1 && s.port > 0 && !s.token.is_empty()).then_some(s)
}

/// Written whole (a temp file, then a rename) and readable by this user only.
fn write_shared(dir: &Path, s: &Shared) -> std::io::Result<()> {
    let tmp = dir.join(format!("{SHARED_FILE}.{}.tmp", std::process::id()));
    let _ = std::fs::remove_file(&tmp);
    let body = serde_json::to_vec(s).map_err(std::io::Error::other)?;
    let saved = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&tmp)
        .and_then(|mut f| f.write_all(&body))
        .and_then(|_| std::fs::rename(&tmp, dir.join(SHARED_FILE)));
    if saved.is_err() {
        let _ = std::fs::remove_file(&tmp);
    }
    saved
}

/// Mark the shared backend as used now: its owner stops it only after every
/// window has left it alone for a while.
fn touch_shared(dir: &Path) {
    let file = OpenOptions::new().write(true).custom_flags(libc::O_NOFOLLOW).open(dir.join(SHARED_FILE));
    if let Ok(f) = file {
        let _ = f.set_modified(SystemTime::now());
    }
}

/// Whether the other windows have left the backend `pid` alone for IDLE too.
/// A file that names another backend, or none, says nothing about this one.
fn shared_quiet(dir: &Path, pid: u32) -> bool {
    if !read_shared(dir).is_some_and(|s| s.pid == pid) {
        return true;
    }
    std::fs::metadata(dir.join(SHARED_FILE))
        .and_then(|m| m.modified())
        .map(|t| t.elapsed().unwrap_or(Duration::ZERO) > IDLE)
        .unwrap_or(true)
}

/// The shared lock, if no other window holds it right now. Rust opens files
/// close-on-exec, so `hermes serve` never inherits it.
fn try_lock(dir: &Path) -> std::io::Result<Option<File>> {
    let f = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .mode(0o600)
        .custom_flags(libc::O_NOFOLLOW)
        .open(dir.join(LOCK_FILE))?;
    // SAFETY: a plain flock on a file descriptor we own; it is released
    // when the file closes.
    if unsafe { libc::flock(f.as_raw_fd(), libc::LOCK_EX | libc::LOCK_NB) } == 0 {
        return Ok(Some(f));
    }
    let e = std::io::Error::last_os_error();
    match e.raw_os_error() {
        Some(libc::EWOULDBLOCK | libc::EINTR) => Ok(None),
        _ => Err(e),
    }
}

/// Take the shared lock without blocking the app: try every 100 ms, and give
/// up once another window has had time to start the backend. None if the
/// lock file can't be used at all; this window then keeps its own backend.
async fn lock_shared(dir: &Path) -> Result<Option<File>, EngineError> {
    let deadline = Instant::now() + LOCK_WAIT;
    loop {
        match try_lock(dir) {
            Ok(Some(f)) => return Ok(Some(f)),
            Ok(None) if Instant::now() < deadline => tokio::time::sleep(Duration::from_millis(100)).await,
            Ok(None) => return Err(EngineError::Failed(SLOW_START.into())),
            Err(_) => return Ok(None),
        }
    }
}

/// Remove the shared file if it still names the backend `pid`. Skipped while
/// another window holds the lock: the file then names a stopped process,
/// which the next window checks for anyway.
fn forget_shared(dir: &Path, pid: u32) {
    if let Ok(Some(_lock)) = try_lock(dir) {
        if read_shared(dir).is_some_and(|s| s.pid == pid) {
            let _ = std::fs::remove_file(dir.join(SHARED_FILE));
        }
    }
}

/// Whether a backend answers at `base` and takes `token`.
async fn answers(base: &str, token: &str) -> bool {
    engine::client()
        .get(format!("{base}/api/config"))
        .header(HEADER, token)
        .timeout(PROBE_TIMEOUT)
        .send()
        .await
        .is_ok_and(|r| r.status().is_success())
}

/// Stop this window's backend once no window has used it for a while, and
/// tidy up after it if it stops by itself.
fn watch_idle(pid: u32) {
    tauri::async_runtime::spawn(async move {
        loop {
            tokio::time::sleep(Duration::from_secs(60)).await;
            let mut guard = slot().lock().await;
            let Some(Slot::Own(r)) = guard.as_mut() else { return };
            if r.pid != pid {
                // A newer backend has a watcher of its own.
                return;
            }
            let dir = shared_dir();
            let exited = !matches!(r.child.try_wait(), Ok(None));
            let quiet = r.used.elapsed() > IDLE && dir.as_deref().map_or(true, |d| shared_quiet(d, pid));
            if exited || quiet {
                let _ = r.child.start_kill();
                *guard = None;
                if let Some(dir) = dir {
                    forget_shared(&dir, pid);
                }
                return;
            }
        }
    });
}

/// The backend's address and key, and whether another window started it:
/// this window's own, another window's, or a new one.
async fn ensure() -> Result<(String, String, bool), EngineError> {
    let mut guard = slot().lock().await;
    let dir = shared_dir();
    // 1. This window's own, still running.
    if let Some(Slot::Own(r)) = guard.as_mut() {
        if matches!(r.child.try_wait(), Ok(None)) {
            r.used = Instant::now();
            if let Some(dir) = &dir {
                touch_shared(dir);
            }
            return Ok((r.base.clone(), r.token.clone(), false));
        }
    }
    // 2. Another window's, still running.
    if let Some(Slot::Borrowed { pid, base, token }) = guard.as_ref() {
        if alive(*pid) {
            if let Some(dir) = &dir {
                touch_shared(dir);
            }
            return Ok((base.clone(), token.clone(), true));
        }
    }
    *guard = None;

    // 3. One window at a time looks for, or starts, the shared backend.
    let mut held = None;
    if let Some(dir) = dir {
        if let Some(lock) = lock_shared(&dir).await? {
            held = Some((dir, lock));
        }
    }
    // 4. Another window's, if it is alive and takes its key.
    let found = held.as_ref().and_then(|(dir, _)| read_shared(dir));
    if let (Some((dir, _)), Some(s)) = (&held, &found) {
        let base = format!("http://127.0.0.1:{}", s.port);
        if alive(s.pid) && answers(&base, &s.token).await {
            touch_shared(dir);
            *guard = Some(Slot::Borrowed { pid: s.pid, base: base.clone(), token: s.token.clone() });
            return Ok((base, s.token.clone(), true));
        }
    }
    // 5. A new one, with its address and key left for the other windows.
    let named = found.map(|s| s.pid);
    let r = start(move |pid| is_wisp_backend(pid, named)).await?;
    if let Some((dir, _)) = &held {
        let _ = write_shared(dir, &Shared { pid: r.pid, port: r.port, token: r.token.clone() });
    }
    watch_idle(r.pid);
    let out = (r.base.clone(), r.token.clone(), false);
    *guard = Some(Slot::Own(r));
    // 6. The lock goes with `held`.
    Ok(out)
}

/// Let go of a borrowed backend that has gone away, unless another call
/// has moved on already.
async fn forget(base: &str) {
    let mut guard = slot().lock().await;
    if matches!(guard.as_ref(), Some(Slot::Borrowed { base: b, .. }) if b == base) {
        *guard = None;
    }
}

/// Hermes's refusal, as a sentence: FastAPI puts it in `detail`.
fn refusal(status: reqwest::StatusCode, body: &Value) -> EngineError {
    let detail = match body.get("detail") {
        Some(Value::String(s)) => s.clone(),
        Some(Value::Array(items)) => items
            .iter()
            .filter_map(|i| i.get("msg").and_then(Value::as_str))
            .collect::<Vec<_>>()
            .join(" "),
        _ => body.get("error").and_then(Value::as_str).unwrap_or("").to_string(),
    };
    EngineError::Failed(if detail.trim().is_empty() {
        format!("Will's settings answered {status}.")
    } else {
        detail
    })
}

/// Call the backend. `timeout` covers slow steps (a sign-in, a QR setup).
pub async fn call(
    method: reqwest::Method,
    path: &str,
    body: Option<Value>,
    timeout: Duration,
) -> Result<Value, EngineError> {
    let mut retried = false;
    loop {
        let (base, token, borrowed) = ensure().await?;
        let mut req = engine::client()
            .request(method.clone(), format!("{base}{path}"))
            .header(HEADER, token)
            .timeout(timeout);
        if let Some(body) = &body {
            req = req.json(body);
        }
        let res = match req.send().await {
            Ok(res) => res,
            // Never reached the backend: the window that started it has
            // closed, and it went too. Find or start another, once. Any
            // other failure may have reached it, so a change is never sent
            // twice.
            Err(e) if borrowed && e.is_connect() && !retried => {
                retried = true;
                forget(&base).await;
                continue;
            }
            Err(e) => return Err(EngineError::Offline(format!("Will's settings are not answering ({e})."))),
        };
        let status = res.status();
        let answer: Value = res.json().await.unwrap_or(Value::Null);
        return if status.is_success() { Ok(answer) } else { Err(refusal(status, &answer)) };
    }
}

pub async fn get(path: &str) -> Result<Value, EngineError> {
    call(reqwest::Method::GET, path, None, Duration::from_secs(60)).await
}

pub async fn send(method: reqwest::Method, path: &str, body: Value) -> Result<Value, EngineError> {
    call(method, path, Some(body), Duration::from_secs(120)).await
}

/// Engine restarts this window started, or saw Hermes start: a change
/// waiting for Will stops waiting once one has happened (CHB-07).
static RESTARTS: AtomicU64 = AtomicU64::new(0);

/// Restart Will's engine so it picks up a change it could not take live
/// (a new phone app, say). Wisp runs the engine as `wisp-engine.service`.
pub async fn restart_engine() -> Result<(), EngineError> {
    // After a crash loop the unit's start limit (BLD-16) refuses a restart
    // until its failed state is cleared. Not failed is fine too.
    let _ = Command::new("systemctl")
        .args(["--user", "reset-failed", "wisp-engine.service"])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status()
        .await;
    let out = Command::new("systemctl")
        .args(["--user", "restart", "--no-block", "wisp-engine.service"])
        .stdin(Stdio::null())
        .output()
        .await
        .map_err(|e| EngineError::Failed(format!("Couldn't restart Will's engine ({e}).")))?;
    if out.status.success() {
        RESTARTS.fetch_add(1, Ordering::SeqCst);
        Ok(())
    } else {
        Err(EngineError::Failed(format!(
            "Couldn't restart Will's engine: {}",
            String::from_utf8_lossy(&out.stderr).trim()
        )))
    }
}

/// Whether the dots' States answer ([{session, state}]) shows Will working
/// or waiting for you in any chat.
fn busy_in(states: &str) -> bool {
    serde_json::from_str::<Vec<Value>>(states)
        .unwrap_or_default()
        .iter()
        .any(|c| matches!(c.get("state").and_then(Value::as_str), Some("working" | "needs-you")))
}

/// Whether the engine's /health/detailed answer counts live work. Hermes
/// counts every chat (phone and terminal ones too), cron job and helper
/// there; no count at all counts as busy, to be safe.
fn counts_work(health: &Value) -> bool {
    health.get("active_agents").and_then(Value::as_u64) != Some(0)
}

/// Whether Hermes itself has work a restart would cut off: the same count
/// its own restart refusal (`restart_busy`) goes by, so a phone chat or a
/// cron job without a dot counts too (CHB-07). An engine that isn't
/// running, or isn't set up, has nothing to cut off.
async fn engine_busy() -> bool {
    let Ok(cfg) = engine::config() else { return false };
    match engine::get_json(&cfg, "/health/detailed").await {
        Ok(health) => counts_work(&health),
        Err(EngineError::Offline(_)) => false,
        Err(_) => true,
    }
}

/// Whether Will is free: no dot shows him working or waiting for you, and
/// Hermes counts no live work. Without the shell extension the dots know
/// nothing, so Hermes's count decides.
async fn will_free() -> bool {
    !busy_in(&crate::link::shell_states().await) && !engine_busy().await
}

/// The restart count the waiting change needs, and whether a watcher runs.
/// One lock, so a change that comes in as the watcher stops is never lost.
static WAITING: std::sync::Mutex<(u64, bool)> = std::sync::Mutex::new((0, false));

/// Restart Will's engine once he is free: look every 15 seconds, and give
/// up after four hours. Stops early once any restart has happened since
/// the change was saved, so it never restarts twice for one change.
pub fn restart_later() {
    {
        let mut w = WAITING.lock().unwrap_or_else(|e| e.into_inner());
        w.0 = w.0.max(RESTARTS.load(Ordering::SeqCst) + 1);
        if w.1 {
            return;
        }
        w.1 = true;
    }
    tauri::async_runtime::spawn(async {
        let since = Instant::now();
        loop {
            tokio::time::sleep(Duration::from_secs(15)).await;
            {
                let mut w = WAITING.lock().unwrap_or_else(|e| e.into_inner());
                if RESTARTS.load(Ordering::SeqCst) >= w.0 || since.elapsed() > Duration::from_secs(4 * 60 * 60) {
                    w.1 = false;
                    return;
                }
            }
            if will_free().await {
                // One try: a restart that fails leaves the change for the
                // engine's next start.
                if restart_engine().await.is_err() {
                    WAITING.lock().unwrap_or_else(|e| e.into_inner()).1 = false;
                    return;
                }
            }
        }
    });
}

/// Restart Will's engine now if he is free, or once he is: a restart in the
/// middle of a task would cut it off (CHB-07). Some(note) when it waits.
pub async fn restart_when_free() -> Result<Option<String>, EngineError> {
    if !will_free().await {
        restart_later();
        return Ok(Some(WAITS.into()));
    }
    restart_engine().await?;
    Ok(None)
}

/// After a change Hermes answered with its own restart report: restart the
/// engine ourselves if Hermes did not start one, once Will is free.
pub async fn settle_restart(answer: &Value) -> Result<Option<String>, EngineError> {
    let started = answer.get("restart_started").and_then(Value::as_bool).unwrap_or(false);
    let busy = answer.get("restart_busy").and_then(Value::as_bool).unwrap_or(false);
    if started {
        // Hermes's own restart picks up everything saved so far too.
        RESTARTS.fetch_add(1, Ordering::SeqCst);
        return Ok(None);
    }
    if busy {
        // Hermes refused because of live work. Its own unforced restart
        // can't be asked for again (POST /api/gateway/restart always
        // interrupts), so wait until its count, and the dots, show none.
        restart_later();
        return Ok(Some(WAITS.into()));
    }
    restart_when_free().await
}

/// A QR code for `text`, as an SVG the page can show.
pub fn qr_svg(text: &str) -> Option<String> {
    use qrcode::render::svg;
    let code = qrcode::QrCode::new(text.as_bytes()).ok()?;
    Some(
        code.render::<svg::Color>()
            .min_dimensions(200, 200)
            .quiet_zone(true)
            .dark_color(svg::Color("#111214"))
            .light_color(svg::Color("#ffffff"))
            .build(),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A fresh private folder under the system temp folder, never the real
    /// runtime folder.
    fn test_dir(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!("wisp-backend-test-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&dir);
        private_dir(&dir).unwrap();
        dir
    }

    #[test]
    fn tells_another_wisp_window_from_a_dashboard() {
        let line = "Hermes backend already running on this host: PID 774, port 9119.";
        assert_eq!(start_problem(line, |pid| pid == 774).as_deref(), Some(IN_USE));
        assert_eq!(start_problem(line, |_| false).as_deref(), Some(DASHBOARD_OPEN));
        assert_eq!(start_problem("Hermes backend already running on this host.", |_| true).as_deref(), Some(DASHBOARD_OPEN));
        assert!(start_problem("Hermes backend listening on 127.0.0.1:9119", |_| true).is_none());
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn knows_a_wisp_backend() {
        let me = std::process::id();
        // SAFETY: getppid only reads this process's parent id.
        assert_eq!(parent_of(me), Some(unsafe { libc::getppid() } as u32));
        assert!(is_wisp_backend(me, Some(me)), "the one the shared file names");
        assert!(!is_wisp_backend(me, None), "a test run's parent is not a Wisp window");
    }

    #[test]
    fn shares_the_backend_in_a_private_file() {
        let dir = test_dir("share");
        let s = Shared { pid: 4242, port: 43117, token: "abc123".into() };
        write_shared(&dir, &s).unwrap();
        assert_eq!(read_shared(&dir), Some(s));
        fn mode(p: &Path) -> u32 {
            std::fs::metadata(p).unwrap().permissions().mode() & 0o777
        }
        assert_eq!(mode(&dir.join(SHARED_FILE)), 0o600);
        assert_eq!(mode(&dir), 0o700);
        assert_eq!(std::fs::read_dir(&dir).unwrap().count(), 1, "no temp file left behind");

        // Quiet only once the file is older than IDLE, and only for its backend.
        let old = SystemTime::now() - IDLE - Duration::from_secs(60);
        File::options().write(true).open(dir.join(SHARED_FILE)).unwrap().set_modified(old).unwrap();
        assert!(shared_quiet(&dir, 4242));
        touch_shared(&dir);
        assert!(!shared_quiet(&dir, 4242));
        assert!(shared_quiet(&dir, 999), "a file about another backend says nothing");

        // Removed only while it still names that backend.
        forget_shared(&dir, 999);
        assert!(read_shared(&dir).is_some());
        forget_shared(&dir, 4242);
        assert!(read_shared(&dir).is_none());
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn a_missing_or_broken_file_shares_nothing() {
        let dir = test_dir("broken");
        assert_eq!(read_shared(&dir), None);
        for text in ["", "not json", "[]", r#"{"pid": 4242}"#, r#"{"pid": 0, "port": 9119, "token": "x"}"#, r#"{"pid": 4242, "port": 9119, "token": ""}"#] {
            std::fs::write(dir.join(SHARED_FILE), text).unwrap();
            assert_eq!(read_shared(&dir), None, "{text}");
        }
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn one_window_holds_the_lock_at_a_time() {
        let dir = test_dir("lock");
        let first = try_lock(&dir).unwrap();
        assert!(first.is_some());
        assert!(try_lock(&dir).unwrap().is_none());
        drop(first);
        assert!(try_lock(&dir).unwrap().is_some());
        std::fs::remove_dir_all(&dir).unwrap();
    }

    #[test]
    fn reads_the_dots() {
        assert!(!busy_in("[]"));
        assert!(!busy_in(""));
        assert!(!busy_in(r#"[{"session": "a", "state": "ready"}, {"session": "b", "state": "seen"}]"#));
        assert!(busy_in(r#"[{"session": "a", "state": "seen"}, {"session": "b", "state": "working"}]"#));
        assert!(busy_in(r#"[{"session": "a", "state": "needs-you"}]"#));
    }

    #[test]
    fn reads_hermess_own_count() {
        assert!(!counts_work(&serde_json::json!({"active_agents": 0, "gateway_busy": false})));
        assert!(counts_work(&serde_json::json!({"active_agents": 2, "gateway_busy": true})));
        // An engine that doesn't count (404 reads as null) is taken as busy.
        assert!(counts_work(&Value::Null));
        assert!(counts_work(&serde_json::json!({"status": "ok"})));
    }

    #[test]
    fn reads_fastapi_refusals() {
        let e = refusal(reqwest::StatusCode::BAD_REQUEST, &serde_json::json!({"detail": "Add at least one allowed Telegram user ID."}));
        assert!(matches!(e, EngineError::Failed(m) if m.starts_with("Add at least")));
        let e = refusal(
            reqwest::StatusCode::UNPROCESSABLE_ENTITY,
            &serde_json::json!({"detail": [{"msg": "Field required"}, {"msg": "Too short"}]}),
        );
        assert!(matches!(e, EngineError::Failed(m) if m == "Field required Too short"));
    }

    #[test]
    fn makes_a_qr_svg() {
        let svg = qr_svg("https://t.me/example_bot?start=abc").unwrap();
        assert!(svg.contains("<svg") && svg.contains("#111214"));
    }
}
