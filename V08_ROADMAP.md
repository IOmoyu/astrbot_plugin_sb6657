# v0.8 需求板（IO 2026-11-08 Asia/Shanghai）

## 已定交互（不可破）

1. 开播提醒附赛事列表 A/B/C → 人工确认（硬命令 + 口语）钉死；可换可取消。
2. **未确认前不猜标题**；**确认后才**开始监控直播+赛事相关自动推送。
3. 全命令以 `6657` 开头；口语在 await 窗口可无前缀。

## IO 需求清单

| # | 需求 | 分期 | 本轮状态 |
| --- | --- | --- | --- |
| 1 | 查询当前赛事数据，以 **HLTV 风格图片卡片** 发出 | P2→本轮骨架 | **骨架**：`6657 赛况`/`6657 卡片` Pillow 深色卡 + 文字回退；无外部 HLTV 比分 |
| 2 | 开播后用户确认赛事，**才会**开始监控直播和赛事 | P0 | **已做**：`MonitorGate`；确认/在播设 → arm；取消/下播/赛终/监控停 → disarm |
| 2a | 斗鱼「本场看点」新条目自动推群 | P1 | **v0.9.2 已接线**：无 HTTP 列表；用 aiodouyu 听官方弹幕 `ai_live_highlight_*`，门闩+真实开播+opt-in 才推；夹具已测，真开播待验收 |
| 2b | 高热梗自动推群 | P1 | **门闩**：原推梗轮询仅在 `monitor.active` 时跑；可附轻量「串」 |
| 3 | bot 懂 CS/选手/烂梗，会「串」 | P2 | **轻量**：`persona.maybe_banter` 固定池，非 LLM |
| 4 | 按赛制 BO1/BO3 赛终停推；可手动再开 | P0 | **半自动**：无 BO 比分源 → 日历 `endTime` 软停 + `6657 监控停`；`6657 监控开` 再开 |
| 5 | 玩机器下播提示 | P0 | **已做**：online→offline 边沿 + 冷却；停监控 |
| 6 | WebUI 管理界面（老风格）+ 蛋图标 | P2 | **图标已挂** `logo.png`；Dashboard 页下轮 |
| 7 | 插件图标用蛋图 | P0 | **已做**：`logo.png`（原附件丢失，本轮生成占位蛋标，可替换） |

## 数据源风险

| 源 | 能力 | 风险 |
| --- | --- | --- |
| sb6657 `getMatchList` | 大赛列表 | **无 BO 级 Live / 无地图比分** |
| sb6657 `InProgressMatch` | 投稿关联大赛 | 常 null，不是斗鱼在播 |
| Douyu `betard` | 开/下播、标题、`show_id` | 稳定；`hot_post_list`=鱼吧≠看点 |
| Douyu 本场看点 | 用户截图 UI 存在 | **2026-11-08 公开 japi 猜测路径多为 404**；可能需登录态/签名/App |
| HLTV | 官方比分/卡片 | Cloudflare；本轮不抓，卡片用本地模板 |

## 看点探测摘要（真网）

- 探测日：2026-11-08（Asia/Shanghai）
- `betard/6979222`：`hot_post_list` 为鱼吧热帖标题，非本场看点卡片。
- 猜测路径（`/japi/.../hotPoint|liveMoment|liveappreport|liveinteractive/...`）→ 多数 **404**。
- 房间页 / topic/hotPoint JS 包未扫到可用 list API 字符串。
- **结论**：本轮不伪造看点推送；`douyu_highlights.fetch_highlights` 返回 `[]` + `PROBE_NOTES`；抓到包后再接线。

## 命令增量（0.8）

- `6657 监控开` / `监控停` / `监控状态`
- `6657 赛况` / `6657 卡片 [队A vs 队B]`
- 开播提醒群同时收下播提示（同一 opt-in）

## 下轮候选

1. 真开播联调官方看点弹幕（对照播放器浮层）→ 再做图卡。
2. 轻量 HLTV/第三方 BO 源 + 真比分填卡。
3. AstrBot Dashboard 管理页（监控/群/冷却/看点/梗开关）。
4. 可选 LLM「串」人格（配额敏感时保持规则池）。
5. 用户替换正式蛋图 `logo.png`（若与占位不符）。

## v0.8.1 WebUI

- Plugin View `views/dashboard/` + `webui.py` (`register_web_api`).
- Same flat `_conf_schema` keys; runtime monitor/opt-in status on View.
- Falls back silently if host lacks Plugin Views.

## 看点再探测（2026-11-10 Asia/Shanghai）

- 房间当时在播（`show_id=438258757`）；`getSwitch.roomInfo.aiLiveSummary=1`。
- 官方播放器「看点」列表来自弹幕 `ai_live_highlight_entry` / `ai_live_highlight_refresh`，不是可轮询 HTTP。
- `/wgapi/livenc/match/user/highlight` 仅是 JS 常量，实测 GET 404 / POST 100006。
- `/wgapi/vod/center/getLiveCutVodList` 是观众剪辑点播，不能当本场看点。
- 2026-11-08 猜测的 japi 路径仍 404。`fetch_highlights` 继续返回空。详情：`/workspace/plugin-check/HIGHLIGHTS_PROBE_20261110.md`。

## v0.9.2 本场看点（弹幕，2026-11-10 Asia/Shanghai）

- 不再猜测 japi/wgapi HTTP 列表；`fetch_highlights` 仍返回空。
- 采用现成库 aiodouyu 0.4.11（MIT，vendor + requirements.txt）监听官方类型。
- 仅真实开播时连接；轮播/未开播断开；首包/基线窗口不刷历史。
- 决策与验收说明：`/workspace/plugin-check/HIGHLIGHTS_ALT_20261110.md`。
