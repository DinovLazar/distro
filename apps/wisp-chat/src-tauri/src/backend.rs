//! Hermes's settings backend (Phase 4.04): `hermes serve`, the headless
//! server Hermes Agent's own desktop app talks to. It has what the
//! gateway's API server lacks: usage numbers, the phone-chat setups
//! (Telegram and WhatsApp by QR code, the rest by form), sign-ins and API
//! keys, the default model and MCP servers. Going through it keeps Hermes's
//! checks and file rules in one place, as `hermes.rs` does for skills.
//!
//! It is big (about 300 MB), so it is not always on: the app starts it the
//! first time a page needs it, on a free port on 127.0.0.1 with a fresh
//! random key that only this process knows, and stops it after ten quiet
//! minutes or when the app closes (D-4.04-5).

use std::process::Stdio;
use std::sync::OnceLock;
use std::time::{Duration, Instant};

use serde_json::Value;
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::{Child, Command};
use tokio::sync::Mutex;

use crate::engine::{self, EngineError};

const HEADER: &str = "X-Hermes-Session-Token";
const IDLE: Duration = Duration::from_secs(10 * 60);
const START_TIMEOUT: Duration = Duration::from_secs(90);

struct Running {
    child: Child,
    base: String,
    token: String,
    used: Instant,
}

fn slot() -> &'static Mutex<Option<Running>> {
    static SLOT: OnceLock<Mutex<Option<Running>>> = OnceLock::new();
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

/// What the first lines of `hermes serve` say when it can't be ours.
fn start_problem(line: &str) -> Option<String> {
    if line.contains("already running on this host") {
        return Some(
            "Hermes's own dashboard is open. Close it (`hermes dashboard --stop`) and try again.".into(),
        );
    }
    None
}

async fn start() -> Result<Running, EngineError> {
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
            if let Some(problem) = start_problem(&line) {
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
        Err(_) => return Err(EngineError::Failed("Will's settings took too long to start.".into())),
    };
    // Drain whatever it prints from now on.
    tauri::async_runtime::spawn(async move { while rx.recv().await.is_some() {} });
    watch_idle();
    Ok(Running { child, base: format!("http://127.0.0.1:{port}"), token, used: Instant::now() })
}

/// Stop the backend once nobody has used it for a while.
fn watch_idle() {
    tauri::async_runtime::spawn(async {
        loop {
            tokio::time::sleep(Duration::from_secs(60)).await;
            let mut guard = slot().lock().await;
            match guard.as_mut() {
                None => return,
                Some(r) if r.used.elapsed() > IDLE => {
                    let _ = r.child.start_kill();
                    *guard = None;
                    return;
                }
                Some(_) => {}
            }
        }
    });
}

/// The backend's address and key, starting it if needed.
async fn ensure() -> Result<(String, String), EngineError> {
    let mut guard = slot().lock().await;
    if let Some(r) = guard.as_mut() {
        if matches!(r.child.try_wait(), Ok(None)) {
            r.used = Instant::now();
            return Ok((r.base.clone(), r.token.clone()));
        }
        *guard = None;
    }
    let r = start().await?;
    let out = (r.base.clone(), r.token.clone());
    *guard = Some(r);
    Ok(out)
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
    let (base, token) = ensure().await?;
    let mut req = engine::client()
        .request(method, format!("{base}{path}"))
        .header(HEADER, token)
        .timeout(timeout);
    if let Some(body) = body {
        req = req.json(&body);
    }
    let res = req
        .send()
        .await
        .map_err(|e| EngineError::Offline(format!("Will's settings are not answering ({e}).")))?;
    let status = res.status();
    let body: Value = res.json().await.unwrap_or(Value::Null);
    if status.is_success() {
        Ok(body)
    } else {
        Err(refusal(status, &body))
    }
}

pub async fn get(path: &str) -> Result<Value, EngineError> {
    call(reqwest::Method::GET, path, None, Duration::from_secs(60)).await
}

pub async fn send(method: reqwest::Method, path: &str, body: Value) -> Result<Value, EngineError> {
    call(method, path, Some(body), Duration::from_secs(120)).await
}

/// Restart Will's engine so it picks up a change it could not take live
/// (a new phone app, say). Wisp runs the engine as `wisp-engine.service`.
pub async fn restart_engine() -> Result<(), EngineError> {
    let out = Command::new("systemctl")
        .args(["--user", "restart", "--no-block", "wisp-engine.service"])
        .stdin(Stdio::null())
        .output()
        .await
        .map_err(|e| EngineError::Failed(format!("Couldn't restart Will's engine ({e}).")))?;
    if out.status.success() {
        Ok(())
    } else {
        Err(EngineError::Failed(format!(
            "Couldn't restart Will's engine: {}",
            String::from_utf8_lossy(&out.stderr).trim()
        )))
    }
}

/// After a change Hermes answered with its own restart report: restart the
/// engine ourselves if Hermes did not start one and no chat is busy.
pub async fn settle_restart(answer: &Value) -> Result<(), EngineError> {
    let started = answer.get("restart_started").and_then(Value::as_bool).unwrap_or(false);
    let busy = answer.get("restart_busy").and_then(Value::as_bool).unwrap_or(false);
    if started {
        return Ok(());
    }
    if busy {
        return Err(EngineError::Failed(
            "Saved. Will is busy in a chat, so the change starts working after it finishes and Will restarts.".into(),
        ));
    }
    restart_engine().await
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

    #[test]
    fn spots_a_dashboard_already_open() {
        assert!(start_problem("Hermes backend already running on this host: PID 774, port 9119.").is_some());
        assert!(start_problem("Hermes backend listening on 127.0.0.1:9119").is_none());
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
