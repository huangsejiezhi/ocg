# ocgmonitor — OpenCode Go Usage Dashboard

<p align="center">
  <img src="assets/ocgmonitor.ico" width="64" alt="ocgmonitor">
</p>

<p align="center">
  <b>A local-first usage dashboard for OpenCode Go</b>: quota windows, token breakdown, model ranking and usage records — all in one place.
</p>

<p align="center">
  <a href="./README.md">🇨🇳 中文</a>
</p>

---

## ✨ Features

- **Quota monitoring**: 5h rolling / weekly / monthly windows with progress bars, remaining % and reset countdown
- **Usage overview**: cache hit rate / hit amount / total tokens (incl. cache hits) / requests / cost / sessions
- **Today's trend**: 24-hour input / output bar chart
- **Usage stats**: token breakdown (input / output / reasoning / cache read / cache write / sessions), model usage donut + ranking, cost / requests / total tokens trend
- **Session history**: per-session aggregation of requests / input / output / reasoning / total tokens / cost, paginated
- **Usage records**: request-level detail with pagination, model filtering, search and sorting
- **Built-in WebView login**: independent login window opens the official auth page, auto-fills cookie & workspace — no manual copy-paste
- **Auto sync**: incremental sync (1/5/15/30 min) + sync range (30/60/90/180 days / All)
- **Dual themes**: light / dark toggle; bilingual UI (中文 / English)
- **Privacy mode**: enabled by default; hides workspace, sessions, paths and exact times
- **System tray**: closing the window minimizes to tray; neutral minimal icon
- **Local-first**: all data stays in local SQLite; credentials are only used to sync official APIs

## 🖥 Quick Start

### Binary (Windows)

Download `ocgmonitor.exe` from [Releases](../../releases) (single file, no install):

1. Double-click to run, click "Login Now" on the welcome page — an official auth window pops up
2. After login, the dashboard loads and usage data syncs automatically
3. Data is stored in the `data\` folder next to the exe

> Requires Windows 10/11 (WebView2 Runtime built-in). Closing the window minimizes to the system tray.

### From Source

```bash
pip install -r requirements.txt
python entry.py
```

### Build

```bash
build.bat
```

Output: `dist\ocgmonitor.exe` (--noconsole, neutral icon and tray support included).

## 🔒 Data Directory

- The database file is `ocgmonitor.db`, stored in the data directory (`<project>/data` when running from source, `data/` next to the exe in packaged builds).
- `OCGMONITOR_DATA` overrides the data directory location.
- Browser local settings use `ocgmonitor-*` keys.
- The main log is `ocgmonitor.log` (with separate login/main diagnostic logs).
- See [.env.example](.env.example) for the configuration template.

## 🌐 Network and Credential Security

- Requests follow `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` by default. The settings API also accepts explicit `proxy_enabled` and `proxy_url` values (for example `http://127.0.0.1:7890`); set `proxy_enabled` to `false` to force a direct connection.
- Windows builds protect login credentials with the current user's DPAPI. Plaintext tokens in older databases are migrated on first successful read without forcing a logout.
- Logs are written to the system temporary directory and redact tokens, cookies, Authorization headers and local-service session parameters.

## 📊 Data Notes

- **Source**: opencode.ai workspace usage API (`/_server` server-fn) + quota page HTML parsing
- **Total tokens** = input (incl. cache hits) + output + reasoning
- **Cache hit rate** = hits / (hits + misses)
- **Cost**: raw USD; CNY converted via open.er-api.com live FX rate (24h cache)

> Usage sync relies on OpenCode's internal `server-fn` response format. Status, schema or pagination anomalies stop the current operation safely and preserve historical data; a future OpenCode website change may still require parser maintenance.

## 🔒 Privacy

- Login cookie stays on your machine only — never logged, never uploaded
- Usage data is stored entirely locally; the app contains no telemetry

## 🛠 Tech Stack

Python · pywebview (WebView2) · SQLite · Chart.js · pystray

## 📬 Project Link

- GitHub: [huangsejiezhi/ocg](https://github.com/huangsejiezhi/ocg)
- Auto-update: remains safely disabled until formal releases are published.

## 📄 License

[MIT](LICENSE) © ocgmonitor
