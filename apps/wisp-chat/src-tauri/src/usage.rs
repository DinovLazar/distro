//! Usage (Phase 4.04): how much Will has used, so a bill never surprises
//! you. Tokens and cost per day for 7, 30 or 90 days, which models used the
//! most and how much came from the cache, from Hermes's own analytics
//! (`/api/analytics/usage` on the settings backend, `backend.rs`). With a
//! subscription (ChatGPT, Claude) or OpenRouter, the plan's own limits come
//! from `hermes usage --json`.

use std::time::Duration;

use serde::Serialize;
use serde_json::Value;

use crate::backend;
use crate::engine::EngineError;

#[derive(Serialize, Default)]
pub struct Totals {
    input: u64,
    output: u64,
    cache_read: u64,
    reasoning: u64,
    /// Hermes's estimate, in US dollars, from the models' list prices.
    cost: f64,
    /// What a provider reported it charged, when it says (OpenRouter does).
    actual_cost: f64,
    chats: u64,
    calls: u64,
}

#[derive(Serialize)]
pub struct Day {
    /// "2026-12-06", local time.
    day: String,
    tokens: u64,
    cost: f64,
    chats: u64,
}

#[derive(Serialize)]
pub struct ModelUse {
    model: String,
    tokens: u64,
    cost: f64,
    chats: u64,
}

#[derive(Serialize)]
pub struct ToolUse {
    tool: String,
    count: u64,
}

#[derive(Serialize)]
pub struct Usage {
    days: u32,
    totals: Totals,
    daily: Vec<Day>,
    models: Vec<ModelUse>,
    tools: Vec<ToolUse>,
}

fn n(v: &Value, k: &str) -> u64 {
    v.get(k).and_then(|x| x.as_u64().or_else(|| x.as_f64().map(|f| f.max(0.0) as u64))).unwrap_or(0)
}

fn f(v: &Value, k: &str) -> f64 {
    v.get(k).and_then(Value::as_f64).unwrap_or(0.0)
}

fn s(v: &Value, k: &str) -> String {
    v.get(k).and_then(Value::as_str).unwrap_or("").to_string()
}

pub(crate) fn shape(days: u32, data: &Value) -> Usage {
    let t = data.get("totals").cloned().unwrap_or(Value::Null);
    let totals = Totals {
        input: n(&t, "total_input"),
        output: n(&t, "total_output"),
        cache_read: n(&t, "total_cache_read"),
        reasoning: n(&t, "total_reasoning"),
        cost: f(&t, "total_estimated_cost"),
        actual_cost: f(&t, "total_actual_cost"),
        chats: n(&t, "total_sessions"),
        calls: n(&t, "total_api_calls"),
    };
    let rows = |k: &str| data.get(k).and_then(Value::as_array).cloned().unwrap_or_default();
    let daily = rows("daily")
        .iter()
        .map(|d| Day {
            day: s(d, "day"),
            tokens: n(d, "input_tokens") + n(d, "output_tokens") + n(d, "cache_read_tokens"),
            cost: f(d, "estimated_cost"),
            chats: n(d, "sessions"),
        })
        .filter(|d| !d.day.is_empty())
        .collect();
    let mut models: Vec<ModelUse> = rows("by_model")
        .iter()
        .map(|m| ModelUse {
            model: s(m, "model"),
            tokens: n(m, "input_tokens") + n(m, "output_tokens"),
            cost: f(m, "estimated_cost"),
            chats: n(m, "sessions"),
        })
        .filter(|m| !m.model.is_empty())
        .collect();
    models.sort_by(|a, b| b.tokens.cmp(&a.tokens));
    let tools = rows("tools")
        .iter()
        .map(|t| ToolUse { tool: s(t, "tool"), count: n(t, "count") })
        .filter(|t| !t.tool.is_empty())
        .take(8)
        .collect();
    Usage { days, totals, daily, models, tools }
}

/// Usage for the last `days` days (7, 30 or 90).
#[tauri::command]
pub async fn usage(days: u32) -> Result<Usage, EngineError> {
    let days = days.clamp(1, 365);
    match backend::get(&format!("/api/analytics/usage?days={days}")).await {
        Ok(data) => Ok(shape(days, &data)),
        // A brand-new engine has no chats on record yet.
        Err(EngineError::Failed(m)) if m.contains("not initialized") => Ok(shape(days, &Value::Null)),
        Err(e) => Err(e),
    }
}

#[derive(Serialize)]
pub struct Window {
    label: String,
    used_percent: Option<f64>,
    resets_at: Option<String>,
    detail: Option<String>,
}

#[derive(Serialize)]
pub struct Plan {
    title: String,
    plan: Option<String>,
    windows: Vec<Window>,
}

/// The plan's own limits (a ChatGPT or Claude subscription, OpenRouter
/// credit), or None when the provider has none to show.
#[tauri::command]
pub async fn plan_limits() -> Result<Option<Plan>, EngineError> {
    let out = crate::hermes::run(&["usage", "--json"], Duration::from_secs(30)).await?;
    if !out.ok {
        return Ok(None);
    }
    let Some(doc) = crate::hermes::json(&out.text) else { return Ok(None) };
    let text = |v: &Value, k: &str| v.get(k).and_then(Value::as_str).map(str::to_string).filter(|t| !t.is_empty());
    let windows: Vec<Window> = doc
        .get("windows")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .map(|w| Window {
            label: text(w, "label").unwrap_or_default(),
            used_percent: w.get("used_percent").and_then(Value::as_f64),
            resets_at: text(w, "resets_at"),
            detail: text(w, "detail"),
        })
        .collect();
    if windows.is_empty() {
        return Ok(None);
    }
    Ok(Some(Plan { title: text(&doc, "title").unwrap_or_else(|| "Your plan".into()), plan: text(&doc, "plan"), windows }))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shapes_hermes_analytics() {
        // What `hermes serve` answered in the cloud test (Hermes 0.23.6).
        let data: Value = serde_json::from_str(r#"{"daily":[{"day":"2026-12-06","input_tokens":4320,"output_tokens":720,"cache_read_tokens":7200,"reasoning_tokens":0,"estimated_cost":0.0,"actual_cost":0,"sessions":3,"api_calls":6}],"by_model":[{"model":"stand-in","input_tokens":6360,"output_tokens":1080,"estimated_cost":0,"sessions":3,"api_calls":9}],"totals":{"total_input":4320,"total_output":720,"total_cache_read":7200,"total_reasoning":0,"total_estimated_cost":0.0,"total_actual_cost":0,"total_sessions":3,"total_api_calls":6},"period_days":7,"tools":[{"tool":"terminal","count":3,"percentage":100.0}]}"#).unwrap();
        let u = shape(7, &data);
        assert_eq!(u.totals.input, 4320);
        assert_eq!(u.totals.chats, 3);
        assert_eq!(u.daily[0].tokens, 4320 + 720 + 7200);
        assert_eq!(u.models[0].tokens, 7440);
        assert_eq!(u.tools[0].count, 3);
        let empty = shape(30, &Value::Null);
        assert_eq!(empty.totals.chats, 0);
        assert!(empty.daily.is_empty());
    }
}
