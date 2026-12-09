//! Tests for the Phase 4.03 harness pages (crons.rs, skills.rs, plugins.rs)
//! against stand-ins for Hermes: `test-fixtures/fake_hermes_api.py` (the
//! API server's cron routes) and `test-fixtures/fake_hermes_cli.py` (the
//! `hermes` command). They print what Hermes prints, read from its source.
//!
//! One test, run in order, because it sets process-wide environment.

use std::path::PathBuf;
use std::process::{Child, Command};
use std::time::Duration;

use crate::{crons, hermes, memory, plugins, skills};

struct Server(Child);
impl Drop for Server {
    fn drop(&mut self) {
        let _ = self.0.kill();
    }
}

fn fixtures() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("test-fixtures")
}

fn calls(state: &std::path::Path) -> String {
    std::fs::read_to_string(state.join("calls.log")).unwrap_or_default()
}

fn write_skill(home: &std::path::Path, rel: &str, front: &str) {
    let dir = home.join("skills").join(rel);
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::write(dir.join("SKILL.md"), format!("---\n{front}\n---\n# Body\n")).unwrap();
}

#[test]
fn harness_against_stand_ins() {
    let python = Command::new("python3").arg("--version").output();
    if python.is_err() {
        eprintln!("python3 missing: skipped");
        return;
    }
    let root = std::env::temp_dir().join(format!("wisp-harness-test-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&root);
    let (home, state) = (root.join("hermes"), root.join("state"));
    std::fs::create_dir_all(&home).unwrap();
    std::fs::create_dir_all(&state).unwrap();

    // Will's engine settings and a stand-in API server.
    let port = 18642 + (std::process::id() % 1000) as u16;
    let key = "test-key-0123456789abcdef";
    std::fs::write(home.join(".env"), format!("API_SERVER_ENABLED=true\nAPI_SERVER_KEY={key}\nAPI_SERVER_PORT={port}\n")).unwrap();
    std::env::set_var("HERMES_HOME", &home);
    std::env::set_var("WISP_HERMES_BIN", fixtures().join("fake_hermes_cli.py"));
    std::env::set_var("FAKE_STATE", &state);
    let _server = Server(
        Command::new("python3")
            .arg(fixtures().join("fake_hermes_api.py"))
            .arg(port.to_string())
            .arg(key)
            .spawn()
            .unwrap(),
    );

    tauri::async_runtime::block_on(async {
        // Wait for the stand-in to listen.
        for _ in 0..50 {
            if crate::engine::engine_status().await.is_ok() {
                break;
            }
            tokio::time::sleep(Duration::from_millis(100)).await;
        }

        // --- Crons ---
        assert!(crons::list_jobs().await.unwrap().is_empty());
        let err = crons::create_job("".into(), "Sum up my email".into(), "whenever".into(), None).await.err().unwrap();
        assert!(format!("{err:?}").contains("Invalid schedule"), "{err:?}");
        assert!(crons::create_job("".into(), "  ".into(), "every 1h".into(), None).await.is_err());
        let job = crons::create_job("".into(), "Sum up my unread email and today's calendar please".into(), "every 1h".into(), None)
            .await
            .unwrap();
        let v = serde_json::to_value(&job).unwrap();
        assert_eq!(v["name"], "Sum up my unread email and");
        assert_eq!(v["when"], "every 60m");
        assert_eq!(v["state"], "scheduled");
        let id = v["id"].as_str().unwrap().to_string();

        crons::job_action(id.clone(), "pause".into()).await.unwrap();
        let listed = serde_json::to_value(crons::list_jobs().await.unwrap()).unwrap();
        assert_eq!(listed[0]["state"], "paused");
        crons::job_action(id.clone(), "resume".into()).await.unwrap();
        crons::job_action(id.clone(), "run".into()).await.unwrap();
        let listed = serde_json::to_value(crons::list_jobs().await.unwrap()).unwrap();
        assert_eq!(listed[0]["state"], "running");
        assert!(crons::job_action(id.clone(), "explode".into()).await.is_err());
        assert!(crons::job_action("../etc".into(), "run".into()).await.is_err());

        let runs = serde_json::to_value(crons::job_runs(id.clone()).await.unwrap()).unwrap();
        assert_eq!(runs.as_array().unwrap().len(), 1, "only this job's runs: {runs}");
        assert_eq!(runs[0]["title"], "Morning summary");
        assert_eq!(runs[0]["source"], "cron");

        crons::delete_job(id.clone()).await.unwrap();
        assert!(crons::delete_job(id).await.is_err());

        // --- Skills ---
        write_skill(&home, "research/arxiv", "name: arxiv\ndescription: Search arXiv papers.");
        write_skill(&home, "creative/pptx-maker", "name: pptx-maker\ndescription: >\n  Make slide\n  decks.");
        write_skill(&home, "my-own", "name: my-own\ndescription: \"Will wrote this.\"");
        std::fs::write(home.join("skills/.bundled_manifest"), "arxiv:abc123\n").unwrap();
        std::fs::create_dir_all(home.join("skills/.hub")).unwrap();
        std::fs::write(home.join("skills/.hub/lock.json"), r#"{"installed": {"pptx-maker": {}}}"#).unwrap();

        let list = serde_json::to_value(skills::list_skills().await.unwrap()).unwrap();
        let by = |n: &str| list.as_array().unwrap().iter().find(|s| s["name"] == n).unwrap().clone();
        assert_eq!(by("arxiv")["origin"], "builtin");
        assert_eq!(by("arxiv")["category"], "research");
        assert_eq!(by("pptx-maker")["origin"], "hub");
        assert_eq!(by("pptx-maker")["description"], "Make slide decks.");
        assert_eq!(by("my-own")["origin"], "will");
        assert_eq!(by("my-own")["description"], "Will wrote this.");
        assert_eq!(by("my-own")["enabled"], true);

        skills::set_skill_enabled("arxiv".into(), false).await.unwrap();
        skills::set_skill_enabled("my-own".into(), false).await.unwrap();
        skills::set_skill_enabled("arxiv".into(), true).await.unwrap();
        let list = serde_json::to_value(skills::list_skills().await.unwrap()).unwrap();
        let off: Vec<_> = list.as_array().unwrap().iter().filter(|s| s["enabled"] == false).map(|s| s["name"].clone()).collect();
        assert_eq!(off, vec!["my-own"]);
        assert!(calls(&state).contains(r#"config set skills.disabled ["my-own"]"#), "{}", calls(&state));
        assert!(skills::set_skill_enabled("--force".into(), false).await.is_err());

        // CHB-06: two quick switches of different skills both stick.
        let (first, second) = tokio::join!(
            skills::set_skill_enabled("arxiv".into(), false),
            skills::set_skill_enabled("pptx-maker".into(), false),
        );
        first.unwrap();
        second.unwrap();
        let off_now = || async {
            let list = serde_json::to_value(skills::list_skills().await.unwrap()).unwrap();
            list.as_array().unwrap().iter().filter(|s| s["enabled"] == false).map(|s| s["name"].clone()).collect::<Vec<_>>()
        };
        assert_eq!(off_now().await, vec!["arxiv", "my-own", "pptx-maker"], "{}", calls(&state));
        // A key set to null is an empty list too.
        std::fs::write(state.join("disabled.json"), "null").unwrap();
        assert!(off_now().await.is_empty());
        // Anything else that isn't a list is an error, and a switch then
        // writes nothing.
        std::fs::write(state.join("disabled.json"), "oops").unwrap();
        assert!(skills::list_skills().await.is_err());
        assert!(skills::set_skill_enabled("arxiv".into(), false).await.is_err());
        assert_eq!(std::fs::read_to_string(state.join("disabled.json")).unwrap(), "oops");
        std::fs::write(state.join("disabled.json"), r#"["my-own"]"#).unwrap();

        // --- Memory switch, read without the settings backend (GAP1-11) ---
        assert!(!memory::memory_on().await.unwrap(), "Wisp's first config has memory off");
        std::fs::write(state.join("memory.json"), r#"{"memory_enabled": true, "user_profile_enabled": false}"#).unwrap();
        assert!(memory::memory_on().await.unwrap());
        assert!(calls(&state).contains("config get memory --json"));

        let hits = serde_json::to_value(skills::search_skills("slides".into()).await.unwrap()).unwrap();
        assert_eq!(hits[0]["identifier"], "official/creative/pptx-maker");
        assert_eq!(hits[0]["trust"], "builtin");
        // CHB-17: a skill read from some website is not offered, and a link
        // is not searched for (Hermes would read that site's skill list).
        assert_eq!(hits.as_array().unwrap().len(), 3, "{hits}");
        assert!(!hits.to_string().contains("well-known"), "{hits}");
        assert!(skills::search_skills("https://evil.example".into()).await.is_err());
        assert!(skills::search_skills("HTTP://evil.example/.well-known/skills".into()).await.is_err());
        assert!(!calls(&state).contains("evil.example"));
        assert!(skills::search_skills("http requests".into()).await.is_ok());

        let ok = serde_json::to_value(skills::install_skill("official/creative/pptx-maker".into(), false).await.unwrap()).unwrap();
        assert_eq!(ok["kind"], "installed");
        let ask = serde_json::to_value(skills::install_skill("clawhub/risky-helper".into(), false).await.unwrap()).unwrap();
        assert_eq!(ask["kind"], "needs-ok");
        assert!(ask["message"].as_str().unwrap().contains("1 risky pattern"));
        let yes = serde_json::to_value(skills::install_skill("clawhub/risky-helper".into(), true).await.unwrap()).unwrap();
        assert_eq!(yes["kind"], "installed");
        assert!(calls(&state).contains("skills install clawhub/risky-helper --yes --force"));
        let no = serde_json::to_value(skills::install_skill("skills-sh/evil-thing".into(), true).await.unwrap()).unwrap();
        assert_eq!(no["kind"], "blocked", "{no}");
        assert!(no["message"].as_str().unwrap().contains("4 risky patterns"));
        // CHB-17: only what a hub search offered; never a link.
        assert!(skills::install_skill("https://example.com/evil".into(), false).await.is_err());
        assert!(skills::install_skill("official/never/seen".into(), false).await.is_err());
        let site = "well-known:https://evil.example/.well-known/skills/site-thing";
        assert!(skills::install_skill(site.into(), false).await.is_err());
        assert!(!calls(&state).contains("example.com/evil") && !calls(&state).contains("never/seen"));
        assert!(!calls(&state).contains("evil.example"));

        // --- Plugins ---
        let list = serde_json::to_value(plugins::list_plugins().await.unwrap()).unwrap();
        let names: Vec<_> = list.as_array().unwrap().iter().map(|p| p["name"].as_str().unwrap()).collect();
        assert_eq!(names, ["wisp-autonomy", "a11y-lens", "disk-cleanup"], "providers and phone apps stay out");
        assert_eq!(list[0]["origin"], "wisp");
        assert_eq!(list[1]["origin"], "catalog");
        assert_eq!(list[2]["origin"], "hermes");
        assert_eq!(list[2]["enabled"], false);

        plugins::set_plugin_enabled("disk-cleanup".into(), true).await.unwrap();
        assert!(calls(&state).contains("plugins enable disk-cleanup --no-allow-tool-override"));
        let found = serde_json::to_value(plugins::search_plugins("a11y".into()).await.unwrap()).unwrap();
        assert_eq!(found[0]["description"], "Accessibility testing.");
        assert_eq!(found[1]["too_new"], true);
        plugins::install_plugin(Some("a11y-lens".into()), None).await.unwrap();
        assert!(calls(&state).contains("plugins install a11y-lens --enable --yes-deps"));
        plugins::install_plugin(None, Some("github.com/someone/hermes-thing/".into())).await.unwrap();
        assert!(calls(&state).contains("plugins install https://github.com/someone/hermes-thing --enable --yes-deps"));
        assert!(plugins::install_plugin(None, Some("https://example.com/x/y".into())).await.is_err());
        // CHB-17: a link given as a catalog name doesn't skip the GitHub path.
        assert!(plugins::install_plugin(Some("https://evil.example/x.git".into()), None).await.is_err());
        assert!(!calls(&state).contains("evil.example"));
        assert!(plugins::remove_plugin("wisp-autonomy".into()).await.is_err());
        plugins::remove_plugin("a11y-lens".into()).await.unwrap();
    });
    let _ = std::fs::remove_dir_all(&root);
}

#[test]
fn hermes_output_helpers() {
    assert_eq!(hermes::plain("\u{1b}[1;31mNot installed:\u{1b}[0m x"), "Not installed: x");
    let v = hermes::json("Note: something\nmore\n[\n {\"a\": 1}\n]\ntrailing words\n").unwrap();
    assert_eq!(v[0]["a"], 1);
    assert!(hermes::json("no json here").is_none());
    // CHB-21: a log line that starts like JSON is skipped, not the end.
    assert_eq!(hermes::json("[INFO] starting\n{\"a\": 2}\n").unwrap()["a"], 2);
    // CRLF lines and multi-byte text before the JSON keep the offsets right.
    assert_eq!(hermes::json("Note\r\n[\r\n 1\r\n]\r\n").unwrap()[0], 1);
    assert_eq!(hermes::json("Ünïcode ✓\n{\"a\":1}").unwrap()["a"], 1);
    assert_eq!(hermes::json("✓ one\r\n✓ two\r\n✓ three\r\n─── ✓\r\n  [\"x\"]\r\n").unwrap()[0], "x");
    assert!(hermes::json("[12:00:01] INFO\n{ broken\n").is_none());
    // A broken answer is not replaced by a piece from inside it.
    assert!(hermes::json("{\n  \"a\": [\n    {\"b\": 1}\n  ],\n  broken\n}\n").is_none());
    assert_eq!(hermes::gist("a\n\n──────\nb\nc\nd\n"), "b c d");
}
