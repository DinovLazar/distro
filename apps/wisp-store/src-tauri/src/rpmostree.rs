//! Distro packages on image-based Fedora (Wisp, Silverblue, Bluefin), where
//! PackageKit can't install: rpm-ostree's D-Bus API layers the package onto
//! the system image (D-5.01-6). It shows after a restart (D-5.01-4), so the
//! app's page says so before Download. rpm-ostree asks for a password
//! through the desktop's own prompt.

use std::collections::HashMap;

use futures_util::StreamExt;
use zbus::zvariant::{OwnedObjectPath, OwnedValue, Value};
use zbus::{Connection, Proxy};

use crate::error::{Result, StoreError};
use crate::model::{Done, Progress};

const DEST: &str = "org.projectatomic.rpmostree1";
const SYSROOT: &str = "/org/projectatomic/rpmostree1/Sysroot";
const IFACE: &str = "org.projectatomic.rpmostree1";

async fn os(conn: &Connection) -> Result<Proxy<'static>> {
    let sysroot = Proxy::new(conn, DEST, SYSROOT, format!("{IFACE}.Sysroot")).await?;
    match sysroot.get_property::<OwnedObjectPath>("Booted").await {
        Ok(booted) => Ok(Proxy::new(conn, DEST, booted, format!("{IFACE}.OS")).await?),
        Err(e) => Err(StoreError::Unavailable(not_working(&e.to_string()).await)),
    }
}

/// What to say when rpm-ostree's service won't start (the 13 Dec VM test:
/// "startup job failed"): in words first, then the service's own last
/// lines, so the cause shows on screen. Reading them needs no password; on
/// a PC that keeps the system log from users they are left out.
async fn not_working(error: &str) -> String {
    let mut text = String::from(
        "Apps from Fedora can't be added right now: the system's package service \
         (rpm-ostree) didn't start. Send to agent can still try, or try again after \
         a restart.",
    );
    let why = tokio::time::timeout(
        std::time::Duration::from_secs(3),
        crate::proc::output("journalctl", &["-b", "-u", "rpm-ostreed.service", "-n", "3", "-o", "cat", "--no-pager"]),
    )
    .await;
    let lines = match why {
        Ok(Ok(done)) if done.ok => done
            .text
            .lines()
            .map(str::trim)
            .filter(|l| !l.is_empty() && !l.starts_with("--") && !l.starts_with("Hint:"))
            .filter(|l| !l.contains("insufficient permissions"))
            .collect::<Vec<_>>()
            .join(" "),
        _ => String::new(),
    };
    if lines.is_empty() {
        text.push_str(&format!(" ({error})"));
    } else {
        let lines: String = lines.chars().take(400).collect();
        text.push_str(&format!(" The service said: {lines}"));
    }
    text
}

fn strings(deployment: &HashMap<String, OwnedValue>, key: &str) -> Vec<String> {
    deployment
        .get(key)
        .and_then(|v| Vec::<String>::try_from(v.try_clone().ok()?).ok())
        .unwrap_or_default()
}

/// Packages layered on the running system, and on the next boot.
pub async fn layered() -> Result<(Vec<String>, Vec<String>)> {
    let conn = Connection::system().await?;
    let os = os(&conn).await?;
    let booted: HashMap<String, OwnedValue> = os.get_property("BootedDeployment").await?;
    let next: HashMap<String, OwnedValue> = os.get_property("DefaultDeployment").await.unwrap_or_default();
    Ok((strings(&booted, "requested-packages"), strings(&next, "requested-packages")))
}

/// (installed now, waiting for a restart)
pub async fn state(name: &str) -> (bool, bool) {
    match layered().await {
        Ok((now, next)) => {
            let n = now.iter().any(|p| p == name);
            let x = next.iter().any(|p| p == name);
            (n || x, x && !n)
        }
        Err(_) => (false, false),
    }
}

async fn change(add: Vec<String>, remove: Vec<String>, mut on: impl FnMut(Progress)) -> Result<Done> {
    let conn = Connection::system().await?;
    let sysroot = Proxy::new(&conn, DEST, SYSROOT, format!("{IFACE}.Sysroot")).await?;
    let mut client: HashMap<&str, Value> = HashMap::new();
    client.insert("id", Value::from("wisp-store"));
    let _ = sysroot.call_method("RegisterClient", &(client,)).await;
    let os = os(&conn).await?;

    let mut modifiers: HashMap<&str, Value> = HashMap::new();
    if !add.is_empty() {
        modifiers.insert("install-packages", Value::from(add));
    }
    if !remove.is_empty() {
        modifiers.insert("uninstall-packages", Value::from(remove));
    }
    let mut options: HashMap<&str, Value> = HashMap::new();
    options.insert("reboot", Value::from(false));
    // Only the layered packages change; the system image itself stays.
    options.insert("no-pull-base", Value::from(true));

    on(Progress { percent: None, text: "Asking the system".into() });
    let address: String = os.call("UpdateDeployment", &(modifiers, options)).await?;
    let result = follow(&address, on).await;
    let mut empty: HashMap<&str, Value> = HashMap::new();
    empty.insert("id", Value::from("wisp-store"));
    let _ = sysroot.call_method("UnregisterClient", &(empty,)).await;
    result
}

/// Follow one rpm-ostree transaction on its own private connection.
async fn follow(address: &str, mut on: impl FnMut(Progress)) -> Result<Done> {
    let p2p = zbus::connection::Builder::address(address)?.p2p().build().await?;
    let mut stream = zbus::MessageStream::from(&p2p);
    let started: bool = p2p
        .call_method(None::<&str>, "/", Some(format!("{IFACE}.Transaction").as_str()), "Start", &())
        .await?
        .body()
        .deserialize()
        .unwrap_or(false);
    if !started {
        return Err(StoreError::Failed("Another system change is running. Try again when it has finished.".into()));
    }
    while let Some(Ok(msg)) = stream.next().await {
        let header = msg.header();
        let Some(member) = header.member() else { continue };
        match member.as_str() {
            "PercentProgress" => {
                if let Ok((text, pct)) = msg.body().deserialize::<(String, u32)>() {
                    on(Progress { percent: Some(pct.min(100) as u8), text });
                }
            }
            "TaskBegin" | "Message" => {
                if let Ok(text) = msg.body().deserialize::<String>() {
                    on(Progress { percent: None, text: text.lines().next().unwrap_or("").to_string() });
                }
            }
            "Finished" => {
                let (ok, error) = msg.body().deserialize::<(bool, String)>().unwrap_or((false, String::new()));
                if ok {
                    return Ok(Done { restart: true, relogin: false, message: "Restart the computer to finish.".into() });
                }
                let low = error.to_lowercase();
                return Err(if low.contains("not authorized") || low.contains("authoriz") {
                    StoreError::Cancelled("You said no to the password prompt, so nothing changed.".into())
                } else {
                    StoreError::Failed(error.lines().next().unwrap_or("rpm-ostree couldn't finish.").to_string())
                });
            }
            _ => {}
        }
    }
    Err(StoreError::Failed("rpm-ostree stopped answering.".into()))
}

pub async fn install(name: &str, on: impl FnMut(Progress)) -> Result<Done> {
    change(vec![name.to_string()], Vec::new(), on).await
}

pub async fn remove(name: &str, on: impl FnMut(Progress)) -> Result<Done> {
    change(Vec::new(), vec![name.to_string()], on).await
}
