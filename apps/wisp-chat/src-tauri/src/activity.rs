//! Activity (Phase 4.04): Will's log. A feed of every step Will took, in
//! every chat, newest first: each command, file, web page and question
//! (D-4.04-4). Read from the chats Hermes keeps (the API server's
//! `/api/sessions` and their messages): a step is a tool call, and its
//! result says whether it went wrong. The page asks again every few
//! seconds, so a step shows up while Will is still on it.

use serde::Serialize;
use serde_json::Value;

use crate::engine::{self, EngineError};

/// How far back the feed looks.
const CHATS: u32 = 30;
const MAX_STEPS: usize = 200;
const DETAIL_CHARS: usize = 160;

#[derive(Serialize, Debug)]
pub struct Step {
    /// Unique in the feed: the tool call's id.
    id: String,
    chat_id: String,
    chat_name: String,
    /// Where the chat was started ("api_server" for Wisp, "telegram", "cron", ...).
    source: String,
    /// Hermes's tool name ("terminal", "read_file", ...).
    tool: String,
    /// What it was about: the command, the file, the web address.
    detail: String,
    /// Seconds since 1970.
    at: f64,
    /// "running", "done" or "failed".
    state: &'static str,
    /// Why it failed, in Hermes's words.
    problem: Option<String>,
}

fn clip(text: &str) -> String {
    let one_line = text.split_whitespace().collect::<Vec<_>>().join(" ");
    if one_line.chars().count() > DETAIL_CHARS {
        one_line.chars().take(DETAIL_CHARS - 1).collect::<String>() + "…"
    } else {
        one_line
    }
}

/// The one thing a step was about, from its arguments.
pub(crate) fn detail(tool: &str, args: &Value) -> String {
    let get = |k: &str| args.get(k).and_then(Value::as_str).map(str::to_string);
    let first = |keys: &[&str]| keys.iter().find_map(|k| get(k));
    let picked = match tool {
        "terminal" | "process" => first(&["command", "cmd"]),
        "read_file" | "write_file" | "patch" => first(&["path", "file_path"]),
        "search_files" => first(&["pattern", "query", "path"]),
        "web_search" => first(&["query"]),
        "web_extract" => args
            .get("urls")
            .and_then(Value::as_array)
            .map(|u| u.iter().filter_map(Value::as_str).collect::<Vec<_>>().join(", "))
            .or_else(|| first(&["url"])),
        "browser_navigate" => first(&["url"]),
        "clarify" => first(&["question"]),
        "delegate_task" => first(&["goal", "task"]),
        "execute_code" => get("code").map(|c| c.lines().find(|l| !l.trim().is_empty()).unwrap_or("").to_string()),
        "skill_view" | "skill_manage" => first(&["name"]),
        _ => None,
    };
    let text = picked.or_else(|| {
        // Anything else: its first short text argument.
        args.as_object()?.values().find_map(|v| v.as_str().filter(|s| !s.trim().is_empty()).map(str::to_string))
    });
    clip(&text.unwrap_or_default())
}

/// Did a tool's result say it went wrong? Hermes's tools answer JSON with
/// `error` or a non-zero `exit_code`, or a plain "Error: ..." line.
pub(crate) fn problem(content: &Value) -> Option<String> {
    let text = match content {
        Value::String(s) => s.clone(),
        Value::Null => return None,
        other => other.to_string(),
    };
    if let Ok(v) = serde_json::from_str::<Value>(&text) {
        if let Some(err) = v.get("error").filter(|e| !e.is_null()) {
            let msg = err.as_str().map(str::to_string).unwrap_or_else(|| err.to_string());
            if !msg.trim().is_empty() && msg != "false" {
                return Some(clip(&msg));
            }
        }
        if let Some(code) = v.get("exit_code").and_then(Value::as_i64).filter(|c| *c != 0) {
            let out = v.get("output").and_then(Value::as_str).unwrap_or("");
            let last = out.lines().rev().find(|l| !l.trim().is_empty()).unwrap_or("");
            return Some(clip(&format!("Stopped with code {code}. {last}")));
        }
        if v.get("success").and_then(Value::as_bool) == Some(false) {
            return Some(clip(v.get("message").and_then(Value::as_str).unwrap_or("It didn't work.")));
        }
        return None;
    }
    let t = text.trim_start();
    if t.starts_with("Error") || t.starts_with("error:") {
        return Some(clip(t));
    }
    None
}

/// The steps in one chat's messages.
pub(crate) fn steps_in(chat: &engine::ChatSummary, messages: &Value) -> Vec<Step> {
    let list = messages.get("data").and_then(Value::as_array).cloned().unwrap_or_default();
    // Tool results by the call they answer.
    let mut results = std::collections::HashMap::new();
    for m in &list {
        if m.get("role").and_then(Value::as_str) == Some("tool") {
            if let Some(id) = m.get("tool_call_id").and_then(Value::as_str) {
                results.insert(id.to_string(), m.get("content").cloned().unwrap_or(Value::Null));
            }
        }
    }
    let mut steps = Vec::new();
    for m in &list {
        if m.get("role").and_then(Value::as_str) != Some("assistant") {
            continue;
        }
        let at = m.get("timestamp").and_then(Value::as_f64).unwrap_or(0.0);
        for call in m.get("tool_calls").and_then(Value::as_array).into_iter().flatten() {
            let id = call
                .get("id")
                .or_else(|| call.get("call_id"))
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string();
            let tool = call.pointer("/function/name").and_then(Value::as_str).unwrap_or("").to_string();
            if id.is_empty() || tool.is_empty() {
                continue;
            }
            let args = match call.pointer("/function/arguments") {
                Some(Value::String(s)) => serde_json::from_str(s).unwrap_or(Value::Null),
                Some(v) => v.clone(),
                None => Value::Null,
            };
            let (state, problem) = match results.get(&id) {
                None => ("running", None),
                Some(content) => match problem(content) {
                    Some(p) => ("failed", Some(p)),
                    None => ("done", None),
                },
            };
            steps.push(Step {
                detail: detail(&tool, &args),
                chat_id: chat.id().to_string(),
                chat_name: chat.name(),
                source: chat.source().to_string(),
                id,
                tool,
                at,
                state,
                problem,
            });
        }
    }
    steps
}

/// The newest steps across every recent chat.
#[tauri::command]
pub async fn activity() -> Result<Vec<Step>, EngineError> {
    let cfg = engine::config()?;
    let page = engine::get_json(&cfg, &format!("/api/sessions?limit={CHATS}")).await?;
    let chats: Vec<(engine::ChatSummary, bool)> = page
        .get("data")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(|s| {
            let did_something = s.get("tool_call_count").and_then(Value::as_u64).map(|n| n > 0);
            // Unknown count: look anyway.
            engine::summary(s).map(|c| (c, did_something.unwrap_or(true)))
        })
        .filter(|(_, did)| *did)
        .collect();
    let reads = chats.iter().map(|(c, _)| {
        let cfg = &cfg;
        let path = format!("/api/sessions/{}/messages?inline_images=false", c.id());
        async move { engine::get_json(cfg, &path).await.unwrap_or(Value::Null) }
    });
    let all = futures_util::future::join_all(reads).await;
    let mut steps: Vec<Step> = chats.iter().zip(all.iter()).flat_map(|((c, _), m)| steps_in(c, m)).collect();
    steps.sort_by(|a, b| b.at.partial_cmp(&a.at).unwrap_or(std::cmp::Ordering::Equal));
    steps.truncate(MAX_STEPS);
    Ok(steps)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn reads_steps_and_their_outcome() {
        // A chat as Hermes 0.23.6's API server lists it (cloud test).
        let chat = engine::summary(&json!({"id": "wisp-1-a", "title": "Disk space", "source": "api_server", "last_active": 10.0})).unwrap();
        let messages = json!({"data": [
            {"role": "user", "content": "How much disk space is left?", "timestamp": 1.0},
            {"role": "assistant", "content": "", "timestamp": 2.0, "tool_calls": [
                {"id": "call_1", "type": "function", "function": {"name": "terminal", "arguments": "{\"command\": \"df -h /\"}"}},
                {"id": "call_2", "type": "function", "function": {"name": "read_file", "arguments": "{\"path\": \"/etc/fstab\"}"}},
                {"id": "call_3", "type": "function", "function": {"name": "web_search", "arguments": "{\"query\": \"fedora disk\"}"}}
            ]},
            {"role": "tool", "tool_call_id": "call_1", "content": "{\"output\": \"/dev/vda 252G\", \"exit_code\": 0, \"error\": null}"},
            {"role": "tool", "tool_call_id": "call_2", "content": "{\"error\": \"Permission denied\"}"}
        ]});
        let steps = steps_in(&chat, &messages);
        assert_eq!(steps.len(), 3);
        assert_eq!((steps[0].detail.as_str(), steps[0].state), ("df -h /", "done"));
        assert_eq!(steps[1].state, "failed");
        assert_eq!(steps[1].problem.as_deref(), Some("Permission denied"));
        assert_eq!((steps[2].detail.as_str(), steps[2].state), ("fedora disk", "running"));
        assert_eq!(steps[0].chat_name, "Disk space");
    }

    #[test]
    fn spots_failed_commands() {
        assert!(problem(&json!("{\"output\": \"boom\\n\", \"exit_code\": 2, \"error\": null}")).unwrap().starts_with("Stopped with code 2. boom"));
        assert!(problem(&json!("Error: file not found")).is_some());
        assert!(problem(&json!("{\"output\": \"ok\", \"exit_code\": 0}")).is_none());
        assert!(problem(&json!("plain text result")).is_none());
    }

    #[test]
    fn long_details_are_clipped() {
        let long = "x".repeat(400);
        let d = detail("terminal", &json!({"command": long}));
        assert_eq!(d.chars().count(), DETAIL_CHARS);
        assert_eq!(detail("mcp_github_search", &json!({"q": "wisp"})), "wisp");
    }
}
