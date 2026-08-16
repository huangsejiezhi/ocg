/* ocgmonitor V3 - 3 pages (总览/记录/设置) + merged trends/model rank/records */
"use strict";

const $ = (id) => document.getElementById(id);

/* ================= 国际化 ================= */
const I18N = {
  zh: {
    syncing: "同步中", synced: "已同步", syncFailed: "同步失败", refresh: "刷新",
    homeTitle: "总览",
    today: "今天", d7: "近7天", d30: "近30天", all: "全部",
    navHome: "总览", navRecords: "记录", navSettings: "设置",
    rolling: "滚动用量", weekly: "每周用量", monthly: "每月用量",
    remaining: "剩余", used: "已用", resetsIn: "重置于",
    totalN: "共", items: "条", pageSizeLabel: "每页条数", searchPlaceholder: "搜索模型 / 会话 ID",
    sessions: "会话数", dedup: "去重 sessionID",
    pctOfTotal: "占总Token {p}%", uncachedOfTotal: "未命中 · 输入总量 {n}",
    syncRangeUpdated: "同步范围已更新，下次全量同步生效",
    usage24hTitle: "24 小时用量", usage24hEmpty: "今天暂无用量数据",
    otherModel: "其他",
    totalTokens: "总TOKEN", totalRequests: "请求", totalCost: "费用",
    modelUsage: "模型用量", input: "输入", output: "输出", cost: "成本",
    tokenBreakdown: "Token 构成",
    requestDetails: "请求明细", sessionSummary: "按会话汇总", recordsPage: "使用记录",
    colSession: "会话", colLastUsed: "最后使用", colRequests: "请求/Token", unassigned: "未归属",
    colTime: "时间", colModel: "模型", colInput: "输入", colOutput: "输出",
    colReasoning: "推理", colCacheRead: "缓存读", colCost: "费用",
    prev: "上一页", next: "下一页", pageOf: "第", ofPages: "页",
    settingsTitle: "设置", setAccountPrivacy: "账户与隐私",
    loggedIn: "已登录", notLoggedIn: "未登录", relogin: "重新登录", logout: "退出登录",
    privacyMode: "隐私模式",
    setAutoSync: "同步", autoSync: "自动同步",
    syncInterval: "同步间隔", syncRange: "同步范围",
    lastSync: "同步", syncLatest: "同步最新", fullSync: "全量同步", fullSyncProgress: "全量同步进度",
    setAppearance: "显示", theme: "主题",
    light: "浅色", dark: "深色", currency: "默认货币",
    language: "语言 / Language",
    localData: "本地数据", dataDir: "数据目录", syncInfo: "同步记录",
    min1: "1 分钟", min5: "5 分钟", min15: "15 分钟", min30: "30 分钟",
    d30short: "30天", d60: "60天", d90: "90天", d180: "180天",
    loginDesc: "本地查看 OpenCode Go 配额、Token、成本和使用记录。",
    loginBtn: "立即登录", loginNote: "点击后将打开 OpenCode Go 官方授权页完成登录。",
    noData: "暂无记录", noMatch: "无匹配记录", loading: "加载中…",
    loadFailed: "加载失败", saveOk: "设置已保存", saveFailed: "保存失败",
    reqFailed: "操作失败", refreshFailed: "刷新失败",
    quotaFail: "配额获取失败", retryTip: "点击右上角刷新重试",
    fullSyncConfirm: "将重新拉取历史记录（按同步范围），确定开始？", startSync: "开始同步",
    reloginConfirm: "将清除本地数据并打开官方授权页重新登录，确定？", goLogin: "去登录",
    logoutConfirm: "退出将清除本地 token 与全部缓存数据，确定退出？", quit: "退出",
    hiddenValue: "已隐藏", sessionPrefix: "会话 • ", unassignedTip: "未关联会话 ID 的记录",
    hitRate: "缓存命中率", hit: "命中", miss: "未命中", inclCache: "含缓存命中",
    currentRange: "当前范围", avgPer: "均", perReq: "/次",
    rangeAll: "全部时间", allModels: "全部模型",
    justNow: "刚刚", minAgo: "分钟前", hrAgo: "小时前", dayAgo: "天前", never: "从未同步",
    dUnit: "天", hUnit: "小时", mUnit: "分钟", soon: "即将重置",
    confirm: "确认", cancel: "取消", ok: "确定",
    minimize: "最小化", maximize: "最大化", restore: "还原", closeWin: "关闭",
    expandAll: "展开全部", collapse: "收起",
  },
  en: {
    syncing: "Syncing", synced: "Synced", syncFailed: "Sync failed", refresh: "Refresh",
    homeTitle: "Overview",
    today: "Today", d7: "7 Days", d30: "30 Days", all: "All",
    navHome: "Overview", navRecords: "Records", navSettings: "Settings",
    rolling: "Rolling Usage", weekly: "Weekly Usage", monthly: "Monthly Usage",
    remaining: "Remaining", used: "Used", resetsIn: "Resets in",
    totalN: "Total", items: "records", pageSizeLabel: "Per page", searchPlaceholder: "Search model / session ID",
    sessions: "Sessions", dedup: "dedup sessionID",
    pctOfTotal: "{p}% of tokens", uncachedOfTotal: "uncached · input total {n}",
    syncRangeUpdated: "Sync range updated, takes effect on next full sync",
    usage24hTitle: "24-hour Usage", usage24hEmpty: "No usage data today",
    otherModel: "Other",
    totalTokens: "Total Tokens", totalRequests: "Requests", totalCost: "Cost",
    modelUsage: "Model Usage", input: "Input", output: "Output", cost: "Cost",
    tokenBreakdown: "Token Breakdown",
    requestDetails: "Requests", sessionSummary: "Sessions", recordsPage: "Records",
    colSession: "Session", colLastUsed: "Last Used", colRequests: "Requests/Token", unassigned: "Unassigned",
    colTime: "Time", colModel: "Model", colInput: "Input", colOutput: "Output",
    colReasoning: "Reasoning", colCacheRead: "Cache Read", colCost: "Cost",
    prev: "Prev", next: "Next", pageOf: "Page", ofPages: "of",
    settingsTitle: "Settings", setAccountPrivacy: "Account & Privacy",
    loggedIn: "Logged in", notLoggedIn: "Not logged in", relogin: "Re-login", logout: "Logout",
    privacyMode: "Privacy Mode",
    setAutoSync: "Sync", autoSync: "Auto sync",
    syncInterval: "Interval", syncRange: "Sync Range",
    lastSync: "Last sync", syncLatest: "Sync Latest", fullSync: "Full Sync", fullSyncProgress: "Full Sync Progress",
    setAppearance: "Display", theme: "Theme",
    light: "Light", dark: "Dark", currency: "Currency",
    language: "Language",
    localData: "Local Data", dataDir: "Data Directory", syncInfo: "Sync Records",
    min1: "1 min", min5: "5 min", min15: "15 min", min30: "30 min",
    d30short: "30d", d60: "60d", d90: "90d", d180: "180d",
    loginDesc: "View OpenCode Go quota, tokens, cost and usage records locally.",
    loginBtn: "Login Now", loginNote: "Clicking opens the official OpenCode Go authorization page.",
    noData: "No records", noMatch: "No matching records", loading: "Loading…",
    loadFailed: "Failed to load", saveOk: "Settings saved", saveFailed: "Failed to save",
    reqFailed: "Request failed", refreshFailed: "Refresh failed",
    quotaFail: "Quota fetch failed", retryTip: "Click refresh in top bar to retry",
    fullSyncConfirm: "This will re-fetch all history records (per sync range). Continue?", startSync: "Start Sync",
    reloginConfirm: "This will clear local data and open the auth page. Continue?", goLogin: "Go Login",
    logoutConfirm: "This will clear local token and all cached data. Continue?", quit: "Logout",
    hiddenValue: "Hidden", sessionPrefix: "Session • ", unassignedTip: "Record without a session ID",
    hitRate: "Cache Hit Rate", hit: "hit", miss: "missed", inclCache: "incl. cache hits",
    currentRange: "current range", avgPer: "avg", perReq: "/req",
    rangeAll: "All time", allModels: "All Models",
    justNow: "just now", minAgo: "min ago", hrAgo: "hr ago", dayAgo: "d ago", never: "Never synced",
    dUnit: "d", hUnit: "h", mUnit: "m", soon: "resets soon",
    confirm: "Confirm", cancel: "Cancel", ok: "OK",
    minimize: "Minimize", maximize: "Maximize", restore: "Restore", closeWin: "Close",
    expandAll: "Show all", collapse: "Collapse",
  },
};
let lang = "zh";
function t(key) { return (I18N[lang] && I18N[lang][key]) || I18N.zh[key] || key; }

/* localStorage */
function lsGet(key) {
  try {
    return localStorage.getItem("ocgmonitor-" + key);
  } catch (e) { /* ignore */ }
  return null;
}
function lsSet(key, val) {
  try { localStorage.setItem("ocgmonitor-" + key, val); } catch (e) { /* ignore */ }
}

let state = {
  page: "home",
  range: "today",
  modelDim: "input",
  modelExpanded: false,
  recordView: "records",
  maximized: false,
  data: null,
  exchangeRate: 7.0,
  currency: "CNY",
  darkMode: false,
  syncTimer: null,
  startupRefreshDone: false,
  quotaRetryTimer: null,
  records: { page: 1, pageSize: 20, total: 0, model: "", days: "", sort: "created_at", dir: "desc", search: "" },
  sessions: { page: 1, pageSize: 7, total: 0 },
  settings: { sync_interval_sec: 300, window_days: 60, auto_sync: true, privacy_mode: false },
};

const QUOTA_LABEL = { "5h Rolling": () => t("rolling") || "滚动用量", "Weekly": () => t("weekly") || "每周用量", "Monthly": () => t("monthly") || "每月用量" };
const PLAN_BADGE = { lite: "GO", sub: "GO", byok: "BYOK" };

/* ---------------- 格式化 ---------------- */
function fmtTokens(n) {
  n = Number(n) || 0;
  if (n >= 1e9) return (n / 1e9).toFixed(2) + "B";
  if (n >= 1e6) return (n / 1e6).toFixed(2) + "M";
  if (n >= 1e3) return (n / 1e3).toFixed(1) + "K";
  return String(Math.round(n));
}
function fmtInt(n) { return Number(n || 0).toLocaleString("en-US"); }
function fmtMoney(usd) {
  usd = Number(usd) || 0;
  if (state.currency === "CNY") {
    const v = usd * state.exchangeRate;
    if (v <= 0) return "¥0";
    return "¥" + (v >= 1 ? v.toFixed(2) : v.toFixed(4));
  }
  if (usd >= 1) return "$" + usd.toFixed(2);
  if (usd > 0) return "$" + usd.toFixed(4);
  return "$0";
}
function fmtDur(sec) {
  sec = Math.max(0, Number(sec) || 0);
  const d = Math.floor(sec / 86400), h = Math.floor((sec % 86400) / 3600), m = Math.floor((sec % 3600) / 60);
  if (d > 0) return d + " " + t("dUnit") + " " + h + " " + t("hUnit");
  if (h > 0) return h + " " + t("hUnit") + " " + m + " " + t("mUnit");
  if (m > 0) return m + " " + t("mUnit");
  return t("soon");
}
function fmtDateTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d)) return "—";
  const pad = (x) => String(x).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}
function fmtRelative(iso) {
  if (!iso) return t("never");
  const d = new Date(iso);
  if (isNaN(d)) return t("never");
  const diff = (Date.now() - d.getTime()) / 1000;
  if (diff < 60) return t("justNow");
  if (diff < 3600) return Math.floor(diff / 60) + " " + t("minAgo");
  if (diff < 86400) return Math.floor(diff / 3600) + " " + t("hrAgo");
  return Math.floor(diff / 86400) + " " + t("dayAgo");
}
function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}
function errMsg(e) {
  return state.settings.privacy_mode === true ? t("reqFailed") : (e && e.message ? e.message : t("reqFailed"));
}

/* ---------------- API ---------------- */
function debounce(fn, ms) {
  let tm = null;
  return function (...args) {
    clearTimeout(tm);
    tm = setTimeout(() => fn.apply(this, args), ms);
  };
}
async function api(path, opts = {}) {
  const resp = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  if (!resp.ok) {
    let msg = "HTTP " + resp.status;
    try { const j = await resp.json(); if (j && j.error) msg = j.error; } catch (e) { /* ignore */ }
    const err = new Error(msg);
    err.status = resp.status;
    throw err;
  }
  return resp.json();
}

/* ---------------- 语言 / 主题 / 货币 ---------------- */
function applyLang(l) {
  lang = l === "en" ? "en" : "zh";
  lsSet("lang", lang);
  document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  const pageTitleKey = { home: "navHome", records: "navRecords", settings: "navSettings" };
  document.querySelectorAll(".side-item").forEach((b) => {
    const k = pageTitleKey[b.dataset.page];
    const label = b.querySelector(".side-label");
    if (label) label.textContent = t(k || b.dataset.page);
    if (k) b.setAttribute("title", t(k));
  });
  const winTitles = { "tb-settings": t("settingsTitle"), "tb-min": t("minimize"), "tb-max": state.maximized ? t("restore") : t("maximize"), "tb-close": t("closeWin") };
  for (const [id, label] of Object.entries(winTitles)) {
    const el = $(id);
    if (el) { el.title = label; el.setAttribute("aria-label", label); }
  }
  const searchEl = $("rec-search");
  if (searchEl) searchEl.placeholder = t("searchPlaceholder") || t("colModel");
  const ps = $("rec-page-size");
  if (ps) ps.setAttribute("aria-label", t("pageSizeLabel") || t("prev"));
  if (state.data) {
    renderAll(state.data);
    renderSettings().catch(() => {});
    loadRecords().catch(() => {});
  }
}
function applyDarkMode(on) {
  state.darkMode = on;
  document.documentElement.dataset.theme = on ? "dark" : "light";
  lsSet("dark", on ? "1" : "0");
  syncThemePills();
  rerenderCharts();
}
function syncThemePills() {
  document.querySelectorAll("#set-theme-pills .pill").forEach((b) => {
    const on = b.dataset.v === (state.darkMode ? "dark" : "light");
    b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false");
  });
}
function applyCurrency(cur) {
  state.currency = cur;
  document.querySelectorAll("#set-currency-pills .pill").forEach((b) => {
    const on = b.dataset.v === cur;
    b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false");
  });
  lsSet("currency", cur);
  if (!state.data) return;
  rerenderCharts();
  renderKPI(state.data.totals);
  renderModelRank();
  loadRecords().catch(() => {});
}
async function saveSetting(patch, okMsg) {
  try {
    await api("/api/settings", { method: "PUT", body: JSON.stringify(patch) });
    state.settings = await api("/api/settings");
    toast(okMsg || t("saveOk"), "ok");
    return true;
  } catch (e) {
    toast(t("saveFailed") + "：" + (e.message || ""), "err");
    return false;
  }
}

/* ---------------- 页面路由 ---------------- */
function setSeg(segEl, activeBtn) {
  if (!segEl) return;
  segEl.querySelectorAll("button").forEach((b) => {
    const on = b === activeBtn;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", on ? "true" : "false");
  });
}
function switchPage(page) {
  state.page = page;
  document.querySelectorAll(".page").forEach((p) => (p.hidden = true));
  $("page-" + page).hidden = false;
  document.querySelectorAll(".side-item").forEach((b) => {
    const on = b.dataset.page === page;
    b.classList.toggle("active", on);
    if (on) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  const settingsBtn = $("tb-settings");
  if (settingsBtn) {
    const on = page === "settings";
    settingsBtn.classList.toggle("active", on);
    if (on) settingsBtn.setAttribute("aria-current", "page");
    else settingsBtn.removeAttribute("aria-current");
  }
  if (page === "home") loadDashboard();
  if (page === "records") { loadRecords().catch(() => {}); loadSessions().catch(() => {}); }
  if (page === "settings") renderSettings();
}

/* ---------------- 骨架屏 ---------------- */
function setTrendLoading(loading) {
  const trendBox = document.querySelector(".trend-panel .chart-box");
  if (!trendBox) return;
  trendBox.classList.toggle("sk-box", !!loading);
}
/* ---------------- 数据加载 ---------------- */
let loadSeq = 0;
async function loadDashboard(opts = {}) {
  // 兼容旧调用 loadDashboard(true/false)
  if (typeof opts === "boolean") opts = { quiet: opts };
  const seq = ++loadSeq;
  const refresh = opts.refresh === 0 ? 0 : 1;
  const quiet = !!opts.quiet;
  // 本地优先：不因 state.data 为空而先渲染整页骨架屏；
  // 已有内容时 background/manual 也一律保留旧 DOM。
  showLoading(true);
  try {
    const data = await api(`/api/dashboard?range=${state.range}&refresh=${refresh}`);
    if (seq !== loadSeq) return;
    renderAll(data);
    showLoading(false);
    setTrendLoading(false);
  } catch (e) {
    if (seq === loadSeq) {
      showLoading(false);
      setTrendLoading(false);
    }
    if (!quiet) console.error("dashboard load failed", e);
  }
}
function showLoading(show) { $("top-loading").hidden = !show; }

/* ---------------- 首页: 配额 ---------------- */
function renderUsageBlocks(quota) {
  const row = $("usage-blocks");
  if (!quota || !quota.success) {
    if (quota && !quota.success) {
      clearTimeout(state.quotaRetryTimer);
      row.innerHTML = `<div class="ub-error">${t("quotaFail")}：${escapeHtml(quota.error || "?")}，${t("retryTip")}</div>`;
      return;
    }
    if (state.quotaRetryTimer) clearTimeout(state.quotaRetryTimer);
    state.quotaRetryTimer = setTimeout(() => loadDashboard(true), 5000);
    row.innerHTML = `<div class="qcol skeleton"><div class="sk-line w40"></div><div class="sk-line w20 lg"></div><div class="sk-bar"></div><div class="sk-line w60"></div></div>`.repeat(3);
    return;
  }
  if (state.quotaRetryTimer) { clearTimeout(state.quotaRetryTimer); state.quotaRetryTimer = null; }
  const blocks = [];
  for (const w of quota.windows || []) {
    const used = Number(w.used) || 0;
    blocks.push({
      label: (QUOTA_LABEL[w.label] || (() => w.label))(),
      used: used,
      remaining: (Number(w.remaining) || 0).toFixed(0) + "%",
      reset: `${t("resetsIn") || "重置于"} ${fmtDur(w.reset_in_sec)}`,
    });
  }
  row.innerHTML = blocks.map((b) => `
    <div class="qcol">
      <div class="qcol-head"><span class="qcol-l">${b.label}</span><span class="qcol-rem">${t("remaining") || "剩余"} ${b.remaining}</span></div>
      <div class="qcol-bar"><div class="qcol-bar-fill" style="width:${b.used}%"></div></div>
      <div class="qcol-meta"><span>${t("used") || "已用"} ${b.used.toFixed(0)}%</span><span>${b.reset}</span></div>
    </div>`).join("");
}

/* ---------------- 首页: KPI ---------------- */
function renderKPI(totals) {
  const totalTokens = totals.total_input_tokens + totals.total_output_tokens + totals.total_reasoning_tokens;
  const items = [
    { l: t("hitRate"), v: totals.hit_rate.toFixed(1) + "%", s: `${t("hit")} ${fmtTokens(totals.cache_hit_tokens)} · ${t("miss")} ${fmtTokens(totals.uncached_input_tokens)}` },
    { l: t("totalTokens"), v: fmtTokens(totalTokens), s: t("inclCache") },
    { l: t("totalRequests"), v: fmtInt(totals.request_count), s: t("currentRange") },
    { l: t("totalCost"), v: fmtMoney(totals.total_cost_usd), s: `${t("avgPer")} ${fmtMoney(totals.request_count ? totals.total_cost_usd / totals.request_count : 0)}${t("perReq")}` },
  ];
  $("overview-grid").innerHTML = items.map((c) => `
    <div class="kpi-item"><div class="kpi-l">${c.l}</div><div class="kpi-v">${c.v}</div><div class="kpi-s">${c.s}</div></div>`).join("");
}

/* ---------------- 24 小时模型用量（固定本地今天，不随顶部范围变化） ---------------- */
let cTrend = null;
function destroyTrendChart() {
  if (cTrend) {
    cTrend.destroy();
    cTrend = null;
  }
}
function build24ModelDatasets(rows) {
  const hours = [];
  for (let h = 0; h < 24; h++) hours.push(`${String(h).padStart(2, "0")}:00`);

  const byHourModel = {};
  const modelTotals = {};
  (rows || []).forEach((r) => {
    const hour = String(r.hour || "");
    const model = String(r.model || t("otherModel"));
    const v = Number(r.total_tokens) || 0;
    if (!byHourModel[hour]) byHourModel[hour] = {};
    byHourModel[hour][model] = (byHourModel[hour][model] || 0) + v;
    modelTotals[model] = (modelTotals[model] || 0) + v;
  });

  const sorted = Object.keys(modelTotals).sort((a, b) => {
    const diff = (modelTotals[b] || 0) - (modelTotals[a] || 0);
    return diff !== 0 ? diff : a.localeCompare(b);
  });

  const topModels = sorted.slice(0, 5);
  const otherLabel = t("otherModel");
  const displayModels = sorted.length > 5 ? topModels.concat(otherLabel) : topModels.slice();

  const colors = [
    cssVar("--chart-1"), cssVar("--chart-2"), cssVar("--chart-3"),
    cssVar("--chart-4"), cssVar("--chart-5"), cssVar("--chart-other"),
  ];

  const datasets = displayModels.map((model, i) => {
    const data = hours.map((hour) => {
      const bucket = byHourModel[hour] || {};
      let v = 0;
      if (model === otherLabel) {
        for (const m of sorted.slice(5)) v += bucket[m] || 0;
      } else {
        v = bucket[model] || 0;
      }
      return v;
    });
    return {
      label: model,
      data,
      backgroundColor: colors[i % colors.length],
      borderRadius: model === otherLabel ? 0 : 1,
      barPercentage: 0.72,
      categoryPercentage: 0.8,
    };
  });

  return { hours, datasets };
}
function renderTrendChart() {
  const canvas = $("trend-chart");
  const emptyEl = $("trend-empty");
  destroyTrendChart();
  setTrendLoading(false);
  if (!canvas || !state.data) return;

  const rows = state.data.today_model_trend || [];
  const hasData = rows.some((r) => Number(r.total_tokens) > 0);
  if (!hasData) {
    canvas.style.display = "none";
    if (emptyEl) emptyEl.hidden = false;
    return;
  }
  canvas.style.display = "";
  if (emptyEl) emptyEl.hidden = true;

  const { hours, datasets } = build24ModelDatasets(rows);

  cTrend = new Chart(canvas, {
    type: "bar",
    data: { labels: hours, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: true,
          position: "bottom",
          labels: {
            color: cssVar("--text-secondary"),
            boxWidth: 10,
            boxHeight: 10,
            padding: 12,
            font: { size: 11 },
            generateLabels: (chart) => chart.data.datasets.map((ds, i) => {
              const raw = String(ds.label || "");
              const text = raw.length > 24 ? raw.slice(0, 22) + "…" : raw;
              return {
                text,
                fillStyle: ds.backgroundColor,
                strokeStyle: ds.backgroundColor,
                lineWidth: 0,
                hidden: !chart.isDatasetVisible(i),
                index: i,
                pointStyle: "rectRounded",
              };
            }),
          },
        },
        tooltip: {
          callbacks: {
            title: (items) => items.length ? items[0].label : "",
            label: (item) => {
              const v = Number(item.parsed.y) || 0;
              if (!v) return null;
              return ` ${item.dataset.label}: ${fmtTokens(v)}`;
            },
            footer: (items) => {
              if (!items.length) return "";
              const total = items.reduce((s, i) => s + (Number(i.parsed.y) || 0), 0);
              return ` ${t("totalTokens")}: ${fmtTokens(total)}`;
            },
          },
        },
      },
      scales: {
        x: {
          stacked: true,
          grid: { display: false },
          ticks: {
            color: cssVar("--text-muted"),
            font: { size: 10 },
            maxRotation: 0,
            autoSkip: false,
            callback: function (val) {
              const label = this.getLabelForValue(val);
              return ["00:00", "06:00", "12:00", "18:00", "23:00"].includes(label) ? label : "";
            },
          },
        },
        y: {
          stacked: true,
          beginAtZero: true,
          grid: { color: cssVar("--grid") },
          ticks: {
            color: cssVar("--text-muted"),
            font: { size: 10 },
            callback: (v) => fmtTokens(v),
          },
        },
      },
    },
  });
}

/* ---------------- 首页: 模型排名 ---------------- */
function renderModelRank() {
  const el = $("model-rank-list");
  const toggle = $("model-rank-toggle");
  if (!el) return;
  const models = state.data?.models;
  if (!models || !models.length) {
    el.innerHTML = `<div class="hm-empty">${t("noData")}</div>`;
    if (toggle) toggle.hidden = true;
    return;
  }
  const dim = state.modelDim;
  const getVal = (m) => (dim === "input" ? m.uncached_input_tokens : dim === "output" ? m.total_output_tokens : m.total_cost_usd);
  const fmt = dim === "cost" ? (v) => fmtMoney(v) : fmtTokens;
  const sorted = [...models].sort((a, b) => getVal(b) - getVal(a));
  const limit = state.modelExpanded ? sorted.length : 5;
  const visible = sorted.slice(0, limit);
  const max = Math.max(...sorted.map(getVal), 1);
  el.innerHTML = visible.map((m) => {
    const v = getVal(m);
    const pct = Math.round((v / max) * 100);
    return `<div class="hm-item">
      <div class="hm-head">
        <span class="hm-name" title="${escapeHtml(m.model)}"><span class="hm-name-txt">${escapeHtml(m.model)}</span></span>
        <span class="hm-val">${fmt(v)}</span>
      </div>
      <div class="hm-bar"><div class="hm-bar-fill" style="width:${pct}%"></div></div>
    </div>`;
  }).join("");
  if (toggle) {
    toggle.hidden = sorted.length <= 5;
    toggle.textContent = state.modelExpanded ? t("collapse") : t("expandAll");
  }
}

/* ---------------- 首页: Token 构成 ---------------- */
function renderTokenBreakdown(totals) {
  const total = totals.uncached_input_tokens + totals.total_output_tokens + totals.total_reasoning_tokens;
  const pct = (v) => total ? ((v / total) * 100).toFixed(1) : "0.0";
  const items = [
    { l: t("input"), v: fmtTokens(totals.uncached_input_tokens), s: t("uncachedOfTotal")?.replace("{n}", fmtTokens(totals.total_input_tokens)) || t("input") },
    { l: t("output"), v: fmtTokens(totals.total_output_tokens), s: t("pctOfTotal")?.replace("{p}", pct(totals.total_output_tokens)) || t("output") },
    { l: t("colReasoning"), v: fmtTokens(totals.total_reasoning_tokens), s: t("pctOfTotal")?.replace("{p}", pct(totals.total_reasoning_tokens)) || t("colReasoning") },
    { l: t("colCacheRead"), v: fmtTokens(totals.cache_hit_tokens), s: `${t("hitRate")} ${totals.hit_rate.toFixed(1)}%` },
    { l: lang === "zh" ? "缓存写" : "Cache Write", v: fmtTokens(totals.cache_write_tokens), s: lang === "zh" ? "新写入缓存" : "new cache writes" },
    { l: t("sessions") || "会话", v: fmtInt(totals.session_count), s: t("dedup") || "去重" },
  ];
  $("token-breakdown").innerHTML = items.map((c) => `
    <div class="tc"><div class="tc-l">${c.l}</div><div class="tc-v">${c.v}</div><div class="tc-s">${c.s}</div></div>`).join("");
}

/* ---------------- 组装 ---------------- */
function renderAll(data) {
  state.data = data;
  if (data.exchange_rate?.usd_cny) state.exchangeRate = data.exchange_rate.usd_cny;
  renderUsageBlocks(data.quota);
  renderKPI(data.totals);
  renderTrendChart();
  renderModelRank();
  renderTokenBreakdown(data.totals);
  const loggedIn = !!data.logged_in;
  const privacy = data.privacy_mode === true;
  state.settings.privacy_mode = privacy;
  if (!loggedIn) showLoginOverlay(true);
  updateTopSync();
  renderSettingsSyncProgress(data.progress);
}

/* ---------------- 顶栏同步控件 ---------------- */
function setTopSyncText(text, spinning) {
  const btn = $("tb-sync");
  const spinner = $("tb-sync-spinner");
  const txt = $("tb-sync-text");
  if (!btn || !txt) return;
  txt.textContent = text;
  if (spinner) spinner.hidden = !spinning;
  btn.disabled = !!spinning;
}
function updateTopSync() {
  const data = state.data;
  const progress = data?.progress;
  if (progress && progress.running) {
    setTopSyncText(t("syncing"), true);
    return;
  }
  const privacy = state.settings.privacy_mode === true;
  const lastSync = data?.sync?.last_sync_at;
  if (privacy || !lastSync) {
    setTopSyncText(t("synced"), false);
  } else {
    setTopSyncText(fmtRelative(lastSync), false);
  }
}
function markSyncFailed() {
  setTopSyncText(t("syncFailed"), false);
  setTimeout(() => updateTopSync(), 3000);
}

/* ---------------- 同步 ---------------- */
async function startSync(mode, wait) {
  const syncBtn = $("tb-sync");
  const fullBtn = $("btn-full-sync");
  if (syncBtn) syncBtn.disabled = true;
  if (fullBtn) fullBtn.disabled = true;
  showLoading(true);
  setTopSyncText(t("syncing"), true);
  try {
    const r = await api(`/api/sync?mode=${mode}&wait=${wait ? 1 : 0}`, { method: "POST" });
    if (r && r.error) {
      toast(r.error, "err");
      markSyncFailed();
      return;
    }
    await loadDashboard();
    loadRecords().catch(() => {});
    loadSessions().catch(() => {});
    if (wait) ackStatusRevision();
    if (!wait) startStatusObserver();
  } catch (e) {
    toast((mode === "full" ? t("syncFailed") : t("refreshFailed")) + "：" + (e.message || ""), "err");
    markSyncFailed();
  } finally {
    showLoading(false);
    if (wait) {
      if (syncBtn) syncBtn.disabled = false;
      if (fullBtn) fullBtn.disabled = false;
    }
    if (!wait && !state.data?.progress?.running) updateTopSync();
  }
}
function renderSettingsSyncProgress(progress) {
  const row = $("sync-progress-row");
  const desc = $("set-sync-progress-desc");
  const val = $("set-sync-progress-val");
  if (!row || !desc || !val) return;
  if (!progress || !progress.running) {
    row.hidden = true;
    desc.textContent = "";
    val.textContent = "";
    return;
  }
  row.hidden = false;
  desc.textContent = `${t("syncing")} · ${t("pageOf")} ${progress.page + 1}`;
  val.textContent = `${t("totalN") || "共"} ${fmtInt(progress.inserted)}`;
}

/* ---------------- 后台状态观察器（只读状态，不触发同步） ---------------- */
let statusObserverTimer = null;
let statusObserverRevision = null;
let statusObserving = false;
let statusObserverStopped = false;

function _statusRevision(st) {
  const sync = st.sync || {};
  return JSON.stringify([sync.last_sync_at || "", sync.total_records || 0, sync.last_sync_status || ""]);
}

function ackStatusRevision() {
  if (state.data) {
    statusObserverRevision = _statusRevision({
      sync: state.data.sync || {},
      progress: state.data.progress || {},
    });
  }
}

async function refreshAfterBackgroundSync() {
  await loadDashboard({ mode: "background", quiet: true, refresh: 1 });
  if (state.page === "records") {
    loadRecords().catch(() => {});
    loadSessions().catch(() => {});
  } else if (state.page === "settings") {
    renderSettings().catch(() => {});
  }
}

async function observeStatusOnce() {
  if (statusObserving) return;
  statusObserving = true;
  try {
    const st = await api("/api/state");
    renderSettingsSyncProgress(st.progress);
    updateTopSync();
    const running = !!(st.progress && st.progress.running);
    const syncBtn = $("tb-sync");
    const fullBtn = $("btn-full-sync");
    if (syncBtn) syncBtn.disabled = running;
    if (fullBtn) fullBtn.disabled = running;
    const rev = _statusRevision(st);
    if (!running && statusObserverRevision !== null && rev !== statusObserverRevision) {
      statusObserverRevision = rev;
      await refreshAfterBackgroundSync();
    } else if (statusObserverRevision === null) {
      statusObserverRevision = rev;
    }
    scheduleStatusObserver(running);
  } catch (e) {
    scheduleStatusObserver(false);
  } finally {
    statusObserving = false;
  }
}

function scheduleStatusObserver(running) {
  if (statusObserverStopped) return;
  if (statusObserverTimer) clearTimeout(statusObserverTimer);
  statusObserverTimer = setTimeout(observeStatusOnce, running ? 1500 : 8000);
}

function startStatusObserver() {
  statusObserverStopped = false;
  if (statusObserverTimer) clearTimeout(statusObserverTimer);
  statusObserverRevision = null;
  statusObserverTimer = setTimeout(observeStatusOnce, 1000);
}

function stopStatusObserver() {
  statusObserverStopped = true;
  if (statusObserverTimer) {
    clearTimeout(statusObserverTimer);
    statusObserverTimer = null;
  }
}

async function triggerStartupRefresh() {
  if (state.startupRefreshDone) return;
  state.startupRefreshDone = true;
  if (!state.data || !state.data.logged_in) return;
  if (state.settings.auto_sync === false) return;
  if (state.data.progress && state.data.progress.running) return;
  try {
    const r = await api("/api/sync?mode=incremental&wait=0", { method: "POST" });
    if (r && r.error) {
      if (!String(r.error).includes("已有同步")) markSyncFailed();
      return;
    }
  } catch (e) {
    markSyncFailed();
  }
}

/* ---------------- 记录页 ---------------- */
function switchRecordView(view) {
  state.recordView = view;
  const isRecords = view === "records";
  $("records-view").hidden = !isRecords;
  $("sessions-view").hidden = isRecords;
  $("tab-records").classList.toggle("active", isRecords);
  $("tab-sessions").classList.toggle("active", !isRecords);
  $("tab-records").setAttribute("aria-selected", isRecords ? "true" : "false");
  $("tab-sessions").setAttribute("aria-selected", !isRecords ? "true" : "false");
  if (isRecords) loadRecords().catch(() => {}); else loadSessions().catch(() => {});
}
let sesLoading = false;
async function loadSessions() {
  if (sesLoading) return;
  sesLoading = true;
  const body = $("sessions-body");
  if (!body.querySelector("tr")) body.innerHTML = `<tr><td colspan="7" class="state-cell">${t("loading")}</td></tr>`;
  try {
    const q = new URLSearchParams({ page: state.sessions.page, page_size: 7 });
    const data = await api(`/api/usage/sessions?${q}`);
    state.sessions.total = data.total;
    $("ses-count").textContent = `${t("totalN") || "共"} ${fmtInt(data.total)} ${t("sessions") || "会话"}`;
    const privacy = state.settings.privacy_mode === true;
    if (!data.records.length) {
      body.innerHTML = `<tr><td colspan="7" class="state-cell">${t("noData")}</td></tr>`;
    } else {
      body.innerHTML = data.records.map((s) => `
        <tr>${s.session_id
          ? `<td class="sid">${t("sessionPrefix")}${escapeHtml(s.session_id)}</td>`
          : `<td class="unassigned" title="${t("unassignedTip")}">${t("unassigned")}</td>`}
        <td>${privacy ? t("hiddenValue") : fmtDateTimeShort(s.last_at)}</td>
        <td class="num">${fmtTokens(s.total_input_tokens)}</td>
        <td class="num">${fmtTokens(s.total_output_tokens)}</td>
        <td class="num">${fmtTokens(s.total_reasoning_tokens)}</td>
        <td class="num">${fmtInt(s.request_count)} / ${fmtTokens(s.total_input_tokens + s.total_output_tokens + s.total_reasoning_tokens)}</td>
        <td class="num money">${fmtMoney(s.total_cost_usd)}</td></tr>`).join("");
    }
    const totalPages = Math.max(1, Math.ceil(data.total / 7));
    $("ses-pager").textContent = `${t("pageOf")} ${state.sessions.page} / ${totalPages} ${t("ofPages")}`;
    $("ses-prev").disabled = state.sessions.page <= 1;
    $("ses-next").disabled = state.sessions.page >= totalPages;
  } catch (e) {
    body.innerHTML = `<tr><td colspan="7" class="state-cell err">${t("loadFailed")}: ${escapeHtml(errMsg(e))}</td></tr>`;
  } finally {
    sesLoading = false;
  }
}
function fmtDateTimeShort(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d)) return "—";
  const pad = (x) => String(x).padStart(2, "0");
  return `${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}
let recLoading = false;
function updateSortIndicators() {
  document.querySelectorAll("#page-records .tbl th.sortable").forEach((th) => {
    const active = th.dataset.sort === state.records.sort;
    th.classList.toggle("sorted", active);
    th.classList.toggle("asc", active && state.records.dir === "asc");
    th.setAttribute("aria-sort", active ? (state.records.dir === "asc" ? "ascending" : "descending") : "none");
  });
}
async function loadRecords() {
  if (recLoading) return;
  recLoading = true;
  const body = $("records-body");
  if (!body.querySelector("tr")) body.innerHTML = `<tr><td colspan="7" class="state-cell">${t("loading")}</td></tr>`;
  try {
    const ps = state.records.pageSize;
    const q = new URLSearchParams({ page: state.records.page, page_size: ps });
    if (state.records.model) q.set("model", state.records.model);
    if (state.records.days) q.set("days", state.records.days);
    if (state.records.search) q.set("search", state.records.search);
    q.set("sort", state.records.sort);
    q.set("dir", state.records.dir);
    const data = await api(`/api/usage/records?${q}`);
    state.records.total = data.total;
    const sel = $("rec-model-filter");
    const cur = sel.value;
    sel.innerHTML = '<option value="">' + t("allModels") + '</option>' + data.models.map((m) => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join("");
    sel.value = state.records.model || cur || "";
    $("rec-count").textContent = `${t("totalN") || "共"} ${fmtInt(data.total)} ${t("items") || "条"}`;
    const privacy = state.settings.privacy_mode === true;
    if (!data.records.length) {
      body.innerHTML = `<tr><td colspan="7" class="state-cell">${state.records.search ? t("noMatch") : t("noData")}</td></tr>`;
    } else {
      body.innerHTML = data.records.map((r) => `
        <tr>${privacy ? `<td>${t("hiddenValue")}</td>` : `<td title="${escapeHtml(r.created_at || "")}">${fmtDateTimeShort(r.created_at)}</td>`}
        <td><span class="model-cell" title="${escapeHtml(r.model)}">${escapeHtml(r.model)}</span></td>
        <td class="num">${fmtTokens(r.input_tokens)}</td>
        <td class="num">${fmtTokens(r.output_tokens)}</td>
        <td class="num">${fmtTokens(r.reasoning_tokens)}</td>
        <td class="num">${fmtTokens(r.cache_read_tokens)}</td>
        <td class="num money">${fmtMoney(r.cost_usd)}</td></tr>`).join("");
    }
    const totalPages = Math.max(1, Math.ceil(data.total / ps));
    $("rec-pager").textContent = `${t("pageOf")} ${state.records.page} / ${totalPages} ${t("ofPages")}`;
    updateSortIndicators();
    $("rec-prev").disabled = state.records.page <= 1;
    $("rec-next").disabled = state.records.page >= totalPages;
  } catch (e) {
    body.innerHTML = `<tr><td colspan="7" class="state-cell err">${t("loadFailed")}: ${escapeHtml(errMsg(e))}</td></tr>`;
  } finally {
    recLoading = false;
  }
}

/* ---------------- 设置页 ---------------- */
async function renderSettings() {
  try {
    const [st, settings] = await Promise.all([api("/api/state"), api("/api/settings")]);
    state.settings = settings;
    const privacy = settings.privacy_mode === true;
    const sync = st.sync || {};
    const logged = st.logged_in;
    const loginText = $("set-login-text");
    if (loginText) loginText.textContent = logged ? t("loggedIn") : t("notLoggedIn");
    const loginDot = $("set-login-dot");
    if (loginDot) {
      loginDot.className = "status-dot" + (logged ? " ok" : "");
      loginDot.setAttribute("aria-hidden", "true");
    }
    const recCount = `${t("totalN") || "共"} ${fmtInt(sync.total_records || 0)} ${t("items") || "条"}`;
    $("set-sync-status").textContent = privacy
      ? `${t("hiddenValue")} · ${recCount}`
      : sync.last_sync_at
        ? `${fmtDateTime(sync.last_sync_at)} (${sync.last_sync_status || ""}) · ${recCount}`
        : `${t("never")} · ${recCount}`;
    $("set-sync-info").textContent = privacy
      ? `${t("hiddenValue")} · ${t("totalN") || "共"} ${fmtInt(sync.total_records || 0)} ${t("items") || "条"}`
      : sync.last_sync_at
        ? `${t("lastSync")} ${fmtDateTime(sync.last_sync_at)} · ${t("totalN") || "共"} ${fmtInt(sync.total_records || 0)} ${t("items") || "条"}`
        : t("never");
    $("set-datadir").textContent = privacy ? t("hiddenValue") : (st.datadir || "—");
    syncSettingsControls();
    $("set-auto-sync").checked = settings.auto_sync !== false;
    $("set-privacy-mode").checked = privacy;
    $("set-interval-select").disabled = settings.auto_sync === false;
  } catch (e) { /* ignore */ }
}
function syncSettingsControls() {
  const s = state.settings;
  const interval = $("set-interval-select");
  const windowSel = $("set-window-select");
  if (interval) interval.value = String(s.sync_interval_sec);
  if (windowSel) windowSel.value = s.window_days == null ? "all" : String(s.window_days);
  document.querySelectorAll("#set-theme-pills .pill").forEach((b) => {
    const on = b.dataset.v === (state.darkMode ? "dark" : "light");
    b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false");
  });
  document.querySelectorAll("#set-currency-pills .pill").forEach((b) => {
    const on = b.dataset.v === state.currency;
    b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false");
  });
  document.querySelectorAll("#set-lang-pills .pill").forEach((b) => {
    const on = b.dataset.v === lang;
    b.classList.toggle("active", on); b.setAttribute("aria-pressed", on ? "true" : "false");
  });
}

/* ---------------- 登录状态 ---------------- */
let loginPollTimer = null;
function showLoginOverlay(show) {
  const overlay = $("login-overlay");
  if (!overlay) return;
  overlay.hidden = !show;
  if (show) {
    if (loginPollTimer) clearInterval(loginPollTimer);
    loginPollTimer = setInterval(async () => {
      try {
        const st = await api("/api/state");
        if (st.logged_in) {
          clearInterval(loginPollTimer);
          loginPollTimer = null;
          showLoginOverlay(false);
          await loadDashboard();
          renderSettings().catch(() => {});
        }
      } catch (e) { /* ignore */ }
    }, 2000);
  } else if (loginPollTimer) {
    clearInterval(loginPollTimer);
    loginPollTimer = null;
  }
}
async function checkState() {
  try {
    const st = await api("/api/state");
    if (!st.logged_in) { showLoginOverlay(true); return; }
    showLoginOverlay(false);
    // 本地优先：先用 refresh=0 读取本地 SQLite 快照并立即渲染，
    // 完成首屏绘制后再启动后台增量刷新。
    await loadDashboard({ mode: "initial", refresh: 0, quiet: true });
    startStatusObserver();
    triggerStartupRefresh();
  } catch (e) { console.error("state check failed", e); }
}

/* ---------------- 弹框 / Toast ---------------- */
function showModal({ title = t("confirm"), message = "", okText = t("ok"), cancelText = t("cancel"), danger = false, onOk }) {
  const overlay = $("modal-overlay");
  const okBtn = $("modal-ok");
  const cancelBtn = $("modal-cancel");
  const prevFocus = document.activeElement;
  $("modal-title").textContent = title;
  $("modal-message").innerHTML = message;
  okBtn.textContent = okText;
  cancelBtn.textContent = cancelText;
  cancelBtn.hidden = !cancelText;
  const icon = $("modal-icon");
  icon.className = "modal-icon" + (danger ? " danger" : "");
  icon.textContent = danger ? "⚠" : "?";
  overlay.hidden = false;
  function closeModal() {
    overlay.hidden = true;
    okBtn.onclick = null;
    cancelBtn.onclick = null;
    document.removeEventListener("keydown", onKey, true);
    if (prevFocus && prevFocus.focus) prevFocus.focus();
  }
  function onKey(e) {
    if (e.key === "Escape") { e.stopPropagation(); closeModal(); return; }
    if (e.key === "Tab") {
      const focusables = [cancelBtn, okBtn].filter((b) => !b.hidden);
      if (!focusables.length) return;
      const first = focusables[0], last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  }
  okBtn.onclick = () => { closeModal(); if (onOk) onOk(); };
  cancelBtn.onclick = closeModal;
  document.addEventListener("keydown", onKey, true);
  okBtn.focus();
}
function toast(msg, type = "ok") {
  const wrap = $("toast-wrap");
  if (!wrap) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  wrap.appendChild(el);
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 300); }, 3200);
}

/* ---------------- 标题栏 ---------------- */
async function pywebviewApi() {
  try { if (window.pywebview && window.pywebview.api) return window.pywebview.api; } catch (e) { /* ignore */ }
  return null;
}
window.__setMaximized = function (v) {
  state.maximized = !!v;
  const btn = $("tb-max");
  if (!btn) return;
  const label = state.maximized ? t("restore") : t("maximize");
  btn.title = label;
  btn.setAttribute("aria-label", label);
  btn.innerHTML = state.maximized
    ? '<svg viewBox="0 0 12 12"><path d="M4 4h5v5H4zM2 6v4h4" fill="none" stroke="currentColor" stroke-width="1.2"/></svg>'
    : '<svg viewBox="0 0 12 12"><path d="M2.5 2.5h7v7h-7z" fill="none" stroke="currentColor" stroke-width="1.2"/></svg>';
};
function bindTitlebar() {
  $("tb-min").addEventListener("click", async () => { const a = await pywebviewApi(); if (a) a.minimize(); });
  $("tb-max").addEventListener("click", async () => { const a = await pywebviewApi(); if (a) a.toggle_maximize(); });
  $("tb-close").addEventListener("click", async () => { const a = await pywebviewApi(); if (a) a.close(); });
  __setMaximized(false);

  // 仅 .tb-left (标题文字 + 同步按钮左侧空白) 可拖动;
  // 一次 mousedown 只提交一次原生标题栏拖动, 不进行 JS 坐标移动.
  const dragArea = document.querySelector(".tb-left");
  if (dragArea) {
    dragArea.addEventListener("mousedown", (event) => {
      if (event.button !== 0) return;
      const api = window.pywebview && window.pywebview.api;
      if (!api || !api.start_drag) return;
      event.preventDefault();
      void api.start_drag().catch(() => {});
    });
  }
}

/* ---------------- 事件绑定 ---------------- */
function bindEvents() {
  document.querySelectorAll(".side-item").forEach((btn) => btn.addEventListener("click", () => switchPage(btn.dataset.page)));

  document.querySelectorAll("#home-pills .range-btn").forEach((b) => b.addEventListener("click", () => {
    setSeg($("home-pills"), b); state.range = b.dataset.r; loadDashboard();
  }));

  document.querySelectorAll("#model-rank-dim button").forEach((b) => b.addEventListener("click", () => {
    setSeg($("model-rank-dim"), b); state.modelDim = b.dataset.dim; renderModelRank();
  }));
  $("model-rank-toggle").addEventListener("click", () => {
    state.modelExpanded = !state.modelExpanded;
    renderModelRank();
  });

  $("tb-sync").addEventListener("click", () => startSync("incremental", true));
  $("tb-settings").addEventListener("click", () => switchPage("settings"));

  $("tab-records").addEventListener("click", () => switchRecordView("records"));
  $("tab-sessions").addEventListener("click", () => switchRecordView("sessions"));

  $("rec-prev").addEventListener("click", () => { if (state.records.page > 1) { state.records.page--; loadRecords(); } });
  $("rec-next").addEventListener("click", () => { state.records.page++; loadRecords(); });
  $("rec-page-size").addEventListener("change", (e) => {
    state.records.pageSize = Math.max(1, Number(e.target.value) || 20);
    state.records.page = 1;
    loadRecords();
  });
  $("rec-search").addEventListener("input", debounce(() => {
    state.records.search = $("rec-search").value.trim();
    state.records.page = 1;
    loadRecords();
  }, 350));
  $("rec-model-filter").addEventListener("change", (e) => { state.records.model = e.target.value; state.records.page = 1; loadRecords(); });
  $("rec-range-filter").addEventListener("change", (e) => { state.records.days = e.target.value; state.records.page = 1; loadRecords(); });
  document.querySelectorAll("#page-records .tbl th.sortable").forEach((th) => {
    th.tabIndex = 0;
    const doSort = () => {
      const sort = th.dataset.sort;
      if (state.records.sort === sort) state.records.dir = state.records.dir === "desc" ? "asc" : "desc";
      else { state.records.sort = sort; state.records.dir = "desc"; }
      state.records.page = 1;
      loadRecords();
    };
    th.addEventListener("click", doSort);
    th.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); doSort(); }
    });
  });
  $("ses-prev").addEventListener("click", () => { if (state.sessions.page > 1) { state.sessions.page--; loadSessions(); } });
  $("ses-next").addEventListener("click", () => { state.sessions.page++; loadSessions(); });

  $("set-auto-sync").addEventListener("change", async (e) => {
    const prev = state.settings.auto_sync;
    state.settings.auto_sync = e.target.checked;
    e.target.disabled = true;
    const ok = await saveSetting({ auto_sync: e.target.checked });
    e.target.disabled = false;
    if (!ok) { e.target.checked = prev; state.settings.auto_sync = prev; }
    $("set-interval-select").disabled = !e.target.checked;
  });
  $("set-interval-select").addEventListener("change", async (e) => {
    const sel = e.target;
    const oldVal = String(state.settings.sync_interval_sec ?? 300);
    const newVal = Number(sel.value);
    sel.disabled = true;
    try {
      const ok = await saveSetting({ sync_interval_sec: newVal }, `${t("syncInterval")} ${sel.options[sel.selectedIndex].text}`);
      if (!ok) {
        sel.value = oldVal;
        state.settings.sync_interval_sec = Number(oldVal);
      }
    } finally {
      sel.disabled = false;
    }
  });
  $("set-window-select").addEventListener("change", async (e) => {
    const sel = e.target;
    const oldVal = state.settings.window_days == null ? "all" : String(state.settings.window_days);
    const newVal = sel.value;
    sel.disabled = true;
    try {
      const ok = await saveSetting({ window_days: newVal === "all" ? null : Number(newVal) }, t("syncRangeUpdated") || t("saveOk"));
      if (!ok) sel.value = oldVal;
    } finally {
      sel.disabled = false;
    }
  });
  $("btn-sync-now").addEventListener("click", () => startSync("incremental", true));
  $("btn-full-sync").addEventListener("click", () => {
    showModal({ title: t("fullSync"), message: t("fullSyncConfirm"), okText: t("startSync"), onOk: () => startSync("full", false) });
  });

  document.querySelectorAll("#set-theme-pills .pill").forEach((b) => b.addEventListener("click", () => {
    setSeg($("set-theme-pills"), b); applyDarkMode(b.dataset.v === "dark");
  }));
  document.querySelectorAll("#set-currency-pills .pill").forEach((b) => b.addEventListener("click", () => {
    setSeg($("set-currency-pills"), b); applyCurrency(b.dataset.v);
  }));
  document.querySelectorAll("#set-lang-pills .pill").forEach((b) => b.addEventListener("click", () => {
    setSeg($("set-lang-pills"), b); applyLang(b.dataset.v);
  }));

  $("set-privacy-mode").addEventListener("change", async (e) => {
    const prev = state.settings.privacy_mode;
    state.settings.privacy_mode = e.target.checked;
    e.target.disabled = true;
    const ok = await saveSetting({ privacy_mode: e.target.checked });
    e.target.disabled = false;
    if (!ok) { e.target.checked = prev; state.settings.privacy_mode = prev; return; }
    await loadDashboard(true);
    loadRecords().catch(() => {});
    loadSessions().catch(() => {});
    renderSettings().catch(() => {});
  });

  $("btn-relogin").addEventListener("click", () => {
    showModal({
      title: t("relogin"), message: t("reloginConfirm"), okText: t("goLogin"),
      onOk: async () => {
        try {
          await api("/api/logout", { method: "POST" });
        } catch (e) { toast(t("reqFailed") + "：" + (e.message || ""), "err"); return; }
        const a = await pywebviewApi();
        if (a && a.open_login) { a.open_login(); return; }
        await api("/api/relogin", { method: "POST" });
      },
    });
  });
  $("btn-logout").addEventListener("click", () => {
    showModal({ title: t("logout"), danger: true, message: t("logoutConfirm"), okText: t("quit"), onOk: async () => {
      try {
        await api("/api/logout", { method: "POST" });
        showLoginOverlay(true);
      } catch (e) { toast(t("reqFailed") + "：" + (e.message || ""), "err"); }
    } });
  });
  $("btn-login").addEventListener("click", async () => {
    const a = await pywebviewApi();
    if (a && a.open_login) { a.open_login(); return; }
    $("btn-login").disabled = true;
    $("btn-login").textContent = t("loginBtn") + "…";
    await api("/api/relogin", { method: "POST" });
  });

  bindTitlebar();
  document.querySelectorAll("#model-rank-dim button, .pill-row button").forEach((b) => b.setAttribute("aria-pressed", b.classList.contains("active") ? "true" : "false"));
}

/* ---------------- 图表辅助 ---------------- */
function cssVar(name) {
  return getComputedStyle(document.body).getPropertyValue(name).trim() || "#8a94a8";
}
function rerenderCharts() {
  if (!state.data) return;
  renderTrendChart();
  renderModelRank();
}
/* ---------------- 启动 ---------------- */
let APP_VERSION = "";
(async function init() {
  let dark = false, cur = "CNY", l = "zh";
  dark = lsGet("dark") === "1";
  cur = lsGet("currency") || "CNY";
  l = lsGet("lang") || "zh";
  try { const v = await api("/api/version"); APP_VERSION = v.version || ""; } catch (e) { /* ignore */ }
  applyLang(l);
  applyDarkMode(dark);
  applyCurrency(cur);
  bindEvents();
  document.addEventListener("visibilitychange", () => { if (!document.hidden) observeStatusOnce(); });
  window.addEventListener("focus", () => observeStatusOnce());
  window.addEventListener("beforeunload", stopStatusObserver);
  try { state.settings = await api("/api/settings"); } catch (e) { /* ignore */ }
  syncSettingsControls();
  $("set-auto-sync").checked = state.settings.auto_sync !== false;
  $("set-interval-select").disabled = state.settings.auto_sync === false;
  await checkState();
})();
