//! Phase 4.04 against a real Hermes Agent (not run by default):
//!
//! ```sh
//! WISP_LIVE_HERMES=1 HERMES_HOME=<a test home with a running gateway> \
//!   WISP_HERMES_BIN=<hermes> cargo test --lib live_hermes -- --ignored --nocapture
//! ```
//!
//! It starts `hermes serve` the way the app does, then calls every Usage,
//! Activity, Phone chat and Settings command and prints what came back.
//! It changes the test home's settings, so never point it at a real one.

use crate::{activity, phone, settings, usage};

fn show<T: serde::Serialize>(name: &str, v: &T) {
    println!("== {name}\n{}", serde_json::to_string(v).unwrap());
}

#[test]
#[ignore]
fn live_hermes() {
    if std::env::var("WISP_LIVE_HERMES").is_err() {
        return;
    }
    tauri::async_runtime::block_on(async {
        show("usage", &usage::usage(7).await.unwrap());
        show("plan_limits", &usage::plan_limits().await.unwrap());
        show("activity", &activity::activity().await.unwrap());
        show("phone_apps", &phone::phone_apps().await.unwrap());
        phone::phone_save("discord".into(), [("DISCORD_BOT_TOKEN".to_string(), "MTEz.fake.token".to_string()), ("DISCORD_ALLOWED_USERS".to_string(), "284102345871466496".to_string())].into())
            .await
            .map_err(|e| println!("phone_save: {e:?}"))
            .ok();
        show("phone_apps after save", &phone::phone_apps().await.unwrap());
        phone::phone_forget("discord".into()).await.unwrap();
        show("providers", &settings::providers().await.unwrap());
        show("save_key", &settings::save_key("openrouter".into(), "sk-or-v1-0000".into()).await.map_err(|e| format!("{e:?}")));
        show("default_model", &settings::default_model().await.unwrap());
        settings::set_default_effort("high".into()).await.unwrap();
        show("default_model after effort", &settings::default_model().await.unwrap());
        show("add_local_model", &settings::add_local_model("http://127.0.0.1:8999/v1".into(), "stand-in".into()).await.map_err(|e| format!("{e:?}")));
        show("providers after", &settings::providers().await.unwrap());
        show("mcp_servers", &settings::mcp_servers().await.unwrap());
        let cat = settings::mcp_catalog("git".into()).await.unwrap();
        show("mcp_catalog(git) count", &cat.len());
        show("add_mcp", &settings::add_mcp("my-notes".into(), "npx -y @modelcontextprotocol/server-memory".into()).await.map_err(|e| format!("{e:?}")));
        settings::set_mcp_enabled("my-notes".into(), false).await.unwrap();
        show("mcp_servers after", &settings::mcp_servers().await.unwrap());
        settings::remove_mcp("my-notes".into()).await.unwrap();
        show("telegram_quick_start", &phone::telegram_quick_start().await.map(|q| q.pairing_id_len()).map_err(|e| format!("{e:?}")));
        match phone::whatsapp_start("self-chat".into(), String::new()).await {
            Ok(mut wa) => {
                for _ in 0..60 {
                    if wa.has_qr() || matches!(wa.status(), "connected" | "error" | "expired") {
                        break;
                    }
                    tokio::time::sleep(std::time::Duration::from_secs(3)).await;
                    wa = phone::whatsapp_poll(wa.pairing_id().into()).await.unwrap();
                }
                println!("== whatsapp: status {} qr {} problem {:?}", wa.status(), wa.has_qr(), wa.problem);
                phone::phone_cancel_setup("whatsapp".into(), wa.pairing_id().into()).await.ok();
            }
            Err(e) => println!("== whatsapp_start: {e:?}"),
        }
        show("chatgpt_sign_in", &settings::chatgpt_sign_in().await.map(|_| "started").map_err(|e| format!("{e:?}")));
    });
}

/// Phase 4.05 against a real Hermes Agent, the same way:
/// `cargo test --lib live_memory -- --ignored --nocapture`.
#[test]
#[ignore]
fn live_memory() {
    use crate::memory;
    if std::env::var("WISP_LIVE_HERMES").is_err() {
        return;
    }
    tauri::async_runtime::block_on(async {
        show("memory at start", &memory::memory().await.unwrap());
        memory::set_memory(true).await.unwrap();
        show("add you", &memory::add_memory("you".into(), "Name is Lazar. Likes short answers.".into()).await.unwrap());
        show("add notes", &memory::add_memory("notes".into(), "Projects live in ~/Projects.".into()).await.unwrap());
        show("change", &memory::change_memory("notes".into(), "Projects live in ~/Projects.".into(), "Projects live in ~/Projects; the distro repo is ~/Projects/distro.".into()).await.unwrap());
        show("forget a line that is gone", &memory::forget_memory("notes".into(), "nope".into()).await.map_err(|e| format!("{e:?}")).err());
        show("memory after", &memory::memory().await.unwrap());
        memory::set_memory(false).await.unwrap();
        show("memory off again", &memory::memory().await.unwrap().on_for_test());
    });
}
