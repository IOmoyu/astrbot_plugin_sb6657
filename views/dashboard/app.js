const bridge = window.AstrBotPluginView || window.AstrBotPluginPage;
const isPreview = !bridge;
const PLACEHOLDERS = "可用：{platform} 平台、{url} 链接、{room_name} 标题、{owner} 主播";
const FIELDS = [
  { bucket: "cfg-live", key: "live_notify_enabled_global", kind: "bool", title: "总开关", hint: "" },
  { bucket: "cfg-live", key: "live_notify_message", kind: "textarea", title: "开播文案", hint: PLACEHOLDERS, wide: true },
  { bucket: "cfg-meme", key: "meme_push_enabled_global", kind: "bool", title: "自动推梗", hint: "" },
  { bucket: "cfg-meme", key: "danmaku_meme_push_enabled", kind: "bool", title: "高频弹幕", hint: "" },
  { bucket: "cfg-daily", key: "daily_top_enabled", kind: "bool", title: "每日高位", hint: "" },
  { bucket: "cfg-daily", key: "daily_top_time", kind: "text", title: "推送时间", hint: "北京时间 HH:MM" },
  { bucket: "cfg-cards", key: "map_end_push_enabled", kind: "bool", title: "单图/终局卡", hint: "" },
  { bucket: "cfg-cards", key: "watch_card_push_enabled", kind: "bool", title: "开播在看卡", hint: "" },
  { bucket: "cfg-highlight", key: "highlight_push_enabled", kind: "bool", title: "斗鱼看点", hint: "" },
  { bucket: "cfg-highlight", key: "highlight_listen_without_monitor", kind: "bool", title: "未盯场也听看点", hint: "" },
  { bucket: "adv-poll", key: "live_poll_sec", kind: "number", title: "开播轮询（秒）", hint: "≥ 60", step: 1, min: 60 },
  { bucket: "adv-poll", key: "external_score_poll_sec", kind: "number", title: "赛程刷新（秒）", hint: "≥ 60", step: 1, min: 60 },
  { bucket: "adv-poll", key: "meme_push_poll_sec", kind: "number", title: "拉新梗间隔（秒）", hint: "≥ 60", step: 1, min: 60 },
  { bucket: "adv-poll", key: "highlight_poll_sec", kind: "number", title: "看点复查（秒）", hint: "≥ 30", step: 1, min: 30 },
  { bucket: "adv-ttl", key: "tonight_override_ttl_sec", kind: "number", title: "手动锁定有效期（秒）", hint: "≥ 3600", step: 1, min: 3600 },
  { bucket: "adv-ttl", key: "onair_await_sec", kind: "number", title: "选场等待（秒）", hint: "≥ 60", step: 1, min: 60 },
  { bucket: "adv-ttl", key: "live_notify_cooldown_sec", kind: "number", title: "开播提醒冷却（秒）", hint: "", step: 1, min: 0 },
  { bucket: "adv-score", key: "external_score_enabled", kind: "bool", title: "启用赛事数据", hint: "" },
  { bucket: "adv-score", key: "external_score_provider", kind: "select", title: "赛事来源", hint: "", options: [
    { value: "auto", label: "自动（优先 Key，默认 Liquipedia）" },
    { value: "liquipedia", label: "Liquipedia（免 Key · 含单图比分）" },
    { value: "pandascore", label: "PandaScore（需 Key · 仅终局）" },
    { value: "none", label: "关闭" },
  ] },
  { bucket: "adv-score", key: "pandascore_api_key", kind: "password", title: "PandaScore API Key", hint: "可选，留空自动使用 Liquipedia" },
  { bucket: "adv-rooms", key: "live_platforms", kind: "text", title: "检测平台", hint: "douyu,douyin" },
  { bucket: "adv-rooms", key: "douyu_room_id", kind: "text", title: "斗鱼房间号", hint: "" },
  { bucket: "adv-rooms", key: "douyu_rid", kind: "text", title: "斗鱼房间 ID", hint: "" },
  { bucket: "adv-rooms", key: "douyin_web_rid", kind: "text", title: "抖音房间号", hint: "" },
  { bucket: "adv-rooms", key: "douyin_sec_uid", kind: "text", title: "抖音主播标识", hint: "" },
  { bucket: "adv-more", key: "offline_notify_message", kind: "textarea", title: "下播文案", hint: PLACEHOLDERS, wide: true },
  { bucket: "adv-more", key: "meme_push_message", kind: "textarea", title: "推梗文案", hint: "{text}", wide: true },
  { bucket: "adv-more", key: "danmaku_meme_message", kind: "textarea", title: "高频弹幕文案", hint: "{text}", wide: true },
  { bucket: "adv-more", key: "danmaku_meme_window_sec", kind: "number", title: "弹幕窗口（秒）", hint: "60–180", step: 1, min: 60, max: 180 },
  { bucket: "adv-more", key: "danmaku_meme_min_count", kind: "number", title: "最少出现次数", hint: "3–50", step: 1, min: 3, max: 50 },
  { bucket: "adv-more", key: "danmaku_meme_min_senders", kind: "number", title: "最少发送人数", hint: "2–30", step: 1, min: 2, max: 30 },
  { bucket: "adv-more", key: "danmaku_meme_min_interval_sec", kind: "number", title: "高频弹幕间隔（秒）", hint: "30–600", step: 1, min: 30, max: 600 },
  { bucket: "adv-more", key: "danmaku_meme_max_per_hour", kind: "number", title: "高频弹幕每小时上限", hint: "1–30", step: 1, min: 1, max: 30 },
  { bucket: "adv-more", key: "meme_push_min_interval_sec", kind: "number", title: "推梗最小间隔（秒）", hint: "≥ 30", step: 1, min: 30 },
  { bucket: "adv-more", key: "meme_push_max_per_hour", kind: "number", title: "推梗每小时上限", hint: "", step: 1, min: 1 },
  { bucket: "adv-more", key: "meme_push_max_batch", kind: "number", title: "每轮推梗上限", hint: "1–3", step: 1, min: 1, max: 3 },
  { bucket: "adv-more", key: "meme_push_prefer_submit", kind: "bool", title: "优先推投稿梗", hint: "" },
  { bucket: "adv-more", key: "player_stats_enabled", kind: "bool", title: "图卡附选手数据", hint: "" },
  { bucket: "adv-more", key: "cjk_font_path", kind: "text", title: "中文字体路径", hint: "留空自动探测", wide: true },
];
const BUCKETS = [...new Set(FIELDS.map((f) => f.bucket))];
const COMMAND_GROUPS = [ { title: "比赛", items: [ ["6657", "回一张小卡：当前比分和最常用的三条指令"], ["6657 比分 / 6657 赛况", "当前比赛的赛况图卡；后面加队名可查指定的比赛，如 6657 赛况 G2"],
["6657 换 队名", "认错场时换成另一场；简称、外号都行（小蜜蜂、黑豹、NaVi）"], ["6657 第二场", "发出赛事列表后，直接选第几场"], ], }, { title: "开播与推送", items: [ ["6657 开播提醒 开 / 关", "本群开关开播、下播提醒"],
["6657 开播", "斗鱼和抖音现在开没开播（兼容 6657 开播状态）"], ["6657 推梗 关", "本群不再自动推梗（默认是开的）"], ["6657 推梗 开", "重新打开本群的自动推梗"], ], }, { title: "烂梗与榜单", items: [
["6657 1-5", "随机来 1 到 5 条"], ["6657 new", "最新一条"], ["6657 tag 名字", "按标签取前 5 条"], ["6657 搜 关键词", "按关键词搜索烂梗（兼容 6657 搜烂梗）"], ["6657 热门 / 热榜 / 烂榜 / 梗师榜", "各类榜单"],
["6657 大赛 / 6657 进行中", "赛事列表"], ], }, { title: "赛程、竞猜与互动（v1.0.0 Pro）", items: [ ["6657 赛程", "生成 CS2 重点赛程图卡"], ["6657 梗图 [关键词|热门]", "生成单条烂梗视觉卡片"],
["6657 热度 / 战报", "实时弹幕流速与高频热词 Top 5 战报卡"], ["高频开赛 5 分钟内直接回 1/2 或队名", "免前缀静默记票并贴 👌，5 分钟后自动封盘出图"], ["6657 竞猜榜", "查看本群命中榜与反向榜"],
["6657 关注 队名 / 取关 队名", "订阅主队开赛提醒（发 6657 关注 查看列表）"], ["6657 查队 队名", "查询战队外号与近期赛程"], ["6657 模式 低频/均衡/高频", "一键切换本群观赛推送风格"],
["6657 静音 30 / 解除静音", "临时暂停自动推送（默认 60 分钟）"], ["6657 新手 / 6657 体检", "10 秒上手小卡 / 一键自检排障"], ], }, { title: "帮助", items: [["6657 help", "完整指令表和 tag 列表"]], }, ];
const CARD_KINDS = [
  { kind: "match", title: "赛况卡", desc: "6657 赛况 · 含 BP 选图" },
  { kind: "series_end", title: "系列终局卡", desc: "终局 + 弹幕高光 + 下一场" },
  { kind: "schedule", title: "赛程卡", desc: "6657 赛程" },
  { kind: "meme", title: "单条梗卡", desc: "6657 梗图" },
  { kind: "daily_top", title: "今日高位", desc: "每日热榜" },
  { kind: "help", title: "帮助小卡", desc: "6657" },
];
const DEBUG_OPS = [ { action: "match_card", name: "赛况预览", button: "生成赛况预览", arg: { placeholder: "队名，不填看在看的比赛" } },
{ action: "switch", name: "换场", button: "换场", arg: { placeholder: "队名，或「第二场」", required: true } },
{ action: "meme_push_preview", name: "推一条梗预览", button: "看下一条会推什么" }, { action: "live_status", name: "开播状态检查", button: "检查开播状态" }, ];
const SEND_WHAT = { match_card: "赛况卡", schedule_card: "赛程卡", recap_card: "热度战报卡", meme_card: "单条梗卡", prediction_card: "竞猜支持率卡", welcome_card: "10秒上手卡",
live_status: "开播状态", help: "帮助小卡", daily_top: "今日高位", meme_push_preview: "一条梗", random_1: "随机 1 条梗", random_2: "随机 2 条梗", random_3: "随机 3 条梗",
random_4: "随机 4 条梗", random_5: "随机 5 条梗", meme_new: "最新一条梗", hot_24h: "热门", stale_hot: "热榜", stale_rank: "烂榜", growth_rank: "梗师榜", match_list: "大赛列表",
in_progress: "进行中赛事", };
let lastConfigSnapshot = "";
let previewState = "off";
let previewStatus = null;
let previewConfig = null;
let currentStatus = null;
let cardsLoaded = false;
function $(id) { return document.getElementById(id);
}
function escapeHtml(s) { return String(s)
.replaceAll("&", "&amp;")
.replaceAll("<", "&lt;")
.replaceAll(">", "&gt;")
.replaceAll('"', "&quot;");
}
function toast(msg, ok = true) { const el = $("toast");
el.textContent = msg;
el.className = "toast show " + (ok ? "is-ok" : "is-err");
clearTimeout(toast._t);
toast._t = setTimeout(() => el.classList.remove("show"), 3200);
}
function errText(e) { return String((e && e.message) || e || "出错了");
}
function setValue(el, text, cls) { el.textContent = text;
el.className = "status-value" + (cls ? " " + cls : "");
}
function renderLive(st) { const room = st.room || {};
const host = $("ov-live");
const rows = room.platforms && room.platforms.length ? room.platforms : [];
host.innerHTML = rows
.map((p) => { const cls = p.live === true ? "bg-green-lt" : p.live === false ? "bg-secondary-lt" : "bg-yellow-lt";
const title = p.live && p.title ? `<span class="platform-title" title="${escapeHtml(p.title)}">${escapeHtml(p.title)}</span>` : "";
return `<li><span class="platform-name">${escapeHtml(p.name)}</span><span class="badge ${cls}">${escapeHtml(p.text)}</span>${title}</li>`;
})
.join("");
if (!rows.length) host.innerHTML = '<li class="text-secondary">还没查到</li>';
}
function renderQuickLock(st) {
  const sel = $("ov-quick-lock");
  if (!sel) return;
  const w = st.watching || {};
  const opts = Array.isArray(st.quick_lock_options) ? st.quick_lock_options : [];
  const featured = opts.filter((o) => o.featured);
  const others = opts.filter((o) => !o.featured);
  let html = '<option value="auto">自动匹配（仅 S 级大赛）</option><option value="no_match">今日没在看比赛</option>';
  if (featured.length) {
    html += '<optgroup label="S 级大赛">' + featured.map((o) => `<option value="${escapeHtml(o.match_id)}">${escapeHtml(o.label)}</option>`).join("") + '</optgroup>';
  }
  if (others.length) {
    html += '<optgroup label="其他比赛">' + others.map((o) => `<option value="${escapeHtml(o.match_id)}">${escapeHtml(o.label)}</option>`).join("") + '</optgroup>';
  }
  sel.innerHTML = html;
  const cur = w.no_match ? "no_match" : (w.active && w.mode === "manual" && w.match_id ? w.match_id : "auto");
  sel.value = [...sel.options].some((o) => o.value === cur) ? cur : "auto";
}
function renderWatching(st) {
  const w = st.watching || {};
  const title = $("ov-watch-title");
  const modeBadge = $("ov-watch-mode");
  if (modeBadge) {
    if (w.no_match) { modeBadge.textContent = "今日暂停"; modeBadge.className = "badge bg-yellow-lt"; }
    else if (w.active && w.mode === "manual") { modeBadge.textContent = "已锁定"; modeBadge.className = "badge bg-blue-lt"; }
    else { modeBadge.textContent = "自动 · 仅 S 级"; modeBadge.className = "badge bg-secondary-lt"; }
  }
  renderQuickLock(st);
  if (w.no_match) {
    setValue(title, "今日没在看比赛", "is-standby");
    $("ov-watch-score").textContent = "";
    $("ov-watch-hint").textContent = "已暂停自动盯场 · 次日自动恢复";
    return;
  }
  if (!w.active) {
    setValue(title, "当前无 S 级大赛", "is-off");
    $("ov-watch-score").textContent = "";
    $("ov-watch-hint").textContent = w.next_s_text || "开播且有 S 级大赛时自动绑定";
    return;
  }
  setValue(title, (w.title || "—") + (w.source_attribution ? " · " + w.source_attribution : ""), "is-on");
  $("ov-watch-score").textContent = w.status === "upcoming" ? "" : (w.score || "");
  const bits = [];
  if (w.start_text) bits.push(w.start_text);
  if (w.status_text) bits.push(w.status_text);
  if (w.map_text) bits.push(w.map_text);
  if (w.bo) bits.push(w.bo);
  if (w.event) bits.push(w.event);
  $("ov-watch-hint").textContent = bits.join(" · ");
}
function renderStatus(st) { currentStatus = st;
if (st.version) $("page-version").textContent = "v" + st.version;
renderLive(st);
renderWatching(st);
const push = st.push || {};
setValue($("ov-push"), push.text || "—", push.state === "running" ? "is-on" : "is-standby");
$("ov-push-hint").textContent = push.hint || "";
const hl = st.highlight || {};
const hlCls = hl.state === "connected" ? "is-connected" : hl.state === "standby" ? "is-standby" : "is-off";
setValue($("ov-highlight"), hl.state_text || "—", hlCls);
$("ov-highlight-hint").textContent = hl.hint || "";
const dm = st.danmaku || {};
const dmCls = dm.state === "connected" ? "is-connected" : dm.state === "standby" ? "is-standby" : "is-off";
setValue($("ov-danmaku"), dm.state_text || "—", dmCls);
$("ov-danmaku-hint").textContent = dm.hint || "";
renderGroupTable(st.groups || []);
renderGroupSummary(st.groups || []);
refreshSendGroups();
}
function renderGroupSummary(rows) { const n = (f) => rows.filter(f).length;
const optOut = n((g) => g.meme_opted_out);
const items = [ ["开播提醒", `${n((g) => g.live_notify)} 个群`], ["自动推梗", `${n((g) => g.meme_push)} 个群` + (optOut ? `，${optOut} 个已退出` : "")],
["今日高位", `${n((g) => g.daily_top)} 个群`], ["终局卡", `${n((g) => g.cards && g.cards_active)} 个群`], ];
$("ov-groups").innerHTML = rows.length
? items.map(([k, v]) => `<div><dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd></div>`).join("")
: '<div class="text-secondary">还没有群，去「群设置」添加。</div>';
}
async function loadOverviewCard() { const img = $("ov-card-img");
const empty = $("ov-card-empty");
const note = $("ov-card-note");
empty.textContent = "正在生成赛况卡…";
empty.classList.remove("d-none");
try { const data = await apiPost("dashboard/cards/preview", { kind: "match" });
if (data.empty || data.sample || !(data.image_url || data.image_base64)) { img.removeAttribute("src");
img.classList.add("d-none");
empty.classList.remove("d-none");
empty.textContent = data.note || "现在没有在看的比赛";
note.textContent = "";
return;
}
img.src = cardSrc(data);
img.classList.remove("d-none");
empty.classList.add("d-none");
note.textContent = data.note || "";
} catch (e) { img.classList.add("d-none");
empty.classList.remove("d-none");
empty.textContent = "赛况卡暂时画不出来：" + errText(e);
note.textContent = "";
}
}
function cardSrc(data) { if (data.image_url) return data.image_url;
if (data.image_base64) return `data:${data.mime || "image/png"};base64,${data.image_base64}`;
throw new Error("没有拿到图片");
}
const GROUP_COLS = [ { field: "live_notify", label: "开播提醒" }, { field: "meme_push", label: "自动推梗" }, { field: "daily_top", label: "今日高位" },
{ field: "cards", label: "终局卡" }, ];
function groupCell(row, col) { const on = Boolean(row[col.field]);
let disabled = false;
let note = "";
if (col.field === "meme_push") { if (row.meme_opted_out) note = '<span class="badge bg-red-lt">已退出推梗</span>';
else if (on && row.meme_default) note = '<span class="cell-note is-muted">默认开</span>';
}
if (col.field === "cards" && !row.cards_active) { disabled = true;
note = '<span class="cell-note is-muted">先开提醒或推梗</span>';
}
const label = `群 ${row.group_id} ${col.label}`;
return `<td data-label="${col.label}"><div class="cell-sw"><label class="form-check form-switch m-0"><input class="form-check-input group-switch" type="checkbox" role="switch" data-gid="${escapeHtml(row.group_id)}" data-field="${col.field}" aria-label="${escapeHtml(label)}" ${on ? "checked" : ""} ${disabled ? "disabled" : ""} /></label>${note}</div></td>`;
}
function renderGroupTable(rows) { const body = $("group-rows");
if (!rows.length) { body.innerHTML = '<tr><td colspan="5"><p class="empty-note mb-0">还没有群。在下面输入 QQ 群号添加，或在群里发「6657 开播提醒 开」。</p></td></tr>';
return;
}
const qmap = (currentStatus && currentStatus.quiet_groups) || {};
body.innerHTML = rows
.map((r) => { const rem = Number(qmap[r.group_id] || 0);
const qCell = rem > 0
? `<td data-label="临时静音"><div class="d-flex align-items-center gap-1"><span class="badge bg-yellow-lt">剩 ${Math.max(1, Math.ceil(rem / 60))}分</span><button type="button" class="btn btn-sm btn-outline-secondary group-quiet-btn" data-gid="${escapeHtml(r.group_id)}" data-mins="0">解除</button></div></td>`
: `<td data-label="临时静音"><div class="d-flex align-items-center gap-1"><button type="button" class="btn btn-sm btn-outline-secondary group-quiet-btn" data-gid="${escapeHtml(r.group_id)}" data-mins="30">静音30m</button><button type="button" class="btn btn-sm btn-outline-secondary group-quiet-btn" data-gid="${escapeHtml(r.group_id)}" data-mins="60">1h</button></div></td>`;
const gmodes = (currentStatus && currentStatus.group_modes) || {};
const curMode = gmodes[r.group_id] || (currentStatus && currentStatus.active_preset) || "balanced";
const mCell = `<td data-label="模式"><select class="form-select form-select-sm group-mode-sel" style="min-width:86px" data-gid="${escapeHtml(r.group_id)}"><option value="low" ${curMode === "low" ? "selected" : ""}>低频</option><option value="balanced" ${curMode === "balanced" ? "selected" : ""}>均衡</option><option value="high" ${curMode === "high" ? "selected" : ""}>高频</option></select></td>`;
return `<tr data-gid="${escapeHtml(r.group_id)}"><th scope="row">${escapeHtml(r.group_id)}</th>${mCell}${GROUP_COLS.map((c) => groupCell(r, c)).join("")}${qCell}</tr>`;
})
.join("");
}
function parseGroupInput(raw) { const s = String(raw || "").trim();
if (/^\d{5,16}$/.test(s)) return s;
const m = s.match(/^[^:]+:GroupMessage:(\d{5,16})$/);
if (m) return m[1];
throw new Error("请输入有效的 QQ 群号（5-16位数字）或 GroupMessage UMO");
}
async function saveGroupSwitch(gid, field, enabled) { const result = await apiPost("dashboard/groups/update", { group_id: gid, field, enabled });
if (currentStatus && result.groups) { currentStatus.groups = result.groups;
renderStatus(currentStatus);
}
try { renderStatus(await apiGet("dashboard/status"));
} catch (_) { }
}
function bindGroupTable() { $("group-rows").addEventListener("change", async (ev) => { const input = ev.target.closest(".group-switch");
if (!input) return;
const row = input.closest("tr");
const gid = input.dataset.gid;
const field = input.dataset.field;
const next = input.checked;
row.classList.add("is-saving");
row.querySelectorAll("input").forEach((i) => (i.disabled = true));
try { await saveGroupSwitch(gid, field, next);
const col = GROUP_COLS.find((c) => c.field === field);
toast(`群 ${gid} · ${col ? col.label : ""}已${next ? "开" : "关"}`);
} catch (e) { toast(errText(e), false);
renderGroupTable((currentStatus && currentStatus.groups) || []);
}
});
$("group-add-form").addEventListener("submit", async (ev) => { ev.preventDefault();
try { const gid = parseGroupInput($("group-add-gid").value);
await saveGroupSwitch(gid, "live_notify", true);
$("group-add-gid").value = "";
toast(`已添加群 ${gid}`);
} catch (e) { toast(errText(e), false);
}
});
}
function fieldEl(def, value, configured = false) { const col = document.createElement("div");
col.className = def.wide ? "col-12 field-col" : "col-md-6 field-col";
col.dataset.key = def.key;
const label = document.createElement("label");
label.className = "form-label";
label.setAttribute("for", "field-" + def.key);
label.textContent = def.title;
col.appendChild(label);
if (def.kind === "bool") { const wrap = document.createElement("label");
wrap.className = "form-check form-switch";
const input = document.createElement("input");
input.className = "form-check-input";
input.type = "checkbox";
input.setAttribute("role", "switch");
input.id = "field-" + def.key;
input.name = def.key;
input.checked = Boolean(value);
const span = document.createElement("span");
span.className = "form-check-label";
span.textContent = input.checked ? "开" : "关";
input.addEventListener("change", () => { span.textContent = input.checked ? "开" : "关";
instantSaveBool(def, input, span);
});
wrap.appendChild(input);
wrap.appendChild(span);
col.appendChild(wrap);
} else if (def.kind === "textarea") { const input = document.createElement("textarea");
input.className = "form-control";
input.id = "field-" + def.key;
input.name = def.key;
input.rows = 3;
input.value = value == null ? "" : String(value);
col.appendChild(input);
} else if (def.kind === "select") { const input = document.createElement("select");
input.className = "form-select";
input.id = "field-" + def.key;
input.name = def.key;
const current = value == null ? "auto" : String(value);
let found = false;
for (const opt of def.options) { const o = document.createElement("option");
o.value = opt.value;
o.textContent = opt.label;
if (opt.value === current) { o.selected = true;
found = true;
}
input.appendChild(o);
}
if (!found && current) { const o = document.createElement("option");
o.value = current;
o.textContent = current;
o.selected = true;
input.appendChild(o);
}
col.appendChild(input);
} else if (def.kind === "password") { const wrap = document.createElement("div");
wrap.className = "input-group";
const input = document.createElement("input");
input.className = "form-control";
input.type = "password";
input.id = "field-" + def.key;
input.name = def.key;
input.autocomplete = "new-password";
input.value = "";
input.placeholder = configured ? "已设置；留空保留，输入新值替换" : "尚未设置";
const btn = document.createElement("button");
btn.type = "button";
btn.className = "btn btn-outline-secondary";
btn.textContent = "显示";
btn.addEventListener("click", () => { const show = input.type === "password";
input.type = show ? "text" : "password";
btn.textContent = show ? "隐藏" : "显示";
});
wrap.appendChild(input);
wrap.appendChild(btn);
if (configured) { const label = document.createElement("label");
const clear = document.createElement("input");
clear.type = "checkbox";
clear.id = "clear-" + def.key;
clear.addEventListener("change", () => { if (clear.checked) input.value = "";
input.disabled = clear.checked;
updateDirty();
});
label.className = "form-hint";
label.append(clear, " 保存时清除现有密钥");
col.append(wrap, label);
} else { col.appendChild(wrap);
}
} else { const input = document.createElement("input");
input.className = "form-control";
input.type = def.kind === "number" ? "number" : "text";
input.id = "field-" + def.key;
input.name = def.key;
if (def.step != null) input.step = def.step;
if (def.min != null) input.min = def.min;
if (def.max != null) input.max = def.max;
input.value = value == null ? "" : String(value);
col.appendChild(input);
}
if (def.hint) { const hint = document.createElement("div");
hint.className = "form-hint";
hint.textContent = def.hint;
col.appendChild(hint);
}
return col;
}
function mountFields(config) { for (const id of BUCKETS) $(id).innerHTML = "";
for (const def of FIELDS) { $(def.bucket).appendChild(fieldEl(def, config[def.key], config[def.key + "_configured"] === true));
}
lastConfigSnapshot = JSON.stringify(readForm());
updateDirty();
}
function readForm() { const out = {};
for (const def of FIELDS) { const root = document.querySelector(`[data-key="${def.key}"]`);
if (!root) continue;
if (def.kind === "bool") { const input = root.querySelector('input[type="checkbox"]');
out[def.key] = Boolean(input && input.checked);
} else if (def.kind === "password") { const input = $("field-" + def.key);
const clear = $("clear-" + def.key);
if (clear && clear.checked) out["clear_" + def.key] = true;
else if (input && input.value.trim()) out[def.key] = input.value.trim();
} else if (def.kind === "number") { const input = root.querySelector("input");
out[def.key] = input ? Number(input.value) : 0;
} else { const input = root.querySelector("input, textarea, select");
out[def.key] = input ? input.value : "";
}
}
return out;
}
function updateDirty() { const dirty = JSON.stringify(readForm()) !== lastConfigSnapshot;
$("save-bar").classList.toggle("d-none", !dirty);
}
async function instantSaveBool(def, input, span) { const next = Boolean(input.checked);
let snap = {};
try { snap = JSON.parse(lastConfigSnapshot || "{}");
} catch (_) { snap = readForm();
}
const prev = snap[def.key];
snap[def.key] = next;
lastConfigSnapshot = JSON.stringify(snap);
updateDirty();
input.disabled = true;
try { const result = await apiPost("dashboard/config/save", { config: { [def.key]: next } });
if (result && result.config) { const merged = Object.assign({}, snap, { [def.key]: result.config[def.key] });
lastConfigSnapshot = JSON.stringify(merged);
updateDirty();
}
toast(`已保存：${def.title} · ${next ? "开" : "关"}`);
try { renderStatus(await apiGet("dashboard/status"));
} catch (_) { }
} catch (e) { input.checked = Boolean(prev);
span.textContent = input.checked ? "开" : "关";
snap[def.key] = prev;
lastConfigSnapshot = JSON.stringify(snap);
updateDirty();
toast(errText(e), false);
} finally { input.disabled = false;
}
}
function mountCardGrid() { $("card-grid").innerHTML = CARD_KINDS.map( (c) => `<div class="col-md-6 col-xl-4">
<div class="card card-tile h-100" data-kind="${c.kind}">
<div class="card-header">
<h2 class="card-title">${escapeHtml(c.title)}</h2>
<div class="card-actions d-flex gap-1"><button type="button" class="btn btn-sm btn-outline-secondary tile-download d-none" data-kind="${c.kind}">下载</button><button type="button" class="btn btn-sm tile-refresh" data-kind="${c.kind}">刷新</button></div>
</div>
<div class="card-body">
<div class="tile-box"><p class="empty-note tile-empty">${escapeHtml(c.desc)}</p><img class="card-preview-img d-none tile-img" alt="${escapeHtml(c.title)}" /></div>
<p class="text-secondary small mt-2 mb-0 tile-note">${escapeHtml(c.desc)}</p>
</div>
</div>
</div>`
).join("");
$("card-grid").addEventListener("click", (ev) => { const btn = ev.target.closest(".tile-refresh");
if (btn) return loadCardTile(btn.dataset.kind);
const dl = ev.target.closest(".tile-download");
if (dl && dl.dataset.src) { const a = document.createElement("a");
a.href = dl.dataset.src;
a.download = `6657_${dl.dataset.kind || "card"}.png`;
a.click();
}
});
}
async function loadCardTile(kind) { const tile = document.querySelector(`.card-tile[data-kind="${kind}"]`);
if (!tile) return;
const img = tile.querySelector(".tile-img");
const empty = tile.querySelector(".tile-empty");
const note = tile.querySelector(".tile-note");
const btn = tile.querySelector(".tile-refresh");
btn.disabled = true;
empty.textContent = "正在生成…";
empty.classList.remove("d-none");
img.classList.add("d-none");
try { const theme = ($("sel-card-theme") && $("sel-card-theme").value) || "light";
const data = await apiPost("dashboard/cards/preview", { kind, theme });
img.src = cardSrc(data);
await img.decode().catch(() => {});
img.classList.remove("d-none");
empty.classList.add("d-none");
const dl = tile.querySelector(".tile-download");
if (dl) { dl.classList.remove("d-none"); dl.dataset.src = img.src; }
note.textContent = data.note || "";
} catch (e) { empty.textContent = "这张卡暂时画不出来：" + errText(e);
note.textContent = "";
} finally { btn.disabled = false;
}
}
async function loadAllCards() { $("btn-cards-all").disabled = true;
for (const c of CARD_KINDS) await loadCardTile(c.kind);
cardsLoaded = true;
$("btn-cards-all").disabled = false;
}
function showDebugResult(text, image) { $("debug-result").textContent = text || "";
const wrap = $("debug-result-img-wrap");
const img = $("debug-result-img");
if (image) { img.src = image;
wrap.classList.remove("d-none");
} else { img.removeAttribute("src");
wrap.classList.add("d-none");
}
}
function resultImage(result) { if (result.image_url) return result.image_url;
if (result.image_base64) return `data:${result.mime || "image/png"};base64,${result.image_base64}`;
return "";
}
async function runAction(body) { showDebugResult("执行中…");
const result = await apiPost("dashboard/action", body);
let text = result.text || "";
if (result.sent) text = (text ? text + "\n\n" : "") + "已发到该群。";
showDebugResult(text, resultImage(result));
if (result.status) renderStatus(result.status);
return result;
}
function mountDebugOps() { const host = $("debug-ops");
host.innerHTML = "";
DEBUG_OPS.forEach((op, idx) => { const row = document.createElement("div");
row.className = "debug-op";
const name = document.createElement("div");
name.className = "debug-op__name";
name.textContent = op.name;
const ctrl = document.createElement("div");
ctrl.className = "debug-op__ctrl";
let input = null;
if (op.arg) { input = document.createElement("input");
input.type = "text";
input.className = "form-control";
input.id = `debug-arg-${idx}`;
input.placeholder = op.arg.placeholder || "";
input.autocomplete = "off";
input.setAttribute("aria-label", `${op.name}：${op.arg.placeholder || "参数"}`);
ctrl.appendChild(input);
}
const btn = document.createElement("button");
btn.type = "button";
btn.className = "btn btn-outline-primary";
btn.textContent = op.button;
const go = async () => { const arg = input ? input.value.trim() : "";
if (op.arg && op.arg.required && !arg) { toast("先填一下队名", false);
input.focus();
return;
}
btn.disabled = true;
try { await runAction({ action: op.action, arg });
if (op.action === "switch") loadOverviewCard();
toast("已完成，结果见下方");
} catch (e) { showDebugResult(errText(e));
toast(errText(e), false);
} finally { btn.disabled = false;
}
};
btn.addEventListener("click", go);
if (input) { input.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && !ev.isComposing) { ev.preventDefault();
go();
}
});
}
ctrl.appendChild(btn);
row.appendChild(name);
row.appendChild(ctrl);
host.appendChild(row);
});
}
function refreshSendGroups() { const sel = $("send-group");
if (!sel) return;
const prev = sel.value;
const groups = (currentStatus && currentStatus.groups) || [];
sel.innerHTML = "";
const blank = document.createElement("option");
blank.value = "";
blank.textContent = groups.length ? "选择群" : "还没有群";
sel.appendChild(blank);
for (const g of groups) { const o = document.createElement("option");
o.value = g.group_id;
o.textContent = g.group_id;
sel.appendChild(o);
}
if (prev && groups.some((g) => g.group_id === prev)) sel.value = prev;
}
function bindDangerBlock() { const stopDialog = $("stop-dialog");
$("btn-stop-monitor").addEventListener("click", () => stopDialog.showModal());
stopDialog.addEventListener("close", async () => { const choice = stopDialog.returnValue;
stopDialog.returnValue = "";
if (choice !== "stop") return;
try { const r = await apiPost("dashboard/monitor", { action: "stop" });
showDebugResult(r.message || "监控已停。");
toast(r.message || "监控已停");
renderStatus(await apiGet("dashboard/status"));
} catch (e) { toast(errText(e), false);
}
});
const sendDialog = $("send-dialog");
$("btn-send-group").addEventListener("click", () => { const gid = $("send-group").value;
if (!gid) { toast("先选一个目标群", false);
$("send-group").focus();
return;
}
const what = SEND_WHAT[$("send-what").value] || "内容";
$("send-dialog-body").textContent = `把「${what}」发到群 ${gid}？群里的人都会看到。`;
sendDialog.showModal();
});
sendDialog.addEventListener("close", async () => { const choice = sendDialog.returnValue;
sendDialog.returnValue = "";
if (choice !== "send") return;
const gid = $("send-group").value;
const action = $("send-what").value;
try { const result = await runAction({ action, arg: "", group_id: gid, send: true });
toast(result.sent ? `已发到群 ${gid}` : "没有发出去，原因见上方结果", Boolean(result.sent));
} catch (e) { showDebugResult(errText(e));
toast(errText(e), false);
}
});
}
function renderHelp(help) { const host = $("help-commands");
host.innerHTML = "";
for (const group of COMMAND_GROUPS) { const wrap = document.createElement("div");
wrap.className = "cmd-group";
wrap.innerHTML = `<h3>${escapeHtml(group.title)}</h3>
<div class="table-responsive">
<table class="table table-sm table-vcenter cmd-list">
<tbody>${group.items
.map(([cmd, desc]) => `<tr><td class="cmd"><code>${escapeHtml(cmd)}</code></td><td class="text-secondary">${escapeHtml(desc)}</td></tr>`)
.join("")}</tbody>
</table>
</div>`;
host.appendChild(wrap);
}
$("help-reply").textContent = (help && help.help) || "";
}
async function fetchPreviewJson(name) { const url = new URL(`./preview/${name}`, import.meta.url);
const res = await fetch(url);
if (!res.ok) throw new Error(`样例没加载出来（${res.status}）`);
return res.json();
}
const FALLBACK_HELP = { help:
"6657 赛况　当前比赛比分图（比分、地图、局分）\n" +
"6657 换 <队名>　认错场时纠正，简称外号都行（小蜜蜂、黑豹…），也可 6657 第二场\n" +
"6657 开播状态\n" +
"6657 开播提醒 开/关　6657 推梗 开/关（推梗默认开，6657 推梗 关 可退出）\n" +
"6657 推梗 状态　本群推梗开关、高频弹幕状态、上次推送\n" +
"6657 1-5 / new / tag <名> / 搜烂梗 <词>　烂梗\n" +
"6657 热门 / 热榜 / 烂榜 / 梗师榜 / 大赛 / 进行中\n" +
"开播后会预测玩机器可能在看哪场并开监控，不用手动设置；只是预测，可以随时手动换。", };
async function loadPreviewFixtures(state) { previewState = state === "standby" ? "standby" : "off";
const statusFile = previewState === "standby" ? "status-standby.json" : "status.json";
try { const [st, cfg, help] = await Promise.all([ fetchPreviewJson(statusFile),
previewConfig ? Promise.resolve({ config: previewConfig }) : fetchPreviewJson("config.json"), fetchPreviewJson("help.json").catch(() => FALLBACK_HELP), ]);
previewStatus = st;
if (!previewConfig) previewConfig = (cfg && cfg.config) || cfg;
return { st: previewStatus, cfg: { config: previewConfig }, help };
} catch (err) { const embedded = embeddedPreview(previewState);
previewStatus = embedded.st;
previewConfig = embedded.cfg.config;
return embedded;
}
}
function embeddedPreview(state) { return { st: JSON.parse(JSON.stringify(state === "standby" ? EMBEDDED_STATUS_WATCHING : EMBEDDED_STATUS_IDLE)),
cfg: { config: EMBEDDED_CONFIG }, help: FALLBACK_HELP, };
}
const PREVIEW_CARD_FILES = { match: "card-match.png", map_end: "card-map-end.png", series_end: "card-series-end.png", golive: "card-golive.png",
schedule: "card-schedule.png", recap: "card-recap.png", meme: "card-meme.png", prediction: "card-prediction.png", welcome: "card-welcome.png",
help: "card-help.png", daily_top: "daily-top-preview.png", };
async function apiGet(path, params) { if (bridge) return bridge.apiGet(path, params || {});
if (path === "dashboard/status") return previewStatus;
if (path === "dashboard/config") return { config: previewConfig };
if (path === "dashboard/help") return FALLBACK_HELP;
throw new Error("预览里没有这个功能");
}
async function apiPost(path, body) { if (bridge) return bridge.apiPost(path, body || {});
if (path === "dashboard/groups/update") return previewGroupUpdate(body || {});
if (path === "dashboard/cards/preview") { const file = PREVIEW_CARD_FILES[(body && body.kind) || ""];
if (!file) throw new Error("未知卡片");
return { ok: true, kind: body.kind, sample: true, note: "示例数据", image_url: `./preview/${file}`, mime: "image/png" };
}
if (path === "dashboard/monitor") { previewStatus.monitor_active = false;
previewStatus.push = { state: "idle", text: "待命", hint: "已手动停止，换场后恢复" };
return { ok: true, action: "stop", message: "预览里已把样例改成停止，不会影响线上。" };
}
if (path === "dashboard/config/save") { const patch = { ...((body && body.config) || {}) };
const changed = Object.keys(patch);
if (patch.clear_pandascore_api_key === true) previewConfig.pandascore_api_key_configured = false;
else if (patch.pandascore_api_key) previewConfig.pandascore_api_key_configured = true;
delete patch.pandascore_api_key;
delete patch.clear_pandascore_api_key;
previewConfig = { ...previewConfig, ...patch };
delete previewConfig.pandascore_api_key;
return { saved: true, changed, config: previewConfig };
}
if (path === "dashboard/action") return previewAction(body || {});
throw new Error("预览里没有这个功能");
}
function previewGroupUpdate(body) { const gid = String(body.group_id || "");
const st = previewStatus;
let row = st.groups.find((g) => g.group_id === gid);
if (!row) {
row = { group_id: gid, live_notify: false, meme_push: false, meme_opted_out: false, meme_default: false, daily_top: false, cards: true, cards_active: false };
st.groups.push(row);
}
row[body.field] = Boolean(body.enabled);
if (body.field === "live_notify" && body.enabled && !row.meme_opted_out) { row.meme_push = true;
row.meme_default = true;
}
if (body.field === "meme_push") { row.meme_opted_out = !body.enabled;
row.meme_default = false;
}
row.cards_active = row.live_notify || row.meme_push;
return { saved: true, groups: st.groups };
}
function previewAction(body) { const action = String(body.action || "");
const arg = String(body.arg || "").trim();
const note = "\n（预览样例，不会发到群）";
let text = "";
if (action === "match_card") text = `${arg || "Vitality vs G2"} 1:0 · Mirage 7:5` + note;
else if (action === "switch") text = (arg ? `已切换：${arg}` : "请填队名") + note;
else if (action === "meme_push_preview") text = "【新烂梗】样例内容" + note;
else if (action === "live_status") text = "斗鱼：直播中\n抖音：未开播" + note;
else throw new Error("预览里没有这个功能");
const result = { ok: true, action, text, sent: false };
if (action === "match_card") result.image_url = "./preview/card-match.png";
if (body.send) result.text = text + "\n（预览里不会向 QQ 发送。）";
return result;
}
async function loadAll() { const [st, cfg, help] = await Promise.all([apiGet("dashboard/status"), apiGet("dashboard/config"), apiGet("dashboard/help")]);
renderStatus(st);
mountFields((cfg && cfg.config) || {});
renderHelp(help);
loadOverviewCard();
}
function syncTheme() { const root = document.documentElement;
let theme = root.getAttribute("data-theme") || document.body.getAttribute("data-theme");
if (bridge && bridge.getContext) { try { const ctx = bridge.getContext();
if (ctx && (ctx.theme === "dark" || ctx.theme === "light")) theme = ctx.theme;
} catch (_) { }
}
if (theme !== "dark" && theme !== "light") { theme = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}
root.setAttribute("data-bs-theme", theme);
}
function switchTab(name) { document.querySelectorAll("#section-tabs .nav-link").forEach((btn) => { const on = btn.getAttribute("data-tab") === name;
btn.classList.toggle("active", on);
btn.setAttribute("aria-selected", on ? "true" : "false");
btn.tabIndex = on ? 0 : -1;
});
document.querySelectorAll(".tab-panel").forEach((panel) => { panel.classList.toggle("d-none", panel.getAttribute("data-panel") !== name);
});
if (name === "cards" && !cardsLoaded) loadAllCards();
}
function bindTabs() { const tabs = [...document.querySelectorAll("#section-tabs .nav-link")];
tabs.forEach((btn, i) => { btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
btn.addEventListener("keydown", (ev) => { let j = -1;
if (ev.key === "ArrowRight") j = (i + 1) % tabs.length;
else if (ev.key === "ArrowLeft") j = (i - 1 + tabs.length) % tabs.length;
if (j >= 0) { ev.preventDefault();
switchTab(tabs[j].getAttribute("data-tab"));
tabs[j].focus();
}
});
});
}
function bindPreviewButtons() { if (!isPreview) return;
$("preview-banner").classList.remove("d-none");
const mark = () => { $("preview-off").classList.toggle("btn-primary", previewState === "off");
$("preview-standby").classList.toggle("btn-primary", previewState === "standby");
};
const loadState = async (state) => { const data = await loadPreviewFixtures(state);
previewStatus = data.st;
if (!previewConfig) previewConfig = data.cfg.config;
renderStatus(previewStatus);
mountFields(previewConfig);
renderHelp(data.help);
loadOverviewCard();
mark();
};
$("preview-off").addEventListener("click", () => loadState("off"));
$("preview-standby").addEventListener("click", () => loadState("standby"));
mark();
}
async function boot() { syncTheme();
if (bridge && bridge.ready) { try { await bridge.ready();
const heading = bridge.t ? bridge.t("views.dashboard.heading", "6657管理面板") : "6657管理面板";
$("page-title").textContent = heading;
document.title = heading;
if (bridge.onContext) bridge.onContext(syncTheme);
} catch (e) { console.warn(e);
}
} else { $("page-title").textContent = "6657管理面板";
document.title = "6657管理面板";
}
const themeObs = new MutationObserver(syncTheme);
themeObs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
bindTabs();
mountCardGrid();
mountDebugOps();
bindGroupTable();
bindDangerBlock();
$("cfg-form").addEventListener("input", updateDirty);
$("cfg-form").addEventListener("change", updateDirty);
$("btn-refresh").addEventListener("click", async () => { try { await loadAll();
toast("已刷新");
} catch (e) { toast(errText(e), false);
}
});
$("btn-ov-card").addEventListener("click", () => loadOverviewCard());
$("btn-go-groups").addEventListener("click", () => switchTab("groups"));
$("btn-cards-all").addEventListener("click", () => loadAllCards());
$("btn-reload-cfg").addEventListener("click", async () => { try { const cfg = await apiGet("dashboard/config");
mountFields((cfg && cfg.config) || {});
toast("已放弃修改");
} catch (e) { toast(errText(e), false);
}
});
$("cfg-form").addEventListener("submit", async (ev) => { ev.preventDefault();
try { const result = await apiPost("dashboard/config/save", { config: readForm() });
mountFields((result && result.config) || readForm());
const n = ((result && result.changed) || []).length;
toast(n ? `已保存 ${n} 项` : "没有改动");
renderStatus(await apiGet("dashboard/status"));
} catch (e) { toast(errText(e), false);
}
});
try { const params = new URLSearchParams(location.search);
if (isPreview) { const startState = params.get("preview") === "standby" ? "standby" : "off";
const data = await loadPreviewFixtures(startState);
previewStatus = data.st;
previewConfig = data.cfg.config;
bindPreviewButtons();
renderStatus(previewStatus);
mountFields(previewConfig);
renderHelp(data.help);
loadOverviewCard();
} else { await loadAll();
}
const startTab = params.get("tab");
if (startTab) switchTab(startTab);
if (params.get("advanced") === "open") $("advanced").open = true;
} catch (e) { toast("面板数据没加载出来：" + errText(e), false);
}
}
const EMBEDDED_STATUS_IDLE = {
  "version": "1.0.0",
  "plugin": "astrbot_plugin_sb6657",
  "monitor_active": false,
  "room": {
    "is_live": false,
    "unknown": false,
    "state": "not_live",
    "platforms": [
      {
        "id": "douyu",
        "name": "斗鱼",
        "live": false,
        "text": "未开播",
        "title": ""
      }
    ]
  },
  "watching": {
    "active": false
  },
  "push": {
    "state": "idle",
    "text": "待命",
    "hint": "离线演示数据",
    "meme_global": true
  },
  "highlight": {
    "enabled": true,
    "connected": false,
    "state": "standby",
    "state_text": "示例状态",
    "hint": "离线演示"
  },
  "danmaku": {
    "enabled": true,
    "connected": false,
    "state": "standby",
    "state_text": "示例状态",
    "hint": "离线演示",
    "global": true,
    "has_optins": false
  },
  "groups": [],
  "telemetry": {
    "uptime_sec": 0,
    "counters": {
      "pushes_sent": 0,
      "cards_rendered": 0,
      "highlights_pushed": 0
    },
    "sources": {},
    "recent_pushes": []
  },
  "danmaku_radar": {
    "msgs_per_min": 0,
    "peak_msgs_per_min": 0,
    "unique_senders_per_min": 0,
    "hype_level": "低",
    "hype_code": "calm",
    "top_phrases": []
  },
  "predictions": {
    "recent_matches": [],
    "groups_count": 0
  },
  "team_watch": {},
  "active_preset": "balanced",
  "quiet_groups": {},
  "group_modes": {}
};
const EMBEDDED_STATUS_WATCHING = {
  "version": "1.0.0",
  "plugin": "astrbot_plugin_sb6657",
  "monitor_active": true,
  "room": {
    "is_live": true,
    "unknown": false,
    "state": "live",
    "platforms": [
      {
        "id": "douyu",
        "name": "斗鱼",
        "live": true,
        "text": "示例开播",
        "title": "示例直播"
      }
    ]
  },
  "watching": {
    "active": true,
    "title": "示例战队 A vs 示例战队 B",
    "score": "1 : 0",
    "status": "live",
    "status_text": "进行中",
    "map_text": "Mirage 12:10",
    "bo": "BO3",
    "event": "示例赛事",
    "mode": "auto",
    "match_id": "sample-1"
  },
  "push": {
    "state": "running",
    "text": "推送中",
    "hint": "离线演示数据",
    "meme_global": true
  },
  "highlight": {
    "enabled": true,
    "connected": true,
    "state": "connected",
    "state_text": "示例状态",
    "hint": "离线演示"
  },
  "danmaku": {
    "enabled": true,
    "connected": true,
    "state": "connected",
    "state_text": "示例状态",
    "hint": "离线演示",
    "global": true,
    "has_optins": false
  },
  "groups": [],
  "telemetry": {
    "uptime_sec": 0,
    "counters": {
      "pushes_sent": 0,
      "cards_rendered": 0,
      "highlights_pushed": 0
    },
    "sources": {},
    "recent_pushes": []
  },
  "danmaku_radar": {
    "msgs_per_min": 0,
    "peak_msgs_per_min": 0,
    "unique_senders_per_min": 0,
    "hype_level": "低",
    "hype_code": "calm",
    "top_phrases": []
  },
  "predictions": {
    "recent_matches": [],
    "groups_count": 0
  },
  "team_watch": {},
  "active_preset": "balanced",
  "quiet_groups": {},
  "group_modes": {}
};
const EMBEDDED_CONFIG = {
  "live_notify_enabled_global": true,
  "live_poll_sec": 90,
  "live_notify_cooldown_sec": 1800,
  "douyu_room_id": "6657",
  "douyu_rid": "6979222",
  "live_platforms": "douyu,douyin",
  "douyin_web_rid": "67876457927",
  "douyin_sec_uid": "MS4wLjABAAAAKA36rSNJ4BxHeHxre71S1L0Tt8F4v_II7Yk9nBloUQ8",
  "live_notify_message": "玩机器在{platform}开播了：{url}\n标题：{room_name}",
  "offline_notify_message": "玩机器下播了（{platform}）：{url}",
  "onair_await_sec": 900,
  "tonight_override_ttl_sec": 86400,
  "external_score_enabled": true,
  "external_score_provider": "auto",
  "external_score_poll_sec": 60,
  "map_end_push_enabled": true,
  "watch_card_push_enabled": true,
  "player_stats_enabled": true,
  "meme_push_enabled_global": true,
  "meme_push_poll_sec": 90,
  "meme_push_min_interval_sec": 120,
  "meme_push_max_per_hour": 10,
  "meme_push_max_batch": 1,
  "meme_push_prefer_submit": true,
  "meme_push_message": "【新烂梗】{text}",
  "danmaku_meme_push_enabled": true,
  "danmaku_meme_message": "【高频弹幕】{text}",
  "danmaku_meme_window_sec": 75,
  "danmaku_meme_min_count": 7,
  "danmaku_meme_min_senders": 4,
  "danmaku_meme_min_interval_sec": 180,
  "danmaku_meme_max_per_hour": 6,
  "highlight_push_enabled": true,
  "highlight_listen_without_monitor": false,
  "highlight_poll_sec": 120,
  "daily_top_enabled": true,
  "daily_top_time": "20:00",
  "prediction_enabled": false,
  "pandascore_api_key_configured": false
};
boot();
let _proAutoTimer = null;
let _proActivityFilter = "all";
let _proLastStatus = null;
function _proApplyTheme(theme) { const dark = theme === "dark";
document.documentElement.setAttribute("data-bs-theme", dark ? "dark" : "light");
const btn = $("btn-theme-toggle");
if (btn) btn.textContent = dark ? "浅色" : "暗色";
try { localStorage.setItem("sb6657_ui_theme", dark ? "dark" : "light"); } catch (_) {}
}
function _proRenderRadar(status) { const r = (status && status.danmaku_radar) || {};
const badge = $("ov-hype-badge");
const mpm = $("ov-radar-mpm");
const snd = $("ov-radar-senders");
const pk = $("ov-radar-peak");
const list = $("ov-radar-phrases");
if (!badge || !mpm) return;
const code = r.hype_code || "calm";
const clsMap = { nuclear: "bg-red text-white", high: "bg-orange text-white", warm: "bg-yellow-lt text-yellow", calm: "bg-secondary-lt text-secondary" };
badge.className = "badge ms-auto " + (clsMap[code] || clsMap.calm);
badge.textContent = r.hype_level || "低";
mpm.textContent = String(r.msgs_per_min || 0);
if (snd) snd.textContent = String(r.unique_senders_per_min || 0);
if (pk) pk.textContent = String(r.peak_msgs_per_min || 0);
if (list) { const phrases = Array.isArray(r.top_phrases) ? r.top_phrases : [];
if (!phrases.length) { list.innerHTML = '<div class="text-secondary small">弹幕监测待机中，开播高能时刻将实时捕获热词</div>';
} else { list.innerHTML = phrases.slice(0, 5).map((p, i) =>
`<div class="radar-phrase-row"><span><strong>#${i + 1}</strong> ${escapeHtml(p.text || "")}</span><span class="text-secondary small">${p.count || 0}次·${p.senders || 0}人</span></div>`
).join("");
}
}
}
function _proRenderSourceHealth(status) { const el = $("ov-source-health");
if (!el) return;
const sources = (status && status.telemetry && status.telemetry.sources) || {};
const names = { sb6657: "烂梗源", douyu: "斗鱼", douyin: "抖音", pandascore: "PandaScore" };
const keys = Object.keys(names);
el.innerHTML = keys.map((k) => { const s = sources[k] || { status: "idle", last_latency_ms: 0 };
const st = s.status || "idle";
const lat = s.last_latency_ms ? ` ${s.last_latency_ms}ms` : "";
return `<span class="source-pill"><span class="source-dot is-${escapeHtml(st)}"></span><span>${escapeHtml(names[k])}${escapeHtml(lat)}</span></span>`;
}).join("");
}
function _proRenderActivity(status) { _proLastStatus = status;
const logEl = $("activity-log");
if (logEl) { const pushes = (status && status.telemetry && Array.isArray(status.telemetry.recent_pushes)) ? status.telemetry.recent_pushes : [];
const filtered = _proActivityFilter === "all" ? pushes : pushes.filter((x) => (x.kind || "").toLowerCase() === _proActivityFilter);
if (!filtered.length) { logEl.innerHTML = '<p class="text-secondary small mb-0">暂无匹配的推送记录。</p>';
} else { logEl.innerHTML = filtered.map((x) =>
`<div class="activity-row">
<span class="activity-time">${escapeHtml(x.time || "")}</span>
<span class="badge bg-secondary-lt text-secondary">${escapeHtml(x.kind || "push")}</span>
<span class="flex-fill">${escapeHtml(x.preview || "")}</span>
<span class="text-secondary small">${x.group_count || 0}群</span>
</div>`
).join("");
}
}
const predEl = $("activity-predictions");
if (predEl) { const preds = (status && status.predictions && Array.isArray(status.predictions.recent_matches)) ? status.predictions.recent_matches : [];
if (!preds.length) { predEl.innerHTML = '<p class="text-secondary small mb-0">暂无竞猜记录。群友发「6657 押 队名」即可参与。</p>';
} else { predEl.innerHTML = preds.map((m) =>
`<div class="mb-2 pb-2 border-bottom">
<div class="fw-semibold">${escapeHtml(m.team_a)} vs ${escapeHtml(m.team_b)}</div>
<div class="text-secondary small">${m.settled ? ("已结算 · 胜者 " + escapeHtml(m.winner || "")) : "进行中"} · ${m.total_bets || 0} 人参与</div>
</div>`
).join("");
}
}
const twEl = $("activity-team-watch");
if (twEl) { const tw = (status && status.team_watch) || {};
const entries = Object.entries(tw);
if (!entries.length) { twEl.innerHTML = '<p class="text-secondary small mb-0">暂无主队订阅。群友发「6657 关注队伍 小蜜蜂」即可订阅。</p>';
} else { twEl.innerHTML = entries.map(([gid, teams]) =>
`<div class="mb-2"><span class="fw-semibold small">群 ${escapeHtml(gid)}：</span>${(teams || []).map((t) => `<span class="badge bg-blue-lt text-blue me-1">${escapeHtml(t)}</span>`).join("")}</div>`
).join("");
}
}
}
function _proInitBindings() { let savedTheme = "light";
try {
savedTheme = localStorage.getItem("sb6657_ui_theme") || (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
} catch (_) {}
_proApplyTheme(savedTheme);
const tBtn = $("btn-theme-toggle");
if (tBtn) { tBtn.addEventListener("click", () => { const cur = document.documentElement.getAttribute("data-bs-theme") === "dark" ? "dark" : "light";
_proApplyTheme(cur === "dark" ? "light" : "dark");
});
}
const arSel = $("sel-autorefresh");
if (arSel) { arSel.addEventListener("change", () => { if (_proAutoTimer) { clearInterval(_proAutoTimer); _proAutoTimer = null; }
const sec = parseInt(arSel.value, 10) || 0;
if (sec > 0) { _proAutoTimer = setInterval(() => { const btn = $("btn-refresh");
if (btn && !btn.disabled) btn.click();
}, sec * 1000);
toast(`已开启每 ${sec} 秒自动刷新`, true);
}
});
}
const af = $("activity-filters");
if (af) { af.addEventListener("click", (ev) => { const btn = ev.target.closest(".act-filter");
if (!btn) return;
_proActivityFilter = btn.dataset.kind || "all";
af.querySelectorAll(".act-filter").forEach((b) => b.classList.toggle("btn-primary", b === btn));
if (_proLastStatus) _proRenderActivity(_proLastStatus);
});
}
const gSearch = $("group-search");
if (gSearch) { gSearch.addEventListener("input", () => { const q = (gSearch.value || "").trim().toLowerCase();
document.querySelectorAll("#group-rows tr").forEach((tr) => { const text = (tr.textContent || "").toLowerCase();
tr.classList.toggle("d-none", Boolean(q && !text.includes(q)));
});
});
}
document.querySelectorAll(".group-batch").forEach((btn) => { btn.addEventListener("click", async () => { const field = btn.dataset.field;
const enabled = btn.dataset.enabled === "1";
btn.disabled = true;
try { const data = await apiPost("dashboard/groups/batch", { field, enabled });
if (data && data.status) { renderStatus(data.status);
_proRenderRadar(data.status);
_proRenderSourceHealth(data.status);
_proRenderActivity(data.status);
}
toast("批量设置已保存", true);
} catch (e) { toast("批量更新失败：" + errText(e), false);
} finally { btn.disabled = false;
}
});
});
const cTheme = $("sel-card-theme");
if (cTheme) { cTheme.addEventListener("change", () => { loadCardTile("daily_top");
loadCardTile("meme");
});
}
const expBtn = $("btn-cfg-export");
if (expBtn) { expBtn.addEventListener("click", async () => { try { const data = await apiGet("dashboard/config");
const cfg = (data && data.config) || {};
const safe = { ...cfg };
delete safe.pandascore_api_key;
delete safe.pandascore_api_key_configured;
const blob = new Blob([JSON.stringify(safe, null, 2)], { type: "application/json" });
const url = URL.createObjectURL(blob);
const a = document.createElement("a");
a.href = url;
a.download = "sb6657_config_backup.json";
a.click();
URL.revokeObjectURL(url);
toast("配置已导出（已自动脱敏 API Key）", true);
} catch (e) { toast("导出失败：" + errText(e), false);
}
});
}
const impInp = $("inp-cfg-import");
if (impInp) { impInp.addEventListener("change", async () => { const file = impInp.files && impInp.files[0];
if (!file) return;
try { const text = await file.text();
const parsed = JSON.parse(text);
if (!parsed || typeof parsed !== "object") throw new Error("JSON 格式无效");
await apiPost("dashboard/config/save", { config: parsed });
toast("配置已导入并保存，正在刷新…", true);
const btn = $("btn-refresh");
if (btn) btn.click();
} catch (e) { toast("导入失败：" + errText(e), false);
} finally { impInp.value = "";
}
});
}
}
if (typeof renderStatus === "function") { const _origRenderStatus = renderStatus;
renderStatus = function patchedRenderStatus(s) { _origRenderStatus(s);
try { _proRenderRadar(s);
_proRenderSourceHealth(s);
_proRenderActivity(s);
} catch (_) {}
};
}
if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", _proInitBindings);
} else { _proInitBindings();
}
let _v2QsDismissed = false;
function _v2ApplyExpertMode(on) { document.body.classList.toggle("is-expert", Boolean(on));
const btn = $("btn-expert-toggle");
if (btn) { btn.textContent = on ? "详细模式：开" : "详细模式";
btn.classList.toggle("btn-primary", Boolean(on));
btn.classList.toggle("btn-outline-primary", !on);
}
try { localStorage.setItem("sb6657_expert_mode", on ? "1" : "0"); } catch (_) {}
if (on) _v2LoadAliases();
}
function _v2RenderOnboardingAndPresets(status) { const qs = $("quickstart-card");
if (qs) { const hasGroups = Boolean(status && Array.isArray(status.groups) && status.groups.length > 0);
qs.classList.toggle("d-none", hasGroups || _v2QsDismissed);
}
const active = (status && status.active_preset) || "balanced";
document.querySelectorAll(".preset-card").forEach((el) => { const isAct = el.dataset.preset === active;
el.classList.toggle("is-active", isAct);
const b = el.querySelector(".preset-badge");
if (b) b.textContent = isAct ? "当前使用" : (el.dataset.preset === "balanced" ? "推荐" : "切换");
});
}
async function _v2ApplyPreset(pid) { try { const res = isPreview
? { ok: true, preset: pid, name: pid, status: Object.assign({}, previewStatus, { active_preset: pid }) }
: await apiPost("dashboard/preset", { preset: pid });
if (res && res.config) mountFields(res.config);
if (res && res.status) renderStatus(res.status);
toast(`已切换至「${res.name || pid}」场景预设`, true);
} catch (e) { toast("切换预设失败：" + errText(e), false);
}
}
async function _v2RunDoctor() { const dlg = $("doctor-dialog");
const sum = $("doctor-summary");
const box = $("doctor-checks");
if (!dlg || !box) return;
if (!dlg.open) dlg.showModal();
if (sum) sum.textContent = "正在体检…";
box.innerHTML = '<div class="text-secondary small">正在检查图卡引擎、字体、弹幕驱动与群订阅状态…</div>';
try { const data = isPreview
? { overall: "ok", summary: "通过 7 项 · 提示 0 项 · 异常 0 项（预览样例）", checks: [ { title: "图卡渲染引擎 (Pillow)", status: "ok", detail: "已就绪" },
{ title: "内置电竞字体与中文字体", status: "ok", detail: "Barlow Condensed + Noto CJK 可用" }, { title: "斗鱼弹幕与看点引擎", status: "ok", detail: "aiodouyu 可用（含内置兜底）" },
{ title: "群订阅状态", status: "ok", detail: "已配置示例群" }, ], }
: await apiGet("dashboard/doctor");
if (sum) { sum.textContent = data.summary || "";
sum.className = "badge " + (data.overall === "error" ? "bg-red text-white" : data.overall === "warn" ? "bg-yellow-lt text-yellow" : "bg-green-lt text-green");
}
const icons = { ok: "✅", warn: "⚠️", error: "❌" };
box.innerHTML = (data.checks || []).map((c) =>
`<div class="doc-row is-${escapeHtml(c.status || "ok")}">
<div class="fw-semibold">${icons[c.status] || "•"} ${escapeHtml(c.title || "")}</div>
<div class="text-secondary">${escapeHtml(c.detail || "")}</div>
${c.fix ? `<div class="text-primary mt-1">建议：${escapeHtml(c.fix)}</div>` : ""}
</div>`
).join("");
} catch (e) { box.innerHTML = `<div class="text-danger small">体检失败：${escapeHtml(errText(e))}</div>`;
}
}
async function _v2LoadAliases() { const host = $("alias-list");
if (!host) return;
try { const data = isPreview
? { user_aliases: { Vitality: ["蜜蜂哥"] }, builtin_count: 40 }
: await apiGet("dashboard/aliases");
const map = (data && data.user_aliases) || {};
const entries = Object.entries(map);
if (!entries.length) { host.innerHTML = `<span class="text-secondary">内置已收录 ${data.builtin_count || 40} 支战队外号，暂无自定义外号。</span>`;
return;
}
host.innerHTML = entries.map(([team, list]) =>
`<div class="mb-1"><strong class="me-1">${escapeHtml(team)}：</strong>${(list || []).map((a) =>
`<span class="alias-chip">${escapeHtml(a)}<button type="button" class="alias-del" data-team="${escapeHtml(team)}" data-alias="${escapeHtml(a)}" title="删除">×</button></span>`
).join("")}</div>`
).join("");
} catch (_) { host.textContent = "无法读取自定义外号列表";
}
}
function _v2InitStudio() { let exp = false;
try { exp = localStorage.getItem("sb6657_expert_mode") === "1"; } catch (_) {}
_v2ApplyExpertMode(exp);
const expBtn = $("btn-expert-toggle");
if (expBtn) { expBtn.addEventListener("click", () => { const next = !document.body.classList.contains("is-expert");
_v2ApplyExpertMode(next);
toast(next ? "已开启详细模式：已展开雷达、审计日志、高级参数与调试台" : "已切回简洁模式", true);
});
}
[$("btn-doctor"), $("btn-qs-doctor"), $("btn-doctor-rerun")].forEach((b) => { if (b) b.addEventListener("click", _v2RunDoctor);
});
const qsDismiss = $("btn-qs-dismiss");
if (qsDismiss) { qsDismiss.addEventListener("click", () => { _v2QsDismissed = true;
const qs = $("quickstart-card");
if (qs) qs.classList.add("d-none");
});
}
const qsForm = $("qs-group-form");
if (qsForm) { qsForm.addEventListener("submit", async (ev) => { ev.preventDefault();
try { const gid = parseGroupInput($("qs-group-id").value);
await saveGroupSwitch(gid, "live_notify", true);
$("qs-group-id").value = "";
toast(`已为群 ${gid} 开启开播提醒与自动推送！`, true);
} catch (e) { toast(errText(e), false);
}
});
}
document.querySelectorAll(".preset-pick, .preset-card").forEach((el) => { el.addEventListener("click", () => _v2ApplyPreset(el.dataset.preset));
});
const grpRows = $("group-rows");
if (grpRows) { grpRows.addEventListener("click", async (ev) => { const btn = ev.target.closest(".group-quiet-btn");
if (!btn) return;
const gid = btn.dataset.gid;
const mins = parseInt(btn.dataset.mins, 10) || 0;
btn.disabled = true;
try { if (isPreview) { previewStatus.quiet_groups = previewStatus.quiet_groups || {};
if (mins > 0) previewStatus.quiet_groups[gid] = mins * 60;
else delete previewStatus.quiet_groups[gid];
renderStatus(previewStatus);
toast(mins > 0 ? `预览：群 ${gid} 已静音 ${mins} 分钟` : `预览：群 ${gid} 已解除静音`, true);
} else { const res = await apiPost("dashboard/groups/quiet", { group_id: gid, minutes: mins });
if (res && res.status) renderStatus(res.status);
toast(res.message || "已更新静音状态", true);
}
} catch (e) { toast("静音设置失败：" + errText(e), false);
} finally { btn.disabled = false;
}
});
}
if (grpRows) { grpRows.addEventListener("change", async (ev) => { const sel = ev.target.closest(".group-mode-sel");
if (!sel) return;
const gid = sel.dataset.gid;
const mode = sel.value;
sel.disabled = true;
try { if (isPreview) { previewStatus.group_modes = previewStatus.group_modes || {};
previewStatus.group_modes[gid] = mode;
renderStatus(previewStatus);
toast(`预览：群 ${gid} 已切换为 ${mode}`, true);
} else { const res = await apiPost("dashboard/groups/mode", { group_id: gid, mode });
if (res && res.status) renderStatus(res.status);
toast(res.message || "群模式已保存", true);
}
} catch (e) { toast("模式切换失败：" + errText(e), false);
} finally { sel.disabled = false;
}
});
}
const aliasBtn = $("btn-alias-add");
if (aliasBtn) { aliasBtn.addEventListener("click", async () => { const team = ($("alias-team").value || "").trim();
const alias = ($("alias-nick").value || "").trim();
if (!team || !alias) return toast("请填写战队名和外号", false);
try { if (!isPreview) await apiPost("dashboard/aliases", { action: "add", team, alias });
$("alias-nick").value = "";
toast(`已为 ${team} 添加外号「${alias}」`, true);
_v2LoadAliases();
} catch (e) { toast(errText(e), false);
}
});
}
const aliasList = $("alias-list");
const qlSel = $("ov-quick-lock");
if (qlSel) {
  qlSel.addEventListener("change", async () => {
    const val = qlSel.value;
    qlSel.disabled = true;
    try {
      if (isPreview) {
        if (val === "no_match") {
          previewStatus.watching = { active: false, no_match: true, mode: "no_match", match_id: "no_match" };
        } else if (val === "auto") {
          previewStatus.watching = previewState === "standby"
            ? { active: true, mode: "auto", match_id: "sample-1", title: "Vitality vs G2", score: "1 : 0", status: "live", status_text: "进行中", map_text: "Mirage 12:10", bo: "BO3", event: "BLAST 巅峰赛 2026 秋季" }
            : { active: false, no_match: false, mode: "auto", match_id: "auto" };
        } else {
          const hit = (previewStatus.quick_lock_options || []).find((o) => o.match_id === val);
          previewStatus.watching = { active: true, mode: "manual", match_id: val, title: hit ? hit.label.replace(/^\[[^\]]+\]\s*/, "").split(" · ")[0] : val, score: "0 : 0", status: "live", status_text: "已锁定", bo: "BO3" };
        }
        renderStatus(previewStatus);
        toast("已切换锁定状态", true);
      } else {
        const res = await apiPost("dashboard/action", { action: "quick_lock", arg: val });
        toast((res && res.text) || "已更新", true);
        renderStatus(await apiGet("dashboard/status"));
        loadOverviewCard();
      }
    } catch (e) {
      toast("切换失败：" + errText(e), false);
    } finally {
      qlSel.disabled = false;
    }
  });
}
if (aliasList) { aliasList.addEventListener("click", async (ev) => { const btn = ev.target.closest(".alias-del");
if (!btn) return;
try { if (!isPreview) await apiPost("dashboard/aliases", { action: "remove", team: btn.dataset.team, alias: btn.dataset.alias });
toast(`已移除外号「${btn.dataset.alias}」`, true);
_v2LoadAliases();
} catch (e) { toast(errText(e), false);
}
});
}
}
if (typeof renderStatus === "function") { const _v1RenderStatus = renderStatus;
renderStatus = function v2RenderStatus(s) { _v1RenderStatus(s);
try { _v2RenderOnboardingAndPresets(s); } catch (_) {}
};
}
if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", _v2InitStudio);
} else { _v2InitStudio();
}
