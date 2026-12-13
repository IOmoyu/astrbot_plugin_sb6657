const bridge = window.AstrBotPluginView || window.AstrBotPluginPage;
const isPreview = !bridge;
const PALETTES = [
    {value:"cobalt", label:"白底钴蓝", bg:"#fafbff", accent:"#1647c9", fg:"#121b30", mid:"#516078", line:"#cdd5e5", bar:"#808da9", dark:false},
    {value:"ice", label:"深海冰蓝", bg:"#101c2c", accent:"#83caff", fg:"#f4f8ff", mid:"#adc0d4", line:"#30445b", bar:"#cedceb", dark:true},
    {value:"ember", label:"石墨橙", bg:"#1c1b1b", accent:"#ff8754", fg:"#fff8f3", mid:"#c0b7b0", line:"#443d39", bar:"#d5c9bf", dark:true},
    {value:"jade", label:"松绿", bg:"#0b2523", accent:"#76dabb", fg:"#f1fbf6", mid:"#a0c2b8", line:"#2c4c46", bar:"#c1ddd2", dark:true},
    {value:"iris", label:"暮紫", bg:"#221e33", accent:"#c2aaff", fg:"#f8f5ff", mid:"#bcb5d3", line:"#48405e", bar:"#d6cde9", dark:true},
    {value:"clay", label:"米白砖红", bg:"#f6efe2", accent:"#aa3924", fg:"#2e211d", mid:"#715f54", line:"#d5c7b7", bar:"#978479", dark:false},
    {value:"carbon", label:"炭黑朱红", bg:"#161616", accent:"#ff8389", fg:"#f4f4f4", mid:"#c6c6c6", line:"#393939", bar:"#c6c6c6", dark:true},
    {value:"nord", label:"北境霜青", bg:"#2e3440", accent:"#8fdef0", fg:"#eceff4", mid:"#c8d2e5", line:"#4c566a", bar:"#d8dee9", dark:true},
    {value:"mocha", label:"摩卡蔷薇", bg:"#1e1e2e", accent:"#f5c2e7", fg:"#cdd6f4", mid:"#bac2de", line:"#45475a", bar:"#a6adc8", dark:true},
    {value:"oxblood", label:"酒红香槟", bg:"#45142a", accent:"#ffca85", fg:"#fff4e7", mid:"#e4bbbf", line:"#73384b", bar:"#eac0b8", dark:true},
    {value:"ultra", label:"群青薄荷", bg:"#162fa0", accent:"#71ffe2", fg:"#ffffff", mid:"#c1d3ff", line:"#425fc3", bar:"#c4d2ff", dark:true},
    {value:"mono", label:"银盐黑白", bg:"#090a0b", accent:"#ffffff", fg:"#d2d3d5", mid:"#b0b2b6", line:"#38393b", bar:"#a3a5aa", dark:true},
    {value:"solar", label:"羊皮纸青", bg:"#fdf6e3", accent:"#006b68", fg:"#073642", mid:"#52676e", line:"#cfc9b8", bar:"#728789", dark:false},
    {value:"latte", label:"拿铁莓红", bg:"#eff1f5", accent:"#b51246", fg:"#343649", mid:"#53566c", line:"#ccd0da", bar:"#77809b", dark:false},
    {value:"sage", label:"鼠尾草绿", bg:"#e3efe6", accent:"#15603e", fg:"#132f28", mid:"#425f53", line:"#b1caba", bar:"#647e72", dark:false},
    {value:"irisfog", label:"雾紫靛蓝", bg:"#eee8ff", accent:"#5534b2", fg:"#261948", mid:"#584e72", line:"#c9bee7", bar:"#8574af", dark:false},
    {value:"blush", label:"桃粉赤陶", bg:"#fce4dc", accent:"#a22c16", fg:"#401e1a", mid:"#78493f", line:"#e2bcb0", bar:"#996f63", dark:false},
    {value:"sky", label:"天蓝墨黑", bg:"#cfe7ff", accent:"#004d88", fg:"#141d2d", mid:"#385877", line:"#9fbed9", bar:"#567893", dark:false}
];
const COMMAND_GROUPS = [ { title: "比赛", items: [ ["6657", "回一张小卡：当前比分和最常用的三条指令"], ["6657 比分 / 6657 赛况", "当前比赛的赛况图卡；后面加队名可查指定的比赛，如 6657 赛况 G2"],
["6657 换 队名", "认错场时换成另一场；简称、外号都行（小蜜蜂、黑豹、NaVi）"], ["6657 第二场", "发出赛事列表后，直接选第几场"], ], }, { title: "开播与推送", items: [ ["6657 开播提醒 开 / 关", "本群开关开播、下播提醒"],
["6657 开播", "斗鱼和抖音现在开没开播（兼容 6657 开播状态）"], ["6657 推梗 关", "本群不再自动推梗（默认是开的）"], ["6657 推梗 开", "重新打开本群的自动推梗"], ], }, { title: "烂梗与榜单", items: [
["6657 1-5", "随机来 1 到 5 条"], ["6657 new", "最新一条"], ["6657 tag 名字", "按标签取前 5 条"], ["6657 搜 关键词", "按关键词搜索烂梗（兼容 6657 搜烂梗）"], ["6657 热门 / 热榜 / 烂榜 / 梗师榜", "各类榜单"],
["6657 大赛 / 6657 进行中", "赛事列表"], ], }, { title: "赛程、竞猜与互动", items: [ ["6657 赛程", "生成 CS2 重点赛程图卡"], ["6657 梗图 [关键词|热门]", "生成单条烂梗视觉卡片"],
["6657 热度 / 战报", "实时弹幕流速与高频热词 Top 5 战报卡"], ["6657 竞猜 1 / 2","在开盘期间参与。是否可直接回数字、封盘时间由面板设置决定。"], ["6657 竞猜榜", "查看本群命中榜与反向榜"],
["6657 关注 队名 / 取关 队名", "订阅主队开赛提醒（发 6657 关注 查看列表）"], ["6657 查队 队名", "查询战队外号与近期赛程"], ["6657 模式 跟随全局/低频/均衡/高频", "单独设定群模式或跟随全局，保留原有订阅"],
["6657 静音 30 / 解除静音", "临时暂停自动推送（默认 60 分钟）"], ["6657 新手 / 6657 体检", "10 秒上手小卡 / 一键自检排障"], ], }, { title: "帮助", items: [["6657 help", "完整指令表和 tag 列表"]], }, ];
const CARD_KINDS = [
  { kind: "match", title: "赛况卡", desc: "6657 赛况 · 含 BP 选图" },
  { kind: "series_end", title: "系列终局卡", desc: "系列赛结果及可选的高光、预告" },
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
let cardGeneration = 0;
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
function applyPalette(opt) {
  const root = document.documentElement;
  const scheme = opt.dark ? "dark" : "light";
  root.dataset.bsTheme = scheme;
  root.dataset.palette = opt.value;
  root.style.colorScheme = scheme;
  document.querySelector('meta[name="color-scheme"]').content = scheme;
  for (const key of ["bg","fg","accent","mid","line","bar"]) {
    root.style.setProperty("--"+key,opt[key]);
  }
  root.style.setProperty("--accent-rgb", opt.accent.slice(1).match(/../g).map(x=>parseInt(x,16)).join(","));
  root.style.setProperty("--fg-rgb", opt.fg.slice(1).match(/../g).map(x=>parseInt(x,16)).join(","));

}
function renderLive(st) {
  const platforms = st.room?.platforms || [];
  $("ov-live").innerHTML = platforms.map(x => {
    const status = x.live === true ? "on" : x.live === false ? "off" : "unknown";
    return `<li><b>${escapeHtml(x.name)}</b><span class="room-title">${escapeHtml(x.live && x.title || "")}</span><span class="state ${status}">${escapeHtml(x.text || "未知")}</span></li>`;
  }).join("") || "<li>暂无直播数据</li>";
}
function badge(w,i) {
  const png = w.badges?.[i];
  return png && /^[a-zA-Z0-9+/=]+$/.test(png)
    ? `<img class="team-badge" src="data:image/png;base64,${png}" alt="">`
    : `<b class="monogram">${escapeHtml(w.teams[i].slice(0,3).toUpperCase())}</b>`;
}
function renderWatching(st) {
  const w = st.watching || {};
  renderQuickLock(st);
  $("ov-watch-mode").textContent = w.no_match ? "已暂停" : w.active && w.mode === "manual" ? "手动锁定" : "自动匹配";
  $("origin").textContent = w.source_attribution ? "数据来自 " + w.source_attribution : "";
  $("btn-ov-card").disabled = !w.active;
  const board = $("board");
  const teams = w.teams || w.title?.split(/\s+vs\.?\s+/i);
  $("player-panel").hidden = true;
  if (!w.active || teams?.length !== 2) {
    const title = w.no_match ? "今日已暂停观赛" : w.active ? w.title : "等待比赛";
    const desc = w.no_match ? "明天将自动恢复，也可以手动选择比赛。" :
      w.active ? [w.event,w.status_text,w.start_text,w.score,w.map_text].filter(Boolean).join(" · ") :
      w.next_s_text || "开播后自动匹配 S 级赛事，也可以手动选择比赛。";
    board.innerHTML = `<div class="waiting"><strong>${escapeHtml(title || "等待对阵")}</strong><span>${escapeHtml(desc)}</span></div>`;
    return;
  }
  const team = i => `<div class="side">${badge({...w,teams},i)}<b>${escapeHtml(teams[i])}</b></div>`;
  const parts = String(w.score||"").match(/^(\d+)\s*:\s*(\d+)$/);
  const score = parts ? `<span>${parts[1]}</span><i>:</i><span>${parts[2]}</span>` : "VS";
  const maps = (w.map_rows || []).map((m,i)=>{
    const live = m.state === "live";
    const played = m.s1 != null && m.s2 != null && m.state !== "pending";
    const label = played ? escapeHtml(m.s1+" : "+m.s2) : "待赛";
    return `<div class="map-row${live?" in-play":""}"><span>${live?'<i class="dot"></i>':String(i+1).padStart(2,"0")}</span><b>${escapeHtml(m.name)}</b><strong>${label}</strong></div>`;
  });
  const status = [w.status_text,w.start_text].filter(Boolean).join(" · ");
  const mapLabel = maps.length ? maps.join("") : escapeHtml(w.map_text || "");
  board.innerHTML = `<div class="broadcast">
    <div class="event"><span>${escapeHtml(w.event || "CS2")}</span><b>${escapeHtml(w.bo || "")}</b></div>
    <div class="duel">${team(0)}<div class="tally"><div>${score}</div><small>${w.status==="live"?'<i class="dot"></i>':""}${escapeHtml(status)}</small></div>${team(1)}</div>
    </div>${mapLabel?`<div class="map-strip" data-count="${maps.length}">${mapLabel}</div>`:""}`;
  if (!w.players?.length) return;
  $("player-panel").hidden = false;
  $("stat-map").textContent = w.status === "completed" ? "全场" : w.current || "当前地图";
  const rating = w.status==="completed" && w.players.flat().every(p=>Number.isFinite(p.rating));
  const best = Math.max(...w.players.flat().map(p=>p.adr||0),1);
  $("rosters").innerHTML = w.players.map((rows,i)=>{
    const body = [...rows].sort((a,b)=>rating?b.rating-a.rating:(b.adr||0)-(a.adr||0)).map(p=>{
      const diff = p.k-p.d;
      const adr = Number.isFinite(p.adr) ? p.adr.toFixed(1) : "—";
      const bar = Number.isFinite(p.adr) ? Math.max(0,p.adr/best*100) : 0;
      return `<tr><th scope="row">${escapeHtml(p.nick)}</th><td>${escapeHtml(p.k)}</td><td>${escapeHtml(p.a??"—")}</td><td>${escapeHtml(p.d)}</td><td class="${diff>0?'positive':'negative'}">${diff>0?'+':''}${diff}</td>
       <td><div class="damage${bar===100?' top':''}"><span>${adr}</span><i><b style="width:${bar}%"></b></i></div></td>${rating?'<td>'+p.rating.toFixed(2)+'</td>':''}</tr>`;
    }).join("");
    return `<table class="player-table ${rating?'final':''}"><thead><tr><th scope="col"><div>${badge({...w,teams},i)}${escapeHtml(teams[i])}</div></th><th>K</th><th>A</th><th>D</th><th>+/-</th><th>ADR</th>${rating?'<th>RT</th>':''}</tr></thead><tbody>${body}</tbody></table>`;
  }).join("");
}
function renderQuickLock(st) {
  const sel = $("ov-quick-lock");
  if (!sel) return;
  const w = st.watching || {};
  const opts = Array.isArray(st.quick_lock_options) ? st.quick_lock_options : [];
  const featured = opts.filter((o) => o.featured);
  const others = opts.filter((o) => !o.featured);
  let html = '<option value="auto">自动匹配 · S 级</option><option value="no_match">今日没在看比赛</option>';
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
function renderStatus(st) { currentStatus = st;
if (isPreview && previewConfig) {
  const c=previewConfig;
  st.active_preset=c.global_push_mode||"balanced";
  for (const row of st.groups||[]) {
    const own = st.group_modes?.[row.group_id];
    const freq = row.result_frequency && row.result_frequency!=="inherit" ? row.result_frequency : (own?"follow":c.result_frequency);
    const ok = c.external_score_enabled && c.external_score_provider!=="none" && row.cards && row.cards_active;
    row.mode_effective=own||st.active_preset;
    row.result_effective=!ok || !c.map_end_push_enabled ? "off" :
      freq==="follow" ? (row.mode_effective==="high"?"map":"series") : freq;
    row.watch_effective=!!(ok && c.watch_card_push_enabled && row.mode_effective==="high");
    row.card_notes=[];
    if (st.quiet_groups?.[row.group_id]) row.card_notes.push("临时静音中");
    if (!row.cards_active) row.card_notes.push("未订阅开播或推梗");
    else if (!row.cards) row.card_notes.push("本群图卡已关闭");
    else if(!ok) row.card_notes.push("赛事数据已停用");
    else if(!c.map_end_push_enabled) row.card_notes.push("自动战报总开关已关");
    else if(freq==="off") row.card_notes.push("本群赛果已关闭");
  }
}
if (st.version) $("page-version").textContent = "v" + st.version;
renderLive(st);
renderWatching(st);
const platform = (st.room?.platforms || []).find(p=>p.live) || st.room?.platforms?.[0];
const channel = platform ? platform.name + " " + platform.text : "暂无直播数据";
$("mobile-status").innerHTML = `<span class="state ${platform?.live ? "on" : "off"}">${escapeHtml(channel)}</span><span>弹幕 <b id="mobile-mpm">—</b> 条/分</span><span>详情 ↓</span>`;
$("mobile-status").hidden = !st.watching?.active;

const push = st.push || {};
setValue($("ov-push"), push.text || "—", push.state === "running" ? "is-on" : "is-standby");
$("ov-push-hint").textContent = st.score_delivery?.text || push.hint || "";
const modeLabel=({low:"低频",balanced:"均衡",high:"高频"})[st.active_preset]||"均衡";
const info=st.score_delivery||{};
const last=info.last_poll ? " · 最近核对 "+new Date(1000*info.last_poll).toLocaleTimeString("zh-CN",{hour12:false}):"";
$("delivery-note").innerHTML=`<strong>全局${modeLabel}</strong><span>${escapeHtml((info.text||push.hint||"等待盯场")+last)}</span>`;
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
["今日高位", `${n((g) => g.daily_top)} 个群`], ["赛果订阅", `${n((g) => g.cards && g.cards_active && g.result_effective!=="off")} 个群`], ];
$("ov-groups").innerHTML = rows.length
? items.map(([k, v]) => `<div><dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd></div>`).join("")
: '<div class="text-secondary">还没有群，去「群管理」添加。</div>';
}
async function loadOverviewCard() { const img = $("ov-card-img");
const empty = $("ov-card-empty");
const note = $("ov-card-note");
img.classList.add("d-none"); note.textContent = ""; empty.textContent = "正在生成赛况卡…";
empty.classList.remove("d-none");
try { const data = await apiPost("dashboard/cards/preview", { kind: "match" });
if (data.empty || (data.sample && !isPreview) || !(data.image_url || data.image_base64)) { img.removeAttribute("src");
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
{ field: "cards", label: "图卡" }, ];
function groupCell(row, col) { const on = Boolean(row[col.field]);
let disabled = false;
let note = "";
if (col.field === "meme_push") { if (row.meme_opted_out) note = '<span class="badge bg-red-lt">已退出推梗</span>';
else if (on && row.meme_default) note = '<span class="cell-note is-muted">默认开</span>';
}
if (col.field === "cards" && !row.cards_active) { disabled = true;
note = '<span class="cell-note is-muted">先开提醒或推梗</span>';
}
if (on && ["daily_top","meme_push"].includes(col.field) && row.mode_effective==="low")
  note = '<span class="cell-note is-muted">低频暂停</span>';
const label = `群 ${row.group_id} ${col.label}`;
return `<td data-label="${col.label}"><div class="cell-sw"><label class="form-check form-switch m-0"><input class="form-check-input group-switch" type="checkbox" role="switch" data-gid="${escapeHtml(row.group_id)}" data-field="${col.field}" aria-label="${escapeHtml(label)}" ${on ? "checked" : ""} ${disabled ? "disabled" : ""} /></label>${note}</div></td>`;
}
function renderGroupTable(rows) { const body = $("group-rows");
if (!rows.length) { body.innerHTML = '<tr><td colspan="8"><p class="empty-note mb-0">还没有群。在上方输入 QQ 群号添加，或在群里发「6657 开播提醒 开」。</p></td></tr>';
return;
}
const qmap = (currentStatus && currentStatus.quiet_groups) || {};
body.innerHTML = rows
.map((r) => { const rem = Number(qmap[r.group_id] || 0);
const qCell = rem > 0
? `<td data-label="临时静音"><div class="d-flex align-items-center gap-1"><span class="badge bg-yellow-lt">剩 ${Math.max(1, Math.ceil(rem / 60))}分</span><button type="button" class="btn btn-sm btn-outline-secondary group-quiet-btn" data-gid="${escapeHtml(r.group_id)}" data-mins="0">解除</button></div></td>`
: `<td data-label="临时静音"><div class="d-flex align-items-center gap-1"><button type="button" class="btn btn-sm btn-outline-secondary group-quiet-btn" data-gid="${escapeHtml(r.group_id)}" data-mins="30">静音30m</button><button type="button" class="btn btn-sm btn-outline-secondary group-quiet-btn" data-gid="${escapeHtml(r.group_id)}" data-mins="60">1h</button></div></td>`;
const gmodes = (currentStatus && currentStatus.group_modes) || {};
const curMode=gmodes[r.group_id]||"inherit";
const names={low:"低频",balanced:"均衡",high:"高频"};
const inherited=names[currentStatus?.active_preset]||"均衡";
const modes={inherit:"跟随全局 · "+inherited,...names};
const mCell=`<td data-label="模式"><select class="form-select form-select-sm group-mode-sel" aria-label="群 ${escapeHtml(r.group_id)} 模式" data-gid="${escapeHtml(r.group_id)}">${Object.entries(modes).map(([k,v])=>`<option value="${k}" ${curMode===k?"selected":""}>${v}</option>`).join("")}</select></td>`;
const result = r.result_frequency || "inherit";
const active = {map:"每图",series:"终局",off:"关闭"}[r.result_effective];
const options={inherit: "默认"+(result==="inherit"&&active?" · "+active:""),series:"仅发终局",map:"每张地图",off:"关闭赛果"};
const select=`<select class="form-select form-select-sm group-results" aria-label="群 ${escapeHtml(r.group_id)} 赛果频率" data-gid="${escapeHtml(r.group_id)}">${Object.entries(options).map(([k,v])=>`<option value="${k}" ${k===result?"selected":""}>${v}</option>`).join("")}</select>`;
const stopped=active==="关闭"&&["series","map"].includes(result);
const resultCell=`<td data-label="赛果频率"><div>${select}${stopped?'<small class="text-secondary">推送未开启</small>':""}</div></td>`;
const summary=[r.watch_effective?"首张赛况":"",r.result_effective==="map"?"每图与终局":r.result_effective==="series"?"仅终局":""].filter(Boolean).join(" · ")||"不发图卡";
const history=r.last_delivery||{};
const when=history.at?new Date(history.at*1000).toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit",hour12:false})+" ":"";
const what={golive:"首卡",map:"单图",final:"终局"}[history.kind];
const msg={sent:"已提交",queued:"排队中",muted:"静音",skipped:"已跳过",failed:"发送失败"}[history.status];
const last=what && msg ? `<small class="receipt">${escapeHtml(when+what+msg+(history.detail?" · "+history.detail:""))}</small>`:"";
const notes=r.card_notes?.length?`<small class="card-reason">${escapeHtml(r.card_notes.join(" · "))}</small>`:"";
return `<tr data-gid="${escapeHtml(r.group_id)}"><th scope="row">${escapeHtml(r.group_id)}<small class="card-summary">${summary}</small>${notes}${last}</th>${mCell}${GROUP_COLS.map((c) => groupCell(r, c)).join("")}${resultCell}${qCell}</tr>`;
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
function bindGroupTable() { $("group-rows").addEventListener("change", async (ev) => {
const choice=ev.target.closest(".group-results");
if(choice){
  choice.disabled=true;
  try {
    const response=await apiPost("dashboard/groups/update",{group_id:choice.dataset.gid,field:"result_frequency",value:choice.value});
    if (!response?.saved) throw Error("未保存赛果设置");
    currentStatus.groups=response.groups;
    renderStatus(currentStatus);toast("本群赛果频率已保存");
  } catch(e){renderGroupTable(currentStatus.groups);toast(errText(e),false);}
  finally{choice.disabled=false;}
  return;
}
const input = ev.target.closest(".group-switch");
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
function mountPalette(col, input, options) {
  const panel = document.createElement("div");
  panel.className = "sb-palette";
  const grid = document.createElement("div");
  grid.className = "sb-swatches";
  grid.setAttribute("role", "group");
  grid.setAttribute("aria-label", "赛事图卡配色");
  const preview = document.createElement("img");
  preview.width = 600;
  preview.height = 383;
  const status = document.createElement("span");
  status.setAttribute("aria-live", "polite");
  col.querySelector("label").append(status);
  function choose(opt) {
    applyPalette(opt);
    input.value = opt.value;
    status.textContent = opt.label + (opt.value === "cobalt" ? "（默认）" : "");
    preview.alt = opt.label + " · G2 对 1W 终局示例";
    preview.src = new URL("./assets/themes/" + opt.value + ".png", import.meta.url).href;
    for (const btn of grid.children) btn.setAttribute("aria-pressed", String(btn.value === input.value));
  }
  for (const opt of options) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.value = opt.value;
    btn.style.backgroundColor = opt.bg;
    btn.style.color = opt.accent;
    btn.textContent = opt.label;
    btn.onclick = () => {
      choose(opt);
      input.dispatchEvent(new Event("change", {bubbles:true}));
      updateDirty();
    };
    grid.append(btn);
  }
  input.hidden = true;
  panel.append(preview,grid);
  col.append(panel);
  choose(options.find(o => o.value === input.value) || options[0]);
}
let appliedPalette;
// The dashboard and offline preview render the same catalogue.
const pages = {
  match: ["赛事战报", "M8 3h8v6a4 4 0 0 1-8 0ZM8 5H4v2q0 4 4 4m8-6h4v2q0 4-4 4m-4 2v7m-4 0h8"],
  live: ["直播提醒", "M3 6h18v13H3zM8 2l4 4 4-4m-6 8 5 2.5-5 2.5z"],
  chat: ["弹幕与看点", "M3 4h18v13H9l-5 4v-4H3zM7 9h10M7 13h5"],
  meme: ["烂梗与榜单", "M4 4h16v16H4zM8 15v-3m4 3V8m4 7v-5"],
  play: ["竞猜与关注", "M12 3l3 6 6.5 1-4.8 4.6 1.2 6.4-5.9-3-5.9 3 1.2-6.4L2.5 10 9 9Z"],
  theme: ["主题外观", "M3 4h18v12H3zM8 20h8m-4-4v4M7 9h1m3 0h1m3 0h1"],
  preset: ["推送模式", "M4 6h16M4 12h16M4 18h16M8 4v4m8 2v4m-6 2v4"],
  system: ["系统维护", "M4 3h16v7H4zM4 14h16v7H4zM8 7h1m-1 11h1"],
};
let prefsPage = "match", catalog, fields = [], saving = false, seriesSize = 3, cardSettings;
const previewAliases = {Vitality:["蜜蜂哥"]};
const inDetail = () => document.body.classList.contains("is-expert");
function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}
// Preserve unrounded values from previous installs. The API and JSON use seconds.
function displayUnit(f, value){
  const unit = {tonight_override_ttl_sec:[3600,"小时"],live_notify_cooldown_sec:[60,"分钟"],onair_await_sec:[60,"分钟"]}[f.key];
  return unit && (value % unit[0] === 0) ? unit : [1,f.unit];
}
function optionField(f, value) {
  const radio = f.kind === "radio";
  const row = el(radio ? "fieldset" : "div", "pref-row");
  row.dataset.key = f.key;
  row.dataset.kind = f.kind;
  row.id = "row-" + f.key;
  const id = "field-" + f.key;
  const title = el(radio ? "legend" : "label", "pref-title", f.title);
  if (!radio) title.htmlFor = id;
  const hint = el("span", "pref-hint", f.hint);
  hint.id = id + "-hint";
  const attrs = (input, suffix="") => {
    input.id = id + suffix;
    input.name = f.key;
    if (f.hint) input.setAttribute("aria-describedby", hint.id);
    return input;
  };
  if (radio) {
    row.append(title);
    const group = el("div","pref-choices");
    for(const [key, label] of Object.entries(f.choices)){
      const input = attrs(el("input","visually-hidden"),"-"+key);
      input.type="radio"; input.value=key; input.checked=key===value;
      const item = el("label","",label);
      item.htmlFor=input.id;
      group.append(input,item);
    }
    row.append(group);
    if(f.hint) row.append(hint);
  } else if(f.kind === "bool") {
    const input = attrs(el("input","pref-switch"));
    input.type="checkbox"; input.checked=!!value;
    input.setAttribute("role","switch");
    if(f.hint) title.append(hint);
    row.append(input,title);
  } else if (f.kind === "palette") {
    const input = attrs(el("select"));
    for(const item of PALETTES) input.add(new Option(item.label,item.value));
    input.value=value;
    row.append(title,input);
    mountPalette(row,input,PALETTES);
  } else {
    const input = attrs(el(f.kind === "textarea" ? "textarea" : "input","form-control"));
    const control = el("div","pref-control");
    if (f.kind==="textarea") input.rows=2;
    else input.type=f.kind;
    if(f.kind==="number"){
      input.required=true;
      const [scale, name] = displayUnit(f, value);
      input.dataset.scale=scale;
      input.min=f.min / scale;
      value = value==null ? "" : value / scale;
      input.step=f.step;
      input.inputMode = f.step===1 ? "numeric" : "decimal";
      if(f.max!=null) input.max=f.max / scale;
      const unit = el("span","unit",name);
      unit.id=id+"-unit";
      control.append(input,unit);
      const range = f.max!=null ? `${f.min}–${f.max}` : `≥ ${f.min}`;
      if(!f.hint) hint.textContent = range + " " + f.unit;
      input.setAttribute("aria-describedby",unit.id+" "+hint.id);
    } else {
      if(f.kind==="time") input.required=true;
      if(f.key==="cjk_font_path") input.placeholder="自动查找中文字体";
      if(["douyu_rid","douyu_room_id","douyin_web_rid"].includes(f.key)) input.inputMode="numeric";
      control.append(input);
    }
    input.value=value ?? "";
    row.append(title,control);
    if(hint.textContent) row.append(hint);
  }
  return row;
}
function createSettingsNav(){
  for(const [key,[name,path]] of Object.entries(pages)){
    const button = el("button","prefs-link");
    button.type="button";button.dataset.go=key;
    button.innerHTML=`<svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>${name}`;
    button.addEventListener("click",()=>openPrefs(key));
    $("prefs-links").append(button);
  }
  $("prefs-query").addEventListener("input",filterPrefs);
  $("prefs-query").addEventListener("keydown",e=>{
    if(e.key==="Escape") {e.preventDefault();$("prefs-query").value="";filterPrefs();}
  });
  $("prefs-groups").onclick=()=>{switchTab("groups");$("tab-groups").focus();};
  $("edit-list").onclick=showReview;
  $("btn-cfg-import").onclick=()=>$("inp-cfg-import").click();
  $("cfg-form").addEventListener("click",e=>{
    const button=e.target.closest("[data-bo]");
    if(!button) return;
    seriesSize=Number(button.dataset.bo);
    updateTimeline(readForm());
  });
}
function openPrefs(page, focus=true) {
  prefsPage=page;
  $("prefs-query").value="";
  filterPrefs();
  if(focus) $("prefs-title").focus({preventScroll:true});
  if($("panel-settings").getBoundingClientRect().top < 0) $("panel-settings").scrollIntoView({block:"start"});
}
function filterPrefs() {
  if(!catalog) return;
  const detail = inDetail();
  if(!detail && prefsPage==="system") prefsPage="match";
  const query=$("prefs-query").value.toLowerCase().trim();
  const nav = $("prefs-links");
  for(const btn of nav.children){
    btn.hidden=btn.dataset.go==="system" && !detail;
    if(!query && btn.dataset.go===prefsPage) btn.setAttribute("aria-current","page");
    else btn.removeAttribute("aria-current");
  }
  $("prefs-title").textContent=query ? "搜索结果" : pages[prefsPage][0];
  let count=0;
  for(const f of fields){
    const relevant = query ? f.terms.includes(query) : f.page===prefsPage;
    const visible = relevant && (!f.advanced || detail || !!query);
    $("row-"+f.key).hidden=!visible;
    if (visible) count++;
  }
  for(const block of $("prefs-fields").children) {
    block.hidden=!block.querySelector(".pref-row:not([hidden])");
    block.querySelector("h3").textContent=(query ? pages[block.dataset.page][0]+" / " : "")+block.dataset.title;
  }
  $("preset-cards").hidden = query ? !"推送模式低频均衡高频".includes(query) : prefsPage!=="preset";
  $("prefs-backup").hidden = query ? !"系统维护配置备份导入导出json".includes(query) : prefsPage!=="system";
  $("prefs-alias").hidden = query ? !"竞猜与关注自定义战队外号".includes(query) : prefsPage!=="play";
  const special = !$("preset-cards").hidden || (detail && (!$("prefs-alias").hidden||!$("prefs-backup").hidden));
  $("prefs-count").hidden=!query;
  $("prefs-count").textContent=count ? `找到 ${count} 项设置` : special ? "相关工具" : "没有匹配的设置，试试「赛果」或「竞猜」。";
}
function mountFields(config, panel, keepSnapshot=false) {
  catalog=panel || catalog || EMBEDDED_PANEL;
  fields=[];
  const host=$("prefs-fields");
  host.replaceChildren();
  for(const [page,blocks] of Object.entries(catalog.sections)){
    for(const b of blocks) {
      const block=el("section","pref-block");
      block.dataset.page=page; block.dataset.title=b.title;
      block.append(el("h3","",b.title));
      for(const def of b.fields){
        const f={...def,page,terms:[pages[page][0],b.title,def.title,def.key,def.hint,...Object.values(def.choices||{})].join(" ").toLowerCase()};
        fields.push(f);
        const row=optionField(f,config[f.key]??f.default);
        if(f.key==="result_frequency") {
          row.classList.add("freq");
          const demo=el("div","bo-demo");
          demo.innerHTML=`<div class="bo-bar"><span>打满时的推送示例</span><div role="group" aria-label="切换赛制示例">${[1,3,5].map(n=>`<button type="button" data-bo="${n}">BO${n}</button>`).join("")}</div></div><ol id="bo-track" aria-live="polite"></ol><p id="bo-caption"></p>`;
          row.append(demo);
        }
        if(f.key==="danmaku_meme_max_per_hour"||f.key==="prediction_settlement_notice"){
          row.append(el("p","pref-example"));
        }
        block.append(row);
      }
      host.append(block);
    }
  }
  if(!keepSnapshot) {
    lastConfigSnapshot = JSON.stringify(readForm());
    const key = config.match_palette || "cobalt";
    const fingerprint=JSON.stringify([key, config.card_theme, config.cjk_font_path,
      config.player_stats_enabled, config.series_next_match_enabled, config.series_highlight_enabled]);
    if (cardSettings !== fingerprint) { cardsLoaded=false; cardGeneration++; }
    cardSettings=fingerprint;
    appliedPalette=key;
  }
  filterPrefs();
  updateDirty();
}
function readForm(){
  const values={};
  for(const f of fields) {
    const input=$("cfg-form").elements.namedItem(f.key);
    values[f.key]=f.kind==="bool" ? input.checked :
      f.kind==="number" ? (Number.isFinite(input.valueAsNumber)?input.valueAsNumber*Number(input.dataset.scale):null) : input.value;
  }
  return values;
}
function getPatch(draft=readForm()){
  const saved=JSON.parse(lastConfigSnapshot || "{}");
  return Object.fromEntries(Object.entries(draft).filter(([k,v])=>v!==saved[k]));
}
function updateTimeline(c) {
  if(!$("bo-track")) return;
  const freq=c.result_frequency;
  const source=c.external_score_enabled && c.external_score_provider!=="none";
  const enabled=c.map_end_push_enabled && source;
  for(const button of document.querySelectorAll(".bo-bar button")){
    button.setAttribute("aria-pressed",String(Number(button.dataset.bo)===seriesSize));
  }
  let cells="";
  for(let i=1;i<=seriesSize;i++){
    const last=seriesSize===i;
    const send=enabled && (last||freq!=="series");
    const label=!send ? "不推送" : last ? "系列战报" : freq==="follow" ? "仅高频群" : "单图战报";
    cells+=`<li class="${!send?"skip":last?"end":""}"><span>图 ${i}</span><strong>${label}</strong></li>`;
  }
  $("bo-track").innerHTML=cells;
  $("bo-caption").textContent = !source ? "赛事数据已停用，暂时无法自动推送战报。" :
    !enabled ? "赛果推送已关闭，保留当前频率设置。" :
    seriesSize===1 ? "BO1 只有一张图，结束后只发一张系列战报。" :
    freq==="follow" ? "低频和均衡群仅收终局，高频群逐图接收。可在群管理中单独指定。" :
    freq==="series" ? "跟随全局的群只收终局。单独设过群模式或赛果频率的群按自己的设置接收。" :
    "跟随全局的群逐图接收，最后一图只发终局。单独设过群模式或赛果频率的群按自己的设置接收。";
}
function updateDirty(){
  if(!catalog) return;
  const c=readForm(), patch=getPatch(c);
  const count=Object.keys(patch).length;
  $("save-bar").classList.toggle("d-none",count===0);
  $("edit-list").textContent=`查看 ${count} 项修改`;
  const dirtyPages=new Set();
  for(const field of fields){
    const changed=Object.hasOwn(patch,field.key);
    $("row-"+field.key).classList.toggle("pending",changed);
    if(changed)dirtyPages.add(field.page);
  }
  for(const btn of $("prefs-links").children) btn.classList.toggle("pending",dirtyPages.has(btn.dataset.go));
  updateTimeline(c);
  const say=(k,text)=>$("row-"+k).querySelector(".pref-example").textContent=text;
  say("danmaku_meme_max_per_hour", !c.meme_push_enabled_global ? "推梗总开关已关，高频弹幕暂停推送。" :
    !c.danmaku_meme_push_enabled ? "高频弹幕已关闭，当前规则暂不生效。" :
    `${c.danmaku_meme_window_sec??"—"} 秒内至少 ${c.danmaku_meme_min_senders??"—"} 人发出 ${c.danmaku_meme_min_count??"—"} 次，间隔至少 ${c.danmaku_meme_min_interval_sec??"—"} 秒，每小时最多 ${c.danmaku_meme_max_per_hour??"—"} 条。`);
  say("prediction_settlement_notice",!c.prediction_enabled ? "竞猜已关闭，已保留开盘和通知设置。" :
    !c.external_score_enabled||c.external_score_provider==="none" ? "赛事数据已停用，无法自动开启竞猜。" :
    `下一场开盘 ${c.prediction_window_minutes??"—"} 分钟，${c.prediction_bare_reply?"允许直接回复 1 或 2":"需发送「6657 竞猜 1」等指令"}。`);
}
function showValue(f,v) {
  if(f.kind==="bool") return v ? "开启" : "关闭";
  if(f.kind==="palette") return PALETTES.find(p=>p.value===v)?.label||v;
  if(v==null || v==="") return "未填写";
  if(f.kind==="number") {
    const [n,u]=displayUnit(f,v);
    return String(v/n)+" "+u;
  }
  return f.choices?.[v] || String(v);
}
function showReview(){
  const c=readForm(), before=JSON.parse(lastConfigSnapshot);
  const list=$("edit-lines"); list.replaceChildren();
  for(const f of fields.filter(f=>c[f.key]!==before[f.key])){
    const li=el("li"), title=el("b","",pages[f.page][0]+" / "+f.title);
    const one=el("span","",showValue(f,before[f.key])+" → "+showValue(f,c[f.key]));
    const edit=el("button","btn","编辑");edit.type="button";
    edit.onclick=()=>{$("review-dialog").close();revealField(f);};
    li.append(title,one,edit);list.append(li);
  }
  $("review-dialog").showModal();
}
function revealField(f){
  if(f.advanced && !inDetail()) _v2ApplyExpertMode(true);
  switchTab("settings");
  openPrefs(f.page,false);
  const row=$("row-"+f.key);
  row.scrollIntoView({block:"center"});
  const input=row.querySelector("input:checked, button[aria-pressed=true]")||row.querySelector("input,textarea,button");
  input?.focus({preventScroll:true});
  return input;
}
function stagePatch(patch){
  if(!patch || typeof patch!=="object" || Array.isArray(patch)) throw Error("请选择有效的设置文件");
  const next=readForm();
  let found=0;
  for(const f of fields){
    if(!Object.hasOwn(patch,f.key)) continue;
    let v=patch[f.key];
    if(f.kind==="time" && typeof v==="string") v=v.padStart(5,"0");
    if(typeof v!==typeof f.default || (f.choices && !Object.hasOwn(f.choices,v))
      || (f.kind==="palette"&&!PALETTES.some(p=>p.value===v))
      || (f.kind==="time"&&!/^([01]\d|2[0-3]):[0-5]\d$/.test(v))
      || (f.kind==="number"&&(!Number.isFinite(v)||v<f.min||(f.max!=null&&v>f.max)||(f.step===1&&!Number.isInteger(v))))) {
      throw Error(f.title+" 的值无效，请检查后重试");
    }
    next[f.key]=v;
    found++;
  }
  if(!found) throw Error("未找到可导入的面板设置");
  mountFields(next,null,true);
  if(Object.keys(getPatch()).length) showReview();
  else toast("当前设置已经一致");
}
async function saveSettings(ev){
  ev.preventDefault();
  if(saving) return;
  const patch=getPatch();
  if(!Object.keys(patch).length) return;
  for(const f of fields) {
    if(!Object.hasOwn(patch,f.key)) continue;
    const inp=$("field-"+f.key);
    if(inp&&!inp.checkValidity()){
      revealField(f);
      inp.reportValidity();
      return;
    }
  }
  saving=true;
  $("panel-settings").inert=true;
  $("btn-save").disabled=$("edit-list").disabled=$("btn-reload-cfg").disabled=true;
  try {
    const result=await apiPost("dashboard/config/save",{config:patch});
    if(!result?.saved || !result.config) throw Error("保存未确认，修改已保留");
    mountFields(result.config);
    toast(isPreview?"已应用于本次预览，刷新后复原":`已保存 ${result.changed?.length??0} 项设置`);
    if(!$("panel-cards").classList.contains("d-none")&&!cardsLoaded)loadAllCards();
    try {renderStatus(await apiGet("dashboard/status"));} catch(_){toast("已保存，状态刷新失败",false);}
  } catch(e){toast(errText(e),false);}
  finally {
    saving=false;
    $("panel-settings").inert=false;
    $("btn-save").disabled=$("edit-list").disabled=$("btn-reload-cfg").disabled=false;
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
try { const data = await apiPost("dashboard/cards/preview", { kind });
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
const generation = ++cardGeneration;
for (const c of CARD_KINDS) {
  await loadCardTile(c.kind);
  if (generation !== cardGeneration) { $("btn-cards-all").disabled = false; return; }
}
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
if (op.action === "switch")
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
function previewImage(file) { return "./preview/" + file; }
async function apiPost(path, body) { if (bridge) return bridge.apiPost(path, body || {});
if (path === "dashboard/groups/update") return previewGroupUpdate(body || {});
if(path==="dashboard/groups/batch"){
 for(const g of previewStatus.groups) previewGroupUpdate({...body,group_id:g.group_id});
 return {status:previewStatus};
}
if (path === "dashboard/cards/preview") { const file = PREVIEW_CARD_FILES[(body && body.kind) || ""];
if (!file) throw new Error("未知卡片");
return { ok: true, kind: body.kind, sample: true, note: "离线图卡样例", image_url: previewImage(file), mime: "image/png" };
}
if (path === "dashboard/monitor") { previewStatus.monitor_active = false;
previewStatus.push = { state: "idle", text: "待命", hint: "已手动停止，换场后恢复" };
return { ok: true, action: "stop", message: "预览里已把样例改成停止，不会影响线上。" };
}
if (path === "dashboard/config/save") { const patch = { ...((body && body.config) || {}) };
const changed = Object.keys(patch).filter(k=>patch[k]!==previewConfig[k]);
previewConfig = { ...previewConfig, ...patch };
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
if(body.field==="result_frequency") row.result_frequency=body.value;
else row[body.field] = Boolean(body.enabled);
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
if (action === "match_card") text = `${arg || "G2 vs 1W"} 1:1 · Dust2 10:7` + note;
else if (action === "switch") text = (arg ? `已切换：${arg}` : "请填队名") + note;
else if (action === "meme_push_preview") text = "【新烂梗】样例内容" + note;
else if (action === "live_status") text = "斗鱼：直播中\n抖音：未开播" + note;
else throw new Error("预览里没有这个功能");
const result = { ok: true, action, text, sent: false };
if (action === "match_card") result.image_url = previewImage("card-match.png");
if (body.send) result.text = text + "\n（预览里不会向 QQ 发送。）";
return result;
}
async function loadAll() { const [st, cfg, help] = await Promise.all([apiGet("dashboard/status"), apiGet("dashboard/config"), apiGet("dashboard/help")]);
renderStatus(st);
if (!saving && $("save-bar").classList.contains("d-none") &&
    (!catalog || JSON.stringify(cfg.config)!==lastConfigSnapshot)) mountFields(cfg?.config || {}, cfg?.panel);
renderHelp(help);

}
function switchTab(name) {
if (!$("tab-"+name) || !$("tab-"+name).offsetWidth) name="overview";
 document.querySelectorAll("#section-tabs .nav-link").forEach((btn) => { const on = btn.getAttribute("data-tab") === name;
btn.classList.toggle("active", on);
btn.setAttribute("aria-selected", on ? "true" : "false");
btn.tabIndex = on ? 0 : -1;
});
document.querySelectorAll(".tab-panel").forEach((panel) => { panel.classList.toggle("d-none", panel.getAttribute("data-panel") !== name);
});
if(name==="overview" && currentStatus && bridge)refreshHeat();
if (name === "cards" && !cardsLoaded) loadAllCards();
if (name==="settings" && inDetail()) _v2LoadAliases();
}
function bindTabs() { const allTabs = [...document.querySelectorAll("#section-tabs .nav-link")];
allTabs.forEach((btn) => { btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab")));
btn.addEventListener("keydown", (ev) => { const tabs=allTabs.filter(t=>t.offsetWidth);const i=tabs.indexOf(btn);let j = -1;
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
renderHelp(data.help);
mark();
};
$("preview-off").addEventListener("click", () => loadState("off"));
$("preview-standby").addEventListener("click", () => loadState("standby"));
mark();
}
async function boot() {
if (bridge?.ready) { try { await bridge.ready(); } catch (e) { console.warn(e); } }
bindTabs();
createSettingsNav();
$("mobile-status").onclick = () => {
  $("rail").focus({preventScroll:true});
  $("rail").scrollIntoView({block:"start"});
};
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
$("btn-ov-card").addEventListener("click", () => {
 $("match-dialog").showModal();
 loadOverviewCard();
});
$("btn-go-groups").addEventListener("click", () => switchTab("groups"));
$("btn-cards-all").addEventListener("click", () => loadAllCards());
$("btn-reload-cfg").addEventListener("click", ()=>{
  mountFields(JSON.parse(lastConfigSnapshot));
  toast("未保存的修改已放弃");
});
$("cfg-form").addEventListener("submit", saveSettings);
try { const params = new URLSearchParams(location.search);
if (isPreview) { const startState = params.get("preview") === "off" ? "off" : "standby";
const data = await loadPreviewFixtures(startState);
previewStatus = data.st;
previewConfig = data.cfg.config;
bindPreviewButtons();
renderStatus(previewStatus);
mountFields(previewConfig);
renderHelp(data.help);

} else { await loadAll();
}
const startTab = params.get("tab");
if (startTab) switchTab(startTab);
if (params.get("advanced") === "open") _v2ApplyExpertMode(true);
if(Object.hasOwn(pages,params.get("section"))) openPrefs(params.get("section"),false);
} catch (e) { toast("面板数据没加载出来：" + errText(e), false);
}
}
const EMBEDDED_STATUS_IDLE = {"version": "1.1.1", "plugin": "astrbot_plugin_sb6657", "monitor_active": false, "room": {"is_live": false, "unknown": false, "state": "not_live", "platforms": [{"id": "douyu", "name": "斗鱼", "live": false, "text": "未开播", "title": ""}]}, "watching": {"active": false}, "push": {"state": "idle", "text": "待命", "hint": "", "meme_global": true}, "highlight": {"enabled": true, "connected": false, "state": "standby", "state_text": "待命", "hint": ""}, "danmaku": {"enabled": true, "connected": false, "state": "standby", "state_text": "待命", "hint": "", "global": true, "has_optins": false}, "groups": [], "telemetry": {"uptime_sec": 0, "counters": {"pushes_sent": 0, "cards_rendered": 0, "highlights_pushed": 0}, "sources": {}, "recent_pushes": []}, "danmaku_radar": {"msgs_per_min": 0, "peak_msgs_per_min": 0, "unique_senders_per_min": 0, "hype_level": "低", "hype_code": "calm", "top_phrases": [], "state": "offline", "connected": false}, "predictions": {"recent_matches": [], "groups_count": 0}, "team_watch": {}, "active_preset": "balanced", "quiet_groups": {}, "group_modes": {}, "score_delivery": {"state": "waiting", "text": "自动仅选 S / S+，其他比赛可用 6657 换 队名"}};
const EMBEDDED_STATUS_WATCHING = {"version": "1.1.1", "plugin": "astrbot_plugin_sb6657", "monitor_active": true, "room": {"is_live": true, "unknown": false, "state": "live", "platforms": [{"id": "douyu", "name": "斗鱼", "live": true, "text": "直播中", "title": "玩机器 · 6657"}, {"id": "douyin", "name": "抖音", "live": false, "text": "未开播", "title": ""}]}, "watching": {"active": true, "no_match": false, "mode": "auto", "match_id": "dual:2400795", "title": "G2 vs 1W", "teams": ["G2", "1W"], "badges": ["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"], "map_rows": [{"name": "Mirage", "state": "done", "s1": 9, "s2": 13}, {"name": "Ancient", "state": "done", "s1": 13, "s2": 6}, {"name": "Dust2", "state": "live", "s1": 10, "s2": 7}], "current": "Dust2", "players": [[{"nick": "huNter-", "k": 18, "a": 4, "d": 8, "adr": 107.1, "rating": null}, {"nick": "MATYS", "k": 15, "a": 3, "d": 9, "adr": 90.7, "rating": null}, {"nick": "HeavyGod", "k": 14, "a": 2, "d": 10, "adr": 87.3, "rating": null}, {"nick": "r1nkle", "k": 9, "a": 2, "d": 8, "adr": 58.4, "rating": null}, {"nick": "NertZ", "k": 7, "a": 5, "d": 13, "adr": 46.1, "rating": null}], [{"nick": "fame", "k": 16, "a": 2, "d": 12, "adr": 93.3, "rating": null}, {"nick": "Ax1Le", "k": 11, "a": 4, "d": 11, "adr": 86.5, "rating": null}, {"nick": "ArtFr0st", "k": 10, "a": 2, "d": 9, "adr": 58.7, "rating": null}, {"nick": "nafany", "k": 7, "a": 0, "d": 15, "adr": 39.5, "rating": null}, {"nick": "BELCHONOKK", "k": 4, "a": 2, "d": 16, "adr": 36.7, "rating": null}]], "status": "live", "status_text": "进行中", "score": "1 : 1", "map_text": "Dust2 10:7", "source_attribution": "5EPlay + 完美电竞", "bo": "BO3", "event": "PGL 新加坡 Major 2026"}, "push": {"state": "running", "text": "运行中", "hint": "", "meme_global": true}, "highlight": {"enabled": true, "connected": true, "state": "connected", "state_text": "已连接", "hint": "", "has_optins": true}, "danmaku": {"enabled": true, "connected": true, "state": "connected", "state_text": "已连接", "hint": "", "global": true, "has_optins": true}, "groups": [{"group_id": "100000001", "live_notify": true, "meme_push": true, "cards": true, "cards_active": true, "daily_top": true, "last_delivery": {"kind": "golive", "status": "sent"}}, {"group_id": "100000002", "live_notify": true, "meme_push": false, "cards": true, "cards_active": true, "daily_top": false}, {"group_id": "100000003", "live_notify": true, "meme_push": true, "cards": true, "cards_active": true, "daily_top": false}], "telemetry": {"uptime_sec": 0, "counters": {"pushes_sent": 0, "cards_rendered": 0, "highlights_pushed": 0}, "sources": {}, "recent_pushes": []}, "danmaku_radar": {"msgs_per_min": 286, "peak_msgs_per_min": 512, "unique_senders_per_min": 143, "hype_level": "活跃", "hype_code": "high", "top_phrases": [{"text": "这也能翻", "count": 64, "senders": 51}, {"text": "猎爹", "count": 42, "senders": 38}, {"text": "稳住", "count": 31, "senders": 27}], "state": "live", "connected": true}, "predictions": {"recent_matches": [], "groups_count": 0}, "team_watch": {}, "active_preset": "balanced", "quiet_groups": {}, "group_modes": {"100000001": "high", "100000002": "low"}, "quick_lock_options": [{"match_id": "dual:2400795", "label": "G2 vs 1W · PGL 新加坡 Major", "featured": true}], "score_delivery": {"state": "ready", "text": "已锁定比赛，等待下一次图终或终局"}};
const EMBEDDED_CONFIG = {
  "map_end_push_enabled": true,
  "result_frequency": "follow",
  "watch_card_push_enabled": true,
  "player_stats_enabled": true,
  "series_highlight_enabled": true,
  "series_next_match_enabled": true,
  "external_score_enabled": true,
  "external_score_provider": "auto",
  "external_score_poll_sec": 60,
  "onair_await_sec": 900,
  "tonight_override_ttl_sec": 86400,
  "live_notify_enabled_global": true,
  "live_platforms": "douyu,douyin",
  "live_poll_sec": 90,
  "live_notify_cooldown_sec": 1800,
  "live_notify_message": "玩机器开播了。",
  "offline_notify_message": "玩机器下播了。",
  "douyu_room_id": "6657",
  "douyu_rid": "6979222",
  "douyin_web_rid": "67876457927",
  "danmaku_heat_enabled": true,
  "danmaku_meme_push_enabled": true,
  "danmaku_meme_window_sec": 75,
  "danmaku_meme_min_count": 7,
  "danmaku_meme_min_senders": 4,
  "danmaku_meme_min_interval_sec": 180,
  "danmaku_meme_max_per_hour": 6,
  "danmaku_meme_message": "【高频弹幕】{text}",
  "highlight_push_enabled": true,
  "highlight_listen_without_monitor": false,
  "highlight_poll_sec": 120,
  "meme_push_enabled_global": true,
  "meme_push_prefer_submit": true,
  "meme_push_poll_sec": 90,
  "meme_push_min_interval_sec": 120,
  "meme_push_max_per_hour": 10,
  "meme_push_max_batch": 1,
  "meme_push_message": "【新烂梗】{text}",
  "daily_top_enabled": true,
  "daily_top_time": "20:00",
  "max_return_count": 5,
  "max_item_chars": 300,
  "search_max_len": 50,
  "pool_page_size": 50,
  "prediction_enabled": false,
  "prediction_window_minutes": 5,
  "prediction_bare_reply": true,
  "prediction_close_notify_empty": true,
  "prediction_settlement_notice": "follow",
  "team_watch_enabled": true,
  "match_palette": "cobalt",
  "card_theme": "dark",
  "cjk_font_path": "",
  "global_push_mode": "balanced",
  "timeout_sec": 8,
  "min_interval_sec": 2.0,
  "cache_ttl_sec": 30
};
const EMBEDDED_PANEL = {"sections":{"match":[{"title":"赛果推送","fields":[{"key":"map_end_push_enabled","title":"自动发送战报","kind":"bool","hint":"仅发给订阅群。关闭后仍可手动查赛况。","advanced":false,"default":true},{"key":"result_frequency","title":"默认发送时机","kind":"radio","hint":"","advanced":false,"default":"follow","choices":{"follow":"跟随群模式","series":"仅发终局","map":"每张地图"}}]},{"title":"图卡内容","fields":[{"key":"watch_card_push_enabled","title":"首张赛况卡","kind":"bool","hint":"高频群锁定进行中的比赛后发一次，需双源确认。手动查比分不会开启盯场。","advanced":false,"default":true},{"key":"player_stats_enabled","title":"选手数据","kind":"bool","hint":"有完整数据时展示 K / A / D、ADR 等统计。","advanced":false,"default":true},{"key":"series_highlight_enabled","title":"终局弹幕高光","kind":"bool","hint":"仅展示已采集的内容。","advanced":true,"default":true},{"key":"series_next_match_enabled","title":"下一场预告","kind":"bool","hint":"有后续赛程时附在终局卡底部。","advanced":true,"default":true}]},{"title":"数据与盯场","fields":[{"key":"external_score_enabled","title":"赛事数据总开关","kind":"bool","hint":"赛程、比分与自动竞猜依赖赛事数据。","advanced":true,"default":true},{"key":"external_score_provider","title":"数据来源","kind":"radio","hint":"双源确认后才自动推送赛果。","advanced":true,"default":"auto","choices":{"auto":"5EPlay + 完美电竞","none":"停用"}},{"key":"external_score_poll_sec","title":"赛事刷新间隔","kind":"number","hint":"至少 60 秒，所有群共享缓存。","advanced":true,"default":60,"unit":"秒","min":60,"max":null,"step":"any"},{"key":"onair_await_sec","title":"候选比赛回复时限","kind":"number","hint":"发出列表后，群友可在这段时间内回复场次。","advanced":true,"default":900,"unit":"秒","min":60,"max":null,"step":"any"},{"key":"tonight_override_ttl_sec","title":"手动锁定有效期","kind":"number","hint":"至少 1 小时，默认 24 小时。","advanced":true,"default":86400,"unit":"秒","min":3600,"max":null,"step":"any"}]}],"live":[{"title":"开播与下播","fields":[{"key":"live_notify_enabled_global","title":"直播提醒","kind":"bool","hint":"只给已订阅开播提醒的群发消息。","advanced":false,"default":true},{"key":"live_platforms","title":"检测平台","kind":"radio","hint":"","advanced":false,"default":"douyu,douyin","choices":{"douyu,douyin":"双平台","douyu":"仅斗鱼","douyin":"仅抖音"}},{"key":"live_poll_sec","title":"直播检测间隔","kind":"number","hint":"","advanced":true,"default":90,"unit":"秒","min":60,"max":null,"step":"any"},{"key":"live_notify_cooldown_sec","title":"提醒冷却","kind":"number","hint":"避免短暂断流时重复提醒。","advanced":true,"default":1800,"unit":"秒","min":0,"max":null,"step":"any"}]},{"title":"提醒文案","fields":[{"key":"live_notify_message","title":"开播文案","kind":"textarea","hint":"支持 {platform} 平台、{url} 链接、{room_name} 标题、{owner} 主播","advanced":false,"default":"玩机器开播了。"},{"key":"offline_notify_message","title":"下播文案","kind":"textarea","hint":"支持 {platform} 平台、{url} 链接、{room_name} 标题、{owner} 主播","advanced":true,"default":"玩机器下播了。"}]},{"title":"直播间","fields":[{"key":"douyu_room_id","title":"斗鱼短号","kind":"text","hint":"用于直播间链接。","advanced":true,"default":"6657"},{"key":"douyu_rid","title":"斗鱼真实房间 ID","kind":"text","hint":"用于开播检测和弹幕连接。","advanced":true,"default":"6979222"},{"key":"douyin_web_rid","title":"抖音直播间号","kind":"text","hint":"填写直播间网址末尾的房间号。","advanced":true,"default":"67876457927"}]}],"chat":[{"title":"弹幕热度","fields":[{"key":"danmaku_heat_enabled","title":"开播时统计热度","kind":"bool","hint":"斗鱼开播后常驻，轮播和下播时休眠。只在内存统计，不发群消息，不调用 AI。","advanced":false,"default":true}]},{"title":"高频弹幕","fields":[{"key":"danmaku_meme_push_enabled","title":"推送重复出现的弹幕","kind":"bool","hint":"需同时开启自动推梗，并在群管理中订阅推梗。","advanced":false,"default":true},{"key":"danmaku_meme_window_sec","title":"统计窗口","kind":"number","hint":"","advanced":true,"default":75,"unit":"秒","min":60,"max":180,"step":"any"},{"key":"danmaku_meme_min_count","title":"最少出现次数","kind":"number","hint":"","advanced":true,"default":7,"unit":"次","min":3,"max":50,"step":1},{"key":"danmaku_meme_min_senders","title":"不同发言人数","kind":"number","hint":"","advanced":true,"default":4,"unit":"人","min":2,"max":30,"step":1},{"key":"danmaku_meme_min_interval_sec","title":"两次推送最小间隔","kind":"number","hint":"","advanced":true,"default":180,"unit":"秒","min":30,"max":600,"step":"any"},{"key":"danmaku_meme_max_per_hour","title":"每小时上限","kind":"number","hint":"","advanced":true,"default":6,"unit":"条","min":1,"max":30,"step":1},{"key":"danmaku_meme_message","title":"弹幕文案","kind":"textarea","hint":"用 {text} 插入弹幕原文。","advanced":true,"default":"【高频弹幕】{text}"}]},{"title":"斗鱼看点","fields":[{"key":"highlight_push_enabled","title":"推送直播看点","kind":"bool","hint":"仅在斗鱼真实开播时生效。","advanced":false,"default":true},{"key":"highlight_listen_without_monitor","title":"未盯场时也监听","kind":"bool","hint":"关闭时只在盯场期间监听看点。","advanced":true,"default":false},{"key":"highlight_poll_sec","title":"未连接时复查间隔","kind":"number","hint":"","advanced":true,"default":120,"unit":"秒","min":30,"max":null,"step":"any"}]}],"meme":[{"title":"自动推梗","fields":[{"key":"meme_push_enabled_global","title":"推梗总开关","kind":"bool","hint":"同时控制新梗和高频弹幕，不影响手动查梗。","advanced":false,"default":true},{"key":"meme_push_prefer_submit","title":"优先推送投稿梗","kind":"bool","hint":"","advanced":true,"default":true},{"key":"meme_push_poll_sec","title":"新梗检测间隔","kind":"number","hint":"","advanced":true,"default":90,"unit":"秒","min":60,"max":null,"step":"any"},{"key":"meme_push_min_interval_sec","title":"两次推梗最小间隔","kind":"number","hint":"","advanced":true,"default":120,"unit":"秒","min":30,"max":null,"step":"any"},{"key":"meme_push_max_per_hour","title":"每小时上限","kind":"number","hint":"","advanced":true,"default":10,"unit":"条","min":1,"max":null,"step":1},{"key":"meme_push_max_batch","title":"单次最多推送","kind":"number","hint":"","advanced":true,"default":1,"unit":"条","min":1,"max":3,"step":1},{"key":"meme_push_message","title":"推梗文案","kind":"textarea","hint":"支持 {text}、{id}、{mode}、{match}、{type}","advanced":true,"default":"【新烂梗】{text}"}]},{"title":"今日高位","fields":[{"key":"daily_top_enabled","title":"自动发送榜单","kind":"bool","hint":"在群管理中单独订阅。","advanced":false,"default":true},{"key":"daily_top_time","title":"推送时间","kind":"time","hint":"北京时间，24 小时制。","advanced":false,"default":"20:00"}]},{"title":"查询与搜索","fields":[{"key":"max_return_count","title":"单次返回上限","kind":"number","hint":"","advanced":true,"default":5,"unit":"条","min":1,"max":10,"step":1},{"key":"max_item_chars","title":"单条输出上限","kind":"number","hint":"","advanced":true,"default":300,"unit":"字","min":50,"max":null,"step":1},{"key":"search_max_len","title":"搜索词长度上限","kind":"number","hint":"","advanced":true,"default":50,"unit":"字","min":1,"max":200,"step":1},{"key":"pool_page_size","title":"随机抽取样本量","kind":"number","hint":"","advanced":true,"default":50,"unit":"条","min":20,"max":100,"step":1}]}],"play":[{"title":"胜负竞猜","fields":[{"key":"prediction_enabled","title":"开启竞猜","kind":"bool","hint":"默认关闭。关闭会结束当前窗口，保留历史记录，本场不再开盘。","advanced":false,"default":false},{"key":"prediction_window_minutes","title":"开盘时长","kind":"number","hint":"从下一次开盘起生效。","advanced":true,"default":5,"unit":"分钟","min":1,"max":30,"step":1},{"key":"prediction_bare_reply","title":"允许直接回复参与","kind":"bool","hint":"关闭后只接受「6657 竞猜 1」等指令，普通数字不会记票。","advanced":true,"default":true},{"key":"prediction_close_notify_empty","title":"无人参与时也通知封盘","kind":"bool","hint":"","advanced":true,"default":true},{"key":"prediction_settlement_notice","title":"结算通知","kind":"radio","hint":"仅发给有人参与且允许接收图卡的订阅群。关闭通知仍会记录战绩。","advanced":true,"default":"follow","choices":{"follow":"跟随赛果","on":"单独通知","off":"仅记战绩"}}]},{"title":"主队关注","fields":[{"key":"team_watch_enabled","title":"主队开赛提醒","kind":"bool","hint":"群友可用「6657 关注 G2」订阅。","advanced":false,"default":true}]}],"theme":[{"title":"控制面板与赛事图卡","fields":[{"key":"match_palette","title":"配色","kind":"palette","hint":"","advanced":false,"default":"cobalt"}]},{"title":"烂梗与榜单","fields":[{"key":"card_theme","title":"梗卡与今日高位底色","kind":"radio","hint":"","advanced":true,"default":"dark","choices":{"light":"浅色","dark":"深色"}}]},{"title":"文字渲染","fields":[{"key":"cjk_font_path","title":"中文字体路径","kind":"text","hint":"填写服务器上的字体文件或目录，留空自动查找。","advanced":true,"default":""}]}],"preset":[{"title":"全局默认","fields":[{"key":"global_push_mode","title":"推送模式","kind":"radio","hint":"只影响跟随全局的群。模式不修改功能开关、群订阅或弹幕阈值。","advanced":false,"default":"balanced","choices":{"low":"低频","balanced":"均衡","high":"高频"}}]}],"system":[{"title":"请求与缓存","fields":[{"key":"timeout_sec","title":"请求超时","kind":"number","hint":"赛事接口单独限制在 8–20 秒。","advanced":true,"default":8,"unit":"秒","min":1,"max":null,"step":1},{"key":"min_interval_sec","title":"梗库请求间隔","kind":"number","hint":"限制访问梗库的频率，与比赛刷新间隔无关。","advanced":true,"default":2.0,"unit":"秒","min":0,"max":null,"step":"any"},{"key":"cache_ttl_sec","title":"梗库缓存时间","kind":"number","hint":"","advanced":true,"default":30,"unit":"秒","min":0,"max":null,"step":1}]}]},"presets":{"low":{"global_push_mode":"low"},"balanced":{"global_push_mode":"balanced"},"high":{"global_push_mode":"high"}}};
boot();
let _proAutoTimer = null;
let _proActivityFilter = "all";
let _proLastStatus = null;
function _proRenderRadar(status) {
  const r=status?.danmaku_radar||{};
  const state=isPreview && (!previewConfig?.danmaku_heat_enabled || !previewConfig?.live_platforms?.includes("douyu")) ? "disabled" :
    (r.state||(r.total_observed?"live":"checking"));
  const captions={
    disabled:["未启用","请检查直播平台与「开播时统计热度」开关"],
    checking:["检查中","正在确认斗鱼开播状态"],
    unknown:["状态未知","暂未取得斗鱼开播状态，等待重新查询"],
    offline:["休眠","斗鱼未开播或正在轮播，开播后自动统计"],
    connecting:["连接中","正在连接斗鱼弹幕"],
    waiting:["已连接","正在等待第一条弹幕"],
    reconnecting:["重连中","已暂停显示实时流量，连接恢复后继续统计"],
    unavailable:["不可用","弹幕组件不可用，请检查 aiodouyu 依赖"],
    error:["更新中断","尚未取得最新读数，稍后自动重试"]
  };
  const live=state==="live", badge=$("ov-hype-badge");
  const pair=captions[state]||captions.checking;
  const clsMap={nuclear:"bg-red text-white",high:"bg-orange text-white",warm:"bg-yellow-lt text-yellow",calm:"bg-secondary-lt text-secondary"};
  badge.className="badge ms-auto "+(live && clsMap[r.hype_code]||clsMap.calm);
  badge.textContent=live ? (r.hype_level||"平静") : pair[0];
  for(const [id,k] of Object.entries({"ov-radar-mpm":"msgs_per_min","ov-radar-senders":"unique_senders_per_min","ov-radar-peak":"peak_msgs_per_min","mobile-mpm":"msgs_per_min"})){
    const el=$(id);
    if(el)el.textContent=live && Number.isFinite(r[k])?String(r[k]):"—";
  }
  const list=$("ov-radar-phrases");
  list.replaceChildren();
  const phrases=live && Array.isArray(r.top_phrases) ? r.top_phrases : [];
  let caption=live?(isPreview?"离线样例 · 最近 60 秒":"最近 60 秒 · 每 10 秒刷新"):pair[1];
  if(live && !phrases.length)caption+=r.msgs_per_min?" · 暂无热词":" · 本分钟暂无弹幕";
  $("heat-note").textContent=caption;
  if(phrases.length) {
    const max=Math.max(1,...phrases.map(p=>Number(p.count)||0));
    list.innerHTML=phrases.slice(0,3).map((p,i)=>`<div class="phrase"><span>0${i+1}</span><b>${escapeHtml(p.text)}</b><i><em style="width:${Math.max(0,Number(p.count)||0)*100/max}%"></em></i><span>${Number(p.count)||0} 次</span></div>`).join("");
  }
}
let heatBusy=false;
async function refreshHeat(){
  if(!bridge || heatBusy || document.hidden || !$("tab-overview").classList.contains("active"))return;
  heatBusy=true;
  try {
    const data=await apiGet("dashboard/telemetry");
    _proRenderRadar(data);
  } catch(_){_proRenderRadar({danmaku_radar:{state:"error"}});}
  finally {heatBusy=false;}
}
if(bridge){
  window.setInterval(refreshHeat,10000);
  document.addEventListener("visibilitychange",refreshHeat);
}
function _proRenderSourceHealth(status) { const el = $("ov-source-health");
if (!el) return;
const sources = (status && status.telemetry && status.telemetry.sources) || {};
const names = { sb6657: "烂梗源", douyu: "斗鱼", douyin: "抖音", dual: "5EPlay + 完美电竞" };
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
if (!preds.length) { predEl.innerHTML = '<p class="text-secondary small mb-0">暂无竞猜记录。</p>';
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
function _proInitBindings() {
const arSel = $("sel-autorefresh");
if (arSel) { arSel.addEventListener("change", () => { if (_proAutoTimer) { clearInterval(_proAutoTimer); _proAutoTimer = null; }
const sec = parseInt(arSel.value, 10) || 0;
if (sec > 0) { _proAutoTimer = setInterval(() => { loadAll().catch(e=>toast(errText(e),false));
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
const expBtn = $("btn-cfg-export");
if (expBtn) { expBtn.addEventListener("click", async () => { try { const data = await apiGet("dashboard/config");
const cfg = (data && data.config) || {};
const safe = Object.fromEntries(fields.filter(f=>Object.hasOwn(cfg,f.key)).map(f=>[f.key,cfg[f.key]]));
const blob = new Blob([JSON.stringify(safe, null, 2)], { type: "application/json" });
const url = URL.createObjectURL(blob);
const a = document.createElement("a");
a.href = url;
a.download = "sb6657_config_backup.json";
a.click();
URL.revokeObjectURL(url);
toast("已导出面板配置", true);
} catch (e) { toast("导出失败：" + errText(e), false);
}
});
}
const impInp = $("inp-cfg-import");
if (impInp) { impInp.addEventListener("change", async () => { const file = impInp.files && impInp.files[0];
if (!file) return;
try { const text = await file.text();
const parsed = JSON.parse(text);
stagePatch(parsed?.config??parsed);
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
if (!on && document.querySelector("#section-tabs .active.expert-only")) switchTab("overview");
const btn = $("btn-expert-toggle");
if(btn) btn.setAttribute("aria-pressed",String(!!on));
$("btn-simple-toggle").setAttribute("aria-pressed",String(!on));
filterPrefs();
try { localStorage.setItem("sb6657_expert_mode", on ? "1" : "0"); } catch (_) {}
if (on && !$("panel-settings").classList.contains("d-none")) _v2LoadAliases();
}
function _v2RenderOnboardingAndPresets(status) { const qs = $("quickstart-card");
if (qs) { const hasGroups = Boolean(status && Array.isArray(status.groups) && status.groups.length > 0);
qs.classList.toggle("d-none", hasGroups || _v2QsDismissed);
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
? { user_aliases: previewAliases, builtin_count: 40 }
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
$("btn-simple-toggle").onclick = () => _v2ApplyExpertMode(false);
$("btn-expert-toggle").onclick = () => _v2ApplyExpertMode(true);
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
if(mode==="inherit") delete previewStatus.group_modes[gid];
else previewStatus.group_modes[gid]=mode;
renderStatus(previewStatus);
toast(`群 ${gid} 的预览模式已更新`, true);
} else { const res = await apiPost("dashboard/groups/mode", { group_id: gid, mode });
if (res && res.status) renderStatus(res.status);
toast(res.message || "群模式已保存", true);
}
} catch (e) { sel.value=currentStatus?.group_modes?.[gid]||"inherit"; toast("模式切换失败：" + errText(e), false);
} finally { sel.disabled = false;
}
});
}
const aliasBtn = $("btn-alias-add");
if (aliasBtn) { $("alias-form").addEventListener("submit", async (ev) => { ev.preventDefault(); const team = ($("alias-team").value || "").trim();
const alias = ($("alias-nick").value || "").trim();
if (!team || !alias) return toast("请填写战队名和外号", false);
try { if (!isPreview) await apiPost("dashboard/aliases", { action: "add", team, alias });
else {
  if(!Object.hasOwn(previewAliases,team)) Object.defineProperty(previewAliases,team,{value:[],enumerable:true,configurable:true});
  if(!previewAliases[team].includes(alias)) previewAliases[team].push(alias);
}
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
          previewStatus.watching = previewState === "standby" ? EMBEDDED_STATUS_WATCHING.watching : {active:false,mode:"auto"};
        } else {
          previewStatus.watching = {...EMBEDDED_STATUS_WATCHING.watching,mode:"manual",match_id:val};
        }
        renderStatus(previewStatus);
        toast("已切换锁定状态", true);
      } else {
        const res = await apiPost("dashboard/action", { action: "quick_lock", arg: val });
        toast((res && res.text) || "已更新", true);
        renderStatus(await apiGet("dashboard/status"));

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
else {
 const a=previewAliases[btn.dataset.team]; a.splice(a.indexOf(btn.dataset.alias),1);
 if(!a.length) delete previewAliases[btn.dataset.team];
}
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
