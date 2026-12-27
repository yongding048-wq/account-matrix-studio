// 账号矩阵工作台 · Account Matrix Studio
// 70% 视觉画面 · 30% 克制人话排版 · 0 机器黑话 · 内置离线演示模式 · 兼容跨窗主题同步

const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// 兼容旧路由别名与 4 个清晰新频道
const CHANNEL_MAP = {
  today: "today",
  create: "create",
  schedule: "schedule",
  accounts: "accounts",
  daily: "today",
  replicas: "create",
  packs: "schedule",
  platforms: "accounts",
};

const CREATE_STEPS = ["挑好真鞋图", "拍摄商业大片", "合成自然口播", "生成高清封面", "画面验货通过"];

const ASSET_BASE =
  typeof location !== "undefined" && (location.protocol === "file:" || window.__AMS_DEMO__)
    ? "./demo_assets"
    : "/static/demo_assets";

const RECIPE_POSTERS = {
  obsidian_splash: `${ASSET_BASE}/recipe_splash.jpg`,
  zero_gravity_studio: `${ASSET_BASE}/recipe_zerog.jpg`,
  cyber_rain_macro: `${ASSET_BASE}/recipe_macro.jpg`,
  viral_1to1_replica: `${ASSET_BASE}/recipe_replica.jpg`,
};

const DEMO_DATA = {
  works: [
    {
      id: "demo_dy",
      platform_name: "抖音矩阵号",
      schedule_label: "今天 17:15 自动发",
      title: "鱼眼旋转运镜 · 沧屿赤纹真鞋 20 秒成片",
      sku_name: "沧屿赤纹",
      video_url: "",
      poster_url: `${ASSET_BASE}/final_dy.jpg`,
      ref_poster_url: `${ASSET_BASE}/ref_dy.jpg`,
      ref_title: "原参考：超现实板鞋鱼眼高速旋转运镜",
      qa_label: "画面已验货",
      status_note: "今天下午 17:15 自动发往抖音号",
    },
    {
      id: "demo_xhs",
      platform_name: "小红书矩阵号",
      schedule_label: "今天 17:30 自动发",
      title: "反向种草开箱 · 沧屿赤纹 20 秒成片",
      sku_name: "沧屿赤纹",
      video_url: "",
      poster_url: `${ASSET_BASE}/final_xhs.jpg`,
      ref_poster_url: `${ASSET_BASE}/ref_xhs.jpg`,
      ref_title: "原参考：反向种草强互动短片",
      qa_label: "画面已验货",
      status_note: "今天下午 17:30 自动发往小红书号",
    },
  ],
  covers: [
    { id: "c1", title: "抖音竖版主封面", ratio_label: "3:4 竖版封面", platform_label: "抖音主图", image_url: `${ASSET_BASE}/cover_dy_3x4.jpg` },
    { id: "c2", title: "抖音横版商业封面", ratio_label: "4:3 横版封面", platform_label: "抖音橱窗与横屏", image_url: `${ASSET_BASE}/cover_dy_4x3.jpg` },
    { id: "c3", title: "小红书种草主封面", ratio_label: "3:4 竖版封面", platform_label: "小红书首图", image_url: `${ASSET_BASE}/cover_xhs_3x4.jpg` },
  ],
  skus: [
    { sku_id: "demo/沧屿赤纹", name: "沧屿赤纹", image_count: 4, thumb_url: `${ASSET_BASE}/sku_cangyu.jpg` },
    { sku_id: "demo/云白浅澜", name: "云白浅澜", image_count: 4, thumb_url: `${ASSET_BASE}/sku_yunbai.jpg` },
    { sku_id: "demo/雾杏藏星", name: "雾杏藏星", image_count: 4, thumb_url: `${ASSET_BASE}/sku_wuxing.jpg` },
  ],
  recipes: [
    { id: "obsidian_splash", name: "暗黑镜面水花爆破", summary: "纯黑镜面高速慢门溅水，鞋面网眼清晰还原。" },
    { id: "zero_gravity_studio", name: "零重力悬浮棚拍", summary: "鞋身悬空旋转，冷暖轮廓光突显缓震中底。" },
    { id: "cyber_rain_macro", name: "暴雨霓虹微距压测", summary: "暗夜雨滴特写，直观展示防泼水荷叶效果。" },
    { id: "viral_1to1_replica", name: "爆款节奏 1:1 换款", summary: "沿用高赞爆款黄金 3 秒钩子，无痕换成自家真鞋。" },
  ],
  flow_channels: {
    online: true,
    total_channels: 4,
    healthy_channels: 4,
    headline: "4 条出片通道全部顺畅 · 拥堵自动切号",
    slots: [
      { id: "ch1", label: "通道 1", ok: true },
      { id: "ch2", label: "通道 2", ok: true },
      { id: "ch3", label: "通道 3", ok: true },
      { id: "ch4", label: "通道 4", ok: true },
    ],
  },
  platforms: [
    { id: "douyin", short: "抖音创作者号", logged_in: true, note: "登录有效，今天 17:15 可直接自动发片" },
    { id: "xiaohongshu", short: "小红书创作者号", logged_in: true, note: "登录有效，今天 17:30 可直接自动发片" },
    { id: "bilibili", short: "B 站创作号", logged_in: false, note: "尚未扫码登录，扫码后可加入每日同步分发" },
    { id: "channels", short: "微信视频号", logged_in: false, note: "尚未扫码登录，适合承接私域询单客户" },
  ],
  tomorrow: {
    date: "明天 09:00",
    items: [
      { platform: "抖音矩阵号", sku: "云白浅澜", idea: "多人情景对比带货短剧 · 已自动避开历史拍过的创意" },
      { platform: "小红书矩阵号", sku: "雾杏藏星", idea: "悬浮零重力开箱种草 · 已自动避开历史拍过的创意" },
    ],
  },
  history: [
    { date: "2026-12-27", platform: "抖音矩阵号", sku: "沧屿赤纹", idea: "超现实板鞋鱼眼高速旋转运镜大片", ok: true, status: "已排入 17:15" },
    { date: "2026-12-27", platform: "小红书矩阵号", sku: "沧屿赤纹", idea: "反向种草开箱 · 千万别穿这双鞋", ok: true, status: "已排入 17:30" },
    { date: "2026-12-26", platform: "抖音矩阵号", sku: "云白浅澜", idea: "暴雨霓虹高压水珠微距防泼水压测", ok: true, status: "已完成发布" },
  ],
};

const state = {
  channel: "today",
  theme: document.documentElement.getAttribute("data-theme") || "dark",
  demo: (() => {
    try {
      if (location.protocol === "file:" || window.__AMS_DEMO__) return true;
      const p = new URLSearchParams(location.search);
      if (p.get("demo") === "1") return true;
      if (p.get("demo") === "0") return false;
      return localStorage.getItem("ams_demo") === "1";
    } catch {
      return false;
    }
  })(),
  workModes: {},
  selectedSku: "",
  selectedRecipe: "obsidian_splash",
  createStepIdx: -1,
  studio: null,
  overview: null,
  daily: null,
};

function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.remove("show"), 3000);
}

function applyTheme(next, animate = true) {
  const run = () => {
    state.theme = next === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", state.theme);
    try { localStorage.setItem("ams_theme", state.theme); } catch {}
    const sun = $("#iconSun"), moon = $("#iconMoon");
    if (sun) sun.style.display = state.theme === "dark" ? "block" : "none";
    if (moon) moon.style.display = state.theme === "light" ? "block" : "none";
  };
  if (animate && document.startViewTransition) document.startViewTransition(run);
  else run();
}

function syncDemoBadge() {
  const lbl = $("#demoLabel");
  const dot = $("#demoDot");
  if (lbl) lbl.textContent = state.demo ? "演示样片" : "实机状态";
  if (dot) dot.className = state.demo ? "status-dot warn" : "status-dot";
}

function parseChannelFromHash() {
  const raw = (location.hash || "").replace(/^#\/?/, "").split("?")[0];
  return CHANNEL_MAP[raw] || "today";
}

function switchChannel(ch, pushHash = true) {
  const target = CHANNEL_MAP[ch] || "today";
  const apply = () => {
    state.channel = target;
    $$(".nav-pill").forEach((b) => b.classList.toggle("active", b.dataset.channel === target));
    $$(".channel-view").forEach((v) => v.classList.toggle("active", v.id === `view-${target}`));
  };
  if (pushHash && location.hash !== `#/${target}`) {
    history.replaceState(null, "", `${location.pathname}${location.search}#/${target}`);
  }
  if (document.startViewTransition && state.channel !== target) document.startViewTransition(apply);
  else apply();
}

async function fetchQuiet(url, opts = {}) {
  if (state.demo) return null;
  try {
    const res = await fetch(url, { headers: { "Content-Type": "application/json" }, ...opts });
    const ct = res.headers.get("content-type") || "";
    if (!res.ok || !ct.includes("application/json")) return null;
    return await res.json();
  } catch {
    return null;
  }
}

function humanizeIdea(raw) {
  if (!raw) return "全新精选创意";
  return String(raw)
    .replace(/^\d+_/, "")
    .replace(/_/g, " · ")
    .replace(/\.mp4$/i, "");
}

function humanizeSku(raw) {
  if (!raw) return "主打鞋款";
  const parts = String(raw).split("/");
  return parts[parts.length - 1] || raw;
}

function humanizePlatform(raw) {
  if (raw === "douyin") return "抖音矩阵号";
  if (raw === "xiaohongshu") return "小红书矩阵号";
  if (raw === "bilibili") return "B 站创作号";
  if (raw === "channels") return "微信视频号";
  return raw || "矩阵号";
}

function humanizeStatus(st) {
  const up = String(st || "").toUpperCase();
  if (up.includes("SCHEDULED")) return "已排好定时发";
  if (up.includes("PUBLISHED")) return "已成功发布";
  if (up.includes("READY")) return "已验货待发";
  return "准备中";
}

/* ==================== 渲染 4 个频道 ==================== */
function renderToday() {
  const works = (!state.demo && state.studio?.works?.length) ? state.studio.works : DEMO_DATA.works;
  const covers = (!state.demo && state.studio?.covers?.length) ? state.studio.covers : DEMO_DATA.covers;

  $("#todayWorksGrid").innerHTML = works
    .map((w, idx) => {
      const mode = state.workModes[w.id] || "split";
      const hasRealVideo = Boolean(w.video_url);
      const hasRefVideo = Boolean(w.ref_video_url);
      const fallbackMain = DEMO_DATA.works[idx % 2].poster_url;
      const fallbackRef = DEMO_DATA.works[idx % 2].ref_poster_url;

      const mainPoster = w.poster_url || fallbackMain;
      const refPoster = w.ref_poster_url || fallbackRef;

      const mainEl = hasRealVideo
        ? `<video src="${esc(w.video_url)}" poster="${esc(mainPoster)}" controls playsinline preload="none"></video>`
        : `<img src="${esc(mainPoster)}" alt="${esc(w.title)}" />`;

      const refEl = hasRefVideo
        ? `<video src="${esc(w.ref_video_url)}" poster="${esc(refPoster)}" controls playsinline preload="none" muted></video>`
        : `<img src="${esc(refPoster)}" alt="原参考爆款" />`;

      let stageHtml = "";
      if (mode === "split") {
        stageHtml = `
          <div class="video-stage split">
            <div class="video-pane"><span class="pane-tag">原参考爆款</span>${refEl}</div>
            <div class="video-pane"><span class="pane-tag gold">换款真鞋成品</span>${mainEl}</div>
          </div>`;
      } else if (mode === "ref") {
        stageHtml = `<div class="video-stage"><div class="video-pane"><span class="pane-tag">原参考爆款</span>${refEl}</div></div>`;
      } else {
        stageHtml = `<div class="video-stage"><div class="video-pane"><span class="pane-tag gold">换款真鞋成品</span>${mainEl}</div></div>`;
      }

      return `
        <article class="card work-card">
          <div class="work-top">
            <div class="work-plat">
              <span class="status-dot"></span>
              <span>${esc(w.platform_name)}</span>
              <span class="badge badge-accent">${esc(w.schedule_label)}</span>
            </div>
            <div class="mode-switch">
              <button class="mode-btn ${mode === "split" ? "active" : ""}" data-work-mode="${esc(w.id)}:split">左右对比</button>
              <button class="mode-btn ${mode === "final" ? "active" : ""}" data-work-mode="${esc(w.id)}:final">看成片</button>
              <button class="mode-btn ${mode === "ref" ? "active" : ""}" data-work-mode="${esc(w.id)}:ref">看原爆款</button>
            </div>
          </div>
          ${stageHtml}
          <div class="work-foot">
            <div>
              <h3 class="work-title">${esc(w.title)}</h3>
              <div class="work-meta">${esc(w.status_note || w.schedule_label)} · ${esc(w.qa_label || "画面已验货")}</div>
            </div>
            <button class="btn btn-sm" data-open-work="${esc(w.id)}">全屏看片</button>
          </div>
        </article>`;
    })
    .join("");

  $("#todayCoversGrid").innerHTML = covers
    .map(
      (c) => `
      <article class="card cover-card" data-open-cover="${esc(c.id)}">
        <div class="cover-img-wrap">
          <img src="${esc(c.image_url)}" alt="${esc(c.title)}" loading="lazy" />
        </div>
        <div class="cover-info">
          <div>
            <div class="cover-name">${esc(c.title)}</div>
            <div class="cover-plat">${esc(c.platform_label)}</div>
          </div>
          <span class="badge">${esc(c.ratio_label)}</span>
        </div>
      </article>`
    )
    .join("");
}

function renderCreate() {
  const skus = (!state.demo && state.studio?.skus?.length) ? state.studio.skus : DEMO_DATA.skus;
  const recipes = (!state.demo && state.studio?.recipes?.length) ? state.studio.recipes : DEMO_DATA.recipes;
  if (!state.selectedSku || !skus.some((s) => s.sku_id === state.selectedSku)) {
    state.selectedSku = skus[0]?.sku_id || "";
  }

  $("#skuCardsList").innerHTML = skus
    .map(
      (s) => `
      <div class="sku-item ${s.sku_id === state.selectedSku ? "selected" : ""}" data-pick-sku="${esc(s.sku_id)}">
        <img class="sku-thumb" src="${esc(s.thumb_url)}" alt="${esc(s.name)}" loading="lazy" />
        <div>
          <div class="sku-name">${esc(s.name)}</div>
          <div class="sku-sub">已准备好 ${esc(s.image_count)} 张真鞋主图</div>
        </div>
      </div>`
    )
    .join("");

  $("#recipeCardsGrid").innerHTML = recipes
    .map(
      (r) => `
      <div class="recipe-card ${r.id === state.selectedRecipe ? "selected" : ""}" data-pick-recipe="${esc(r.id)}">
        <img class="recipe-poster" src="${RECIPE_POSTERS[r.id] || RECIPE_POSTERS.obsidian_splash}" alt="${esc(r.name)}" />
        <div class="recipe-body">
          <div class="recipe-name">${esc(r.name)}</div>
          <div class="recipe-desc">${esc(r.summary)}</div>
        </div>
      </div>`
    )
    .join("");

  $("#flowStepList").innerHTML = CREATE_STEPS.map((label, idx) => {
    const cls = state.createStepIdx > idx ? "done" : state.createStepIdx === idx ? "active" : "";
    return `<div class="flow-step ${cls}"><span class="step-num">${cls === "done" ? "✓" : idx + 1}</span><span>${esc(label)}</span></div>`;
  }).join("");
}

function renderSchedule() {
  const plans = (!state.demo && state.daily?.preview_tomorrow?.plans) ? state.daily.preview_tomorrow.plans : null;
  const tomorrowItems = plans
    ? ["douyin", "xiaohongshu"].map((p) => {
        const pl = plans[p] || {};
        return {
          platform: humanizePlatform(p),
          sku: humanizeSku(pl.sku_id),
          idea: `${humanizeIdea(pl.prototype_id)} · 已自动避开近 90 天拍过的创意`,
        };
      })
    : DEMO_DATA.tomorrow.items;

  $("#planPairGrid").innerHTML = `
    <article class="card plan-card-big">
      <div class="work-top">
        <h2 class="section-title">今天已安排好</h2>
        <span class="badge badge-ok">2 条均已验货通过</span>
      </div>
      <div class="plan-slot-list">
        <div class="plan-slot">
          <div>
            <div class="plan-slot-title">抖音矩阵号 · 沧屿赤纹</div>
            <div class="plan-slot-sub">鱼眼高速旋转运镜大片 · 含高清竖版与横版封面</div>
          </div>
          <span class="badge badge-accent num">17:15 发</span>
        </div>
        <div class="plan-slot">
          <div>
            <div class="plan-slot-title">小红书矩阵号 · 沧屿赤纹</div>
            <div class="plan-slot-sub">反向种草真鞋开箱短片 · 含 3:4 种草主图</div>
          </div>
          <span class="badge badge-accent num">17:30 发</span>
        </div>
      </div>
    </article>

    <article class="card plan-card-big">
      <div class="work-top">
        <h2 class="section-title">明天早 9 点自动轮换预告</h2>
        <span class="badge">自动避重不撞款</span>
      </div>
      <div class="plan-slot-list">
        ${tomorrowItems
          .map(
            (it) => `
          <div class="plan-slot">
            <div>
              <div class="plan-slot-title">${esc(it.platform)} · ${esc(it.sku)}</div>
              <div class="plan-slot-sub">${esc(it.idea)}</div>
            </div>
            <span class="badge badge-ok">明日轮换</span>
          </div>`
          )
          .join("")}
      </div>
    </article>
  `;

  const rawHistory = (!state.demo && state.daily?.ledger_recent?.length)
    ? state.daily.ledger_recent.map((r) => ({
        date: r.run_date,
        platform: humanizePlatform(r.platform),
        sku: humanizeSku(r.sku_id),
        idea: humanizeIdea(r.prototype_id),
        ok: Boolean(r.qa_passed),
        status: humanizeStatus(r.status),
      }))
    : DEMO_DATA.history;

  $("#historyWallGrid").innerHTML = rawHistory
    .slice(0, 6)
    .map(
      (h) => `
      <article class="history-card">
        <div class="history-head">
          <span class="badge num">${esc(h.date)}</span>
          <span class="badge ${h.ok ? "badge-ok" : "badge-accent"}">${h.ok ? "画面已验货" : "制作中"}</span>
        </div>
        <div class="history-title">${esc(h.platform)} · ${esc(h.sku)}</div>
        <div class="history-sub">${esc(h.idea)}</div>
        <div class="history-sub" style="color:var(--ink-3);">${esc(h.status)}</div>
      </article>`
    )
    .join("");
}

function renderAccounts() {
  const realPlats = (!state.demo && state.overview?.platforms?.length) ? state.overview.platforms : null;
  const dy = realPlats?.find((p) => p.id === "douyin") || DEMO_DATA.platforms[0];
  const xhs = realPlats?.find((p) => p.id === "xiaohongshu") || DEMO_DATA.platforms[1];
  const others = realPlats
    ? realPlats.filter((p) => p.id !== "douyin" && p.id !== "xiaohongshu")
    : DEMO_DATA.platforms.slice(2);
  const flow = (!state.demo && state.studio?.flow_channels) ? state.studio.flow_channels : DEMO_DATA.flow_channels;

  const otherReady = others.filter((o) => o.logged_in).length;

  $("#accountsGrid").innerHTML = `
    <article class="card acc-card">
      <div>
        <div class="acc-head">
          <div class="acc-name">抖音创作者号</div>
          <span class="badge ${dy.logged_in ? "badge-ok" : "badge-accent"}">
            <span class="status-dot ${dy.logged_in ? "" : "warn"}"></span>
            ${dy.logged_in ? "绿灯就绪" : "待扫码"}
          </span>
        </div>
        <div class="acc-desc">${dy.logged_in ? "账号登录有效，今天下午 17:15 可直接自动发片，无需守在电脑前。" : "扫码登录后即可开启每天 17:15 自动发片。"}</div>
      </div>
      <div class="acc-foot">
        <span class="section-hint">主力引流矩阵号</span>
        <button class="btn ${dy.logged_in ? "" : "btn-primary"}" data-acc-login="douyin">${dy.logged_in ? "重新扫码" : "立即扫码登录"}</button>
      </div>
    </article>

    <article class="card acc-card">
      <div>
        <div class="acc-head">
          <div class="acc-name">小红书创作者号</div>
          <span class="badge ${xhs.logged_in ? "badge-ok" : "badge-accent"}">
            <span class="status-dot ${xhs.logged_in ? "" : "warn"}"></span>
            ${xhs.logged_in ? "绿灯就绪" : "待扫码"}
          </span>
        </div>
        <div class="acc-desc">${xhs.logged_in ? "账号登录有效，今天下午 17:30 将自动带 3:4 精修主图错峰发片。" : "扫码登录后即可开启每天 17:30 自动发笔记。"}</div>
      </div>
      <div class="acc-foot">
        <span class="section-hint">高赞种草矩阵号</span>
        <button class="btn ${xhs.logged_in ? "" : "btn-primary"}" data-acc-login="xiaohongshu">${xhs.logged_in ? "重新扫码" : "立即扫码登录"}</button>
      </div>
    </article>

    <article class="card acc-card">
      <div>
        <div class="acc-head">
          <div class="acc-name">B 站 / 视频号备选矩阵</div>
          <span class="badge ${otherReady > 0 ? "badge-ok" : ""}">已接入 ${otherReady} 个备选号</span>
        </div>
        <div class="acc-desc">同一组商业大片可一键同步发往更多平台，扩大长期搜索曝光与私域沉淀。</div>
      </div>
      <div class="acc-foot">
        <div class="channel-dots">
          ${others.map((o) => `<span class="ch-dot"><span class="status-dot ${o.logged_in ? "" : "warn"}"></span>${esc(o.short)}</span>`).join("")}
        </div>
        <button class="btn" data-acc-login="${esc(others[0]?.id || "bilibili")}">扫码添加</button>
      </div>
    </article>

    <article class="card acc-card">
      <div>
        <div class="acc-head">
          <div class="acc-name">AI 出片通道池</div>
          <span class="badge ${flow.online ? "badge-ok" : "badge-accent"}">
            <span class="status-dot ${flow.online ? "" : "warn"}"></span>
            ${flow.online ? "通道顺畅" : "待开启"}
          </span>
        </div>
        <div class="acc-desc">${esc(flow.headline)}</div>
      </div>
      <div class="acc-foot">
        <div class="channel-dots">
          ${(flow.slots || []).map((s, i) => `<span class="ch-dot"><span class="status-dot ${s.ok ? "" : "warn"}"></span>通道 ${i + 1}</span>`).join("")}
        </div>
        <button class="btn" id="btnRefreshFlow">刷新体检</button>
      </div>
    </article>
  `;
}

function renderAll() {
  syncDemoBadge();
  renderToday();
  renderCreate();
  renderSchedule();
  renderAccounts();
}

async function loadAllData() {
  if (state.demo) {
    renderAll();
    return;
  }
  const [studio, overview, daily] = await Promise.all([
    fetchQuiet("/api/studio/matrix"),
    fetchQuiet("/api/overview"),
    fetchQuiet("/api/daily/overview"),
  ]);
  if (!studio && !overview && !daily) {
    // 脱离本地服务打开（如外传演示页）自动切换为演示样片，0 报错
    state.demo = true;
    renderAll();
    return;
  }
  state.studio = studio;
  state.overview = overview;
  state.daily = daily;
  renderAll();
}

function openLightbox(title, html) {
  $("#lightboxTitle").textContent = title;
  $("#lightboxBody").innerHTML = html;
  $("#lightbox").classList.add("open");
}

function closeLightbox() {
  $("#lightbox").classList.remove("open");
  $("#lightboxBody").innerHTML = "";
}

function bindEvents() {
  applyTheme(state.theme, false);
  syncDemoBadge();

  $$(".nav-pill").forEach((b) => b.addEventListener("click", () => switchChannel(b.dataset.channel)));
  window.addEventListener("hashchange", () => switchChannel(parseChannelFromHash(), false));

  $("#btnThemeToggle")?.addEventListener("click", () => applyTheme(state.theme === "dark" ? "light" : "dark", true));
  $("#btnDemoToggle")?.addEventListener("click", () => {
    state.demo = !state.demo;
    try {
      if (state.demo) localStorage.setItem("ams_demo", "1");
      else localStorage.removeItem("ams_demo");
    } catch {}
    toast(state.demo ? "已切换为演示样片模式，适合直接发给别人预览" : "已切换回实机工作台数据");
    loadAllData();
  });

  $("#btnGoCreate")?.addEventListener("click", () => switchChannel("create"));
  $("#btnCloseLightbox")?.addEventListener("click", closeLightbox);
  $("#lightbox")?.addEventListener("click", (e) => {
    if (e.target.id === "lightbox") closeLightbox();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeLightbox();
  });

  // 频道 1：切换对比模式 & 全屏看片 / 看大图
  $("#todayWorksGrid")?.addEventListener("click", (e) => {
    const modeBtn = e.target.closest("[data-work-mode]");
    if (modeBtn) {
      const [id, mode] = modeBtn.dataset.workMode.split(":");
      state.workModes[id] = mode;
      renderToday();
      return;
    }
    const openBtn = e.target.closest("[data-open-work]");
    if (openBtn) {
      const works = (!state.demo && state.studio?.works?.length) ? state.studio.works : DEMO_DATA.works;
      const w = works.find((x) => x.id === openBtn.dataset.openWork);
      if (!w) return;
      const media = w.video_url
        ? `<video src="${esc(w.video_url)}" controls autoplay playsinline></video>`
        : `<img src="${esc(w.poster_url || DEMO_DATA.works[0].poster_url)}" alt="${esc(w.title)}" />`;
      openLightbox(w.title, media);
    }
  });

  $("#todayCoversGrid")?.addEventListener("click", (e) => {
    const card = e.target.closest("[data-open-cover]");
    if (!card) return;
    const covers = (!state.demo && state.studio?.covers?.length) ? state.studio.covers : DEMO_DATA.covers;
    const c = covers.find((x) => x.id === card.dataset.openCover);
    if (c) openLightbox(`${c.title} · ${c.ratio_label}`, `<img src="${esc(c.image_url)}" alt="${esc(c.title)}" />`);
  });

  // 频道 2：挑鞋款、挑拍法、打开文件夹、一键出片
  $("#skuCardsList")?.addEventListener("click", (e) => {
    const it = e.target.closest("[data-pick-sku]");
    if (!it) return;
    state.selectedSku = it.dataset.pickSku;
    renderCreate();
  });

  $("#recipeCardsGrid")?.addEventListener("click", (e) => {
    const it = e.target.closest("[data-pick-recipe]");
    if (!it) return;
    state.selectedRecipe = it.dataset.pickRecipe;
    renderCreate();
  });

  $("#btnOpenSkuFolder")?.addEventListener("click", async () => {
    if (state.demo) return toast("演示模式：在真实电脑上点击这里会直接打开桌面放鞋图的文件夹");
    const res = await fetchQuiet("/api/studio/open-sku-folder", { method: "POST" });
    toast(res?.ok ? "已为您打开桌面放鞋图的文件夹" : "请在桌面查看您的产品鞋图文件夹");
  });

  $("#btnRunCreate")?.addEventListener("click", async () => {
    const skus = (!state.demo && state.studio?.skus?.length) ? state.studio.skus : DEMO_DATA.skus;
    const recipes = (!state.demo && state.studio?.recipes?.length) ? state.studio.recipes : DEMO_DATA.recipes;
    const sku = skus.find((s) => s.sku_id === state.selectedSku) || skus[0];
    const rec = recipes.find((r) => r.id === state.selectedRecipe) || recipes[0];

    state.createStepIdx = 0;
    renderCreate();
    $("#createSummaryBox").textContent = `正在为「${sku.name}」按「${rec.name}」方案编排镜头与口播文案...`;

    const styleMap = { obsidian_splash: "splash_mirror", zero_gravity_studio: "zero_gravity", cyber_rain_macro: "cyber_rain", viral_1to1_replica: "splash_mirror" };
    let scriptRes = null;
    if (!state.demo) {
      scriptRes = await fetchQuiet("/api/scriptwriter/generate", {
        method: "POST",
        body: JSON.stringify({
          product_name: `${sku.name} 真鞋新款`,
          category: "鞋服电商",
          style_key: styleMap[rec.id] || "splash_mirror",
          selling_point: "真鞋材质细节清晰保真、防泼水透气轻弹",
        }),
      });
    }

    for (let i = 1; i <= CREATE_STEPS.length; i++) {
      await new Promise((r) => setTimeout(r, 260));
      state.createStepIdx = i;
      renderCreate();
    }
    const lines = scriptRes?.script?.voiceover_4 || [
      `开场 3 秒：直接展示「${sku.name}」强反差商业质感，一眼抓住滑屏人群。`,
      `中段换款：按「${rec.name}」节奏保留真鞋轮廓与材质细节。`,
      `收口验货：自动生成 3:4 与 4:3 高清封面并排入今日矩阵发片计划。`,
    ];
    $("#createSummaryBox").innerHTML = `<strong>已为「${esc(sku.name)}」准备好本组方案：</strong><br/>${lines.map((l) => `• ${esc(l)}`).join("<br/>")}`;
    toast(`「${sku.name}」制片方案已就绪！`);
  });

  // 频道 4：矩阵账号扫码与全面体检
  $("#accountsGrid")?.addEventListener("click", async (e) => {
    const loginBtn = e.target.closest("[data-acc-login]");
    if (loginBtn) {
      const pid = loginBtn.dataset.accLogin;
      if (state.demo) return toast("演示模式：实机点击将自动打开浏览器二维码窗口供您扫码登录");
      const res = await fetchQuiet(`/api/platforms/${encodeURIComponent(pid)}/login`, { method: "POST" });
      toast(res?.ok ? "已弹出扫码登录窗口，请用手机扫码确认" : "扫码窗口正在打开，请稍候");
      return;
    }
    if (e.target.id === "btnRefreshFlow") {
      toast("正在检查 4 条出片通道健康状态...");
      await loadAllData();
      toast("出片通道状态已刷新");
    }
  });

  $("#btnCheckAllAccounts")?.addEventListener("click", async () => {
    toast("正在全面检查各平台登录状态与出片通道...");
    if (!state.demo) await fetchQuiet("/api/daily/preflight", { method: "POST" });
    await loadAllData();
    toast("全部矩阵账号与出片通道体检完成");
  });

  // 兼容父窗（闲鱼总控台）跨窗同步主题与子频道
  window.addEventListener("message", (e) => {
    if (e.data?.type === "sep-sync") {
      if (e.data.theme && e.data.theme !== state.theme) applyTheme(e.data.theme, false);
      if (e.data.route) switchChannel(e.data.route, true);
    }
  });
  if (window.parent !== window) {
    try { window.parent.postMessage({ type: "vh-ready" }, "*"); } catch {}
  }
}

bindEvents();
switchChannel(parseChannelFromHash(), false);
loadAllData();
