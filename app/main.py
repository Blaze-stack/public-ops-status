from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from .config import AppConfig, explain_config_error, load_config
from .monitor import MonitorHistory, StatusSnapshot, check_monitor


app = FastAPI(title="Public Ops Status", version="0.1.0")
history = MonitorHistory(max_entries=20)


def get_config() -> AppConfig:
    return load_config()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "public-ops-status"}


@app.get("/api/status")
async def api_status() -> dict:
    try:
        config = get_config()
    except Exception as exc:
        checked_at = datetime.now(timezone.utc).isoformat()
        return {
            "ok": False,
            "checked_at": checked_at,
            "monitors": [],
            "history": history.as_dict(),
            "config_error": explain_config_error(exc),
        }

    checked_at = datetime.now(timezone.utc).isoformat()
    async with httpx.AsyncClient(follow_redirects=True) as client:
        results = await asyncio.gather(*(check_monitor(monitor, client) for monitor in config.monitors))

    for result in results:
        history.add(result)

    snapshot = StatusSnapshot(
        ok=all(result.ok for result in results),
        checked_at=checked_at,
        monitors=results,
        history=history.as_dict(),
    )
    return snapshot.model_dump(mode="json")


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Public Ops Status</title>
  <style>
    :root {
      color-scheme: light;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #f6f8fb;
      color: #172033;
    }
    body { margin: 0; min-height: 100vh; }
    main { width: min(1120px, calc(100% - 32px)); margin: 0 auto; padding: 40px 0; }
    header { display: flex; justify-content: space-between; align-items: end; gap: 16px; margin-bottom: 24px; }
    h1 { margin: 0; font-size: clamp(2rem, 4vw, 3.75rem); line-height: 1; letter-spacing: 0; }
    .subtitle { margin: 10px 0 0; color: #5d6b82; font-size: 1rem; }
    button { border: 0; border-radius: 8px; padding: 11px 16px; background: #155eef; color: white; font-weight: 700; cursor: pointer; }
    button:disabled { opacity: .65; cursor: wait; }
    .summary { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px; }
    .metric, .panel { background: white; border: 1px solid #dbe2ec; border-radius: 8px; box-shadow: 0 10px 30px rgba(23, 32, 51, .06); }
    .metric { padding: 16px; }
    .metric span { display: block; color: #65748b; font-size: .85rem; }
    .metric strong { display: block; margin-top: 8px; font-size: 1.4rem; }
    .panel { overflow: hidden; }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 15px 16px; border-bottom: 1px solid #e8edf4; text-align: left; vertical-align: middle; }
    th { color: #59677d; font-size: .78rem; text-transform: uppercase; letter-spacing: .04em; background: #fbfcfe; }
    tr:last-child td { border-bottom: 0; }
    .status { display: inline-flex; align-items: center; gap: 8px; font-weight: 800; }
    .dot { width: 10px; height: 10px; border-radius: 999px; background: #98a4b5; }
    .up .dot { background: #12a150; }
    .down .dot { background: #d92d20; }
    .degraded .dot { background: #d98a20; }
    .url { color: #54637a; word-break: break-all; }
    .empty, .error { padding: 22px; color: #59677d; }
    .error { color: #b42318; background: #fff4f2; border-top: 1px solid #ffd6cf; }
    @media (max-width: 760px) {
      main { padding-top: 24px; }
      header { align-items: start; flex-direction: column; }
      .summary { grid-template-columns: 1fr; }
      table, thead, tbody, th, td, tr { display: block; }
      thead { display: none; }
      tr { border-bottom: 1px solid #e8edf4; }
      td { border: 0; padding: 10px 14px; }
      td::before { content: attr(data-label); display: block; color: #65748b; font-size: .72rem; text-transform: uppercase; margin-bottom: 3px; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>Public Ops Status</h1>
        <p class="subtitle">Live public endpoint checks for tools, bots, and coordination services.</p>
      </div>
      <button id="refresh" type="button">Refresh</button>
    </header>
    <section class="summary" aria-label="Status summary">
      <div class="metric"><span>Overall</span><strong id="overall">Checking</strong></div>
      <div class="metric"><span>Monitors</span><strong id="monitor-count">0</strong></div>
      <div class="metric"><span>Last Checked</span><strong id="last-checked">Never</strong></div>
    </section>
    <section class="panel">
      <table>
        <thead>
          <tr>
            <th>Monitor</th><th>Status</th><th>Latency</th><th>Expected</th><th>URL</th>
          </tr>
        </thead>
        <tbody id="rows"></tbody>
      </table>
      <div id="message" class="empty" hidden></div>
    </section>
  </main>
  <script>
    const rows = document.querySelector("#rows");
    const msg = document.querySelector("#message");
    const refresh = document.querySelector("#refresh");
    const overall = document.querySelector("#overall");
    const monitorCount = document.querySelector("#monitor-count");
    const lastChecked = document.querySelector("#last-checked");

    function formatTime(value) {
      if (!value) return "Never";
      return new Date(value).toLocaleString();
    }

    function stateClass(state) {
      return ["up", "down", "degraded"].includes(state) ? state : "unknown";
    }

    async function loadStatus() {
      refresh.disabled = true;
      msg.hidden = true;
      try {
        const response = await fetch("/api/status", { cache: "no-store" });
        const data = await response.json();
        rows.innerHTML = "";
        overall.textContent = data.ok ? "Operational" : "Needs attention";
        monitorCount.textContent = String(data.monitors.length);
        lastChecked.textContent = formatTime(data.checked_at);

        if (data.config_error) {
          msg.hidden = false;
          msg.className = "error";
          msg.textContent = `Config error: ${data.config_error}`;
          return;
        }

        if (!data.monitors.length) {
          msg.hidden = false;
          msg.className = "empty";
          msg.textContent = "No monitors configured yet.";
          return;
        }

        for (const monitor of data.monitors) {
          const tr = document.createElement("tr");
          tr.innerHTML = `
            <td data-label="Monitor"><strong>${monitor.name}</strong></td>
            <td data-label="Status"><span class="status ${stateClass(monitor.state)}"><span class="dot"></span>${monitor.state}</span></td>
            <td data-label="Latency">${monitor.latency_ms ?? "n/a"} ms</td>
            <td data-label="Expected">${monitor.method} ${monitor.expected_status}</td>
            <td data-label="URL" class="url">${monitor.url}</td>
          `;
          rows.appendChild(tr);
        }
      } catch (error) {
        msg.hidden = false;
        msg.className = "error";
        msg.textContent = "Could not load status.";
      } finally {
        refresh.disabled = false;
      }
    }

    refresh.addEventListener("click", loadStatus);
    loadStatus();
  </script>
</body>
</html>
"""
