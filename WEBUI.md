# WebUI / 6657管理面板（v2.0.0）

## 入口

1. 打开 AstrBot **管理面板（Dashboard）** → **插件** → **sb6657 烂梗 / 玩机器在播**。
2. 插件详情页和左侧「扩展功能」列表中的 View 名称是 **6657管理面板**（目录 `views/dashboard/`，i18n `views.dashboard.title`）。
3. 页内标题也是「6657管理面板」，不会被插件 `display_name`（「sb6657 烂梗 / 玩机器在播」）覆盖。
4. 标准 **插件配置** 页仍由 `_conf_schema.json` 自动生成（扁平键，与本 View 读写同一套配置）。

图标：根目录 `logo.png`（插件列表）；View 内另有 `views/dashboard/assets/logo.png` 副本（iframe 静态资源不可越出 View 根目录）。

## 布局（v2.0.0 Studio：简洁模式 + 详细模式渐进披露）

前端用 Tabler 1.7.4（MIT，静态 CSS，未引入 Tabler/Bootstrap JS）。中文排版在 Tabler 西文栈后面补了 PingFang SC / Noto Sans SC / Microsoft YaHei。开关用 Tabler 的 `form-switch`，确认框用原生 `<dialog>`，「高级」用原生 `<details>`。

| 分区 | 能力 |
| --- | --- |
| 总览 | 现在在看什么：斗鱼 / 抖音各自开没开播（直播中 / 未开播 / 轮播中）、在看的比赛和比分、自动推送在不在跑、看点状态、高频弹幕状态（已连弹幕 / 待机不连 / 关）；中间是当前赛况卡；右侧是各群情况。 |
| 群设置 | 一张表，一行一个群：开播提醒 / 自动推梗 / 今日高位 / 图终卡，开关点一下就保存。退出推梗的群标「已退出推梗」；没开提醒也没开推梗的群，图终卡开关灰掉。表下面输入群号添加（添加后默认开启开播提醒，推梗和图终卡跟着开）。 |
| 设置 | 常用：开播提醒（总开关、开播文案）、推梗总开关与高频弹幕开关、今日高位（总开关、推送时间）、图卡（图终卡、开播在看卡）、看点。折叠的「高级」：轮询间隔、有效期与冷却、比分来源（含 Cito 地址和 Key）、直播间号、推梗与图卡细节（含高频弹幕文案、统计窗口、次数与不同发送者门槛）。开关拨动即保存；数字和文案改动后出现底部保存条。 |
| 卡片预览 | 赛况卡、图终卡、系列终局卡（含下一场）、开播在看卡、帮助小卡、今日高位，直接在面板里画，不发到群。有合适的真实比赛就用真实比赛，没有就用示例比赛并标明「示例数据」。 |
| 调试 | 常用四项：赛况预览、换场、推一条梗预览、开播状态检查。「危险操作」区：停监控、发到群；发到群先弹确认框，确认后才真的发。发到群的下拉包括赛况卡、开播状态、帮助小卡、今日高位、一条梗、随机 1–5 条 / 最新一条、热门 / 热榜 / 烂榜 / 梗师榜、大赛 / 进行中；不含监控开关等会改状态的操作。 |
| 命令帮助 | 群里真实可用的指令（单发 `6657`、`6657 比分` / `6657 赛况`、`6657 换 队名`、`6657 推梗 关`、`6657 help` 等），以及 `6657 help` 的实际回复。 |

## 后端路由

需 `context.register_web_api` + `astrbot.api.web`：

- `GET  /astrbot_plugin_sb6657/dashboard/status`
- `GET  /astrbot_plugin_sb6657/dashboard/config`
- `POST /astrbot_plugin_sb6657/dashboard/config/save`（可只提交变更的键）
- `POST /astrbot_plugin_sb6657/dashboard/monitor`
- `GET  /astrbot_plugin_sb6657/dashboard/help`
- `POST /astrbot_plugin_sb6657/dashboard/groups/update`（群表里的单个开关：`group_id`、`field` 为 `live_notify` / `meme_push` / `daily_top` / `cards`、`enabled`；只改这一项）
- `POST /astrbot_plugin_sb6657/dashboard/cards/preview`（`kind` 为 `match` / `map_end` / `series_end` / `golive` / `help` / `daily_top`；返回 base64 图片，不向任何群发送）
- `POST /astrbot_plugin_sb6657/dashboard/action`（调试操作，白名单名称；默认只返回给面板，请求体 `send: true` 才发到目标群）
- 兼容保留：`POST dashboard/groups`、`POST dashboard/daily_top/groups`、`GET dashboard/daily_top/preview`

`GET dashboard/status` 返回：`room.platforms`（每个平台 `live` / `text` / `title`）、`watching`（在看的比赛、比分、状态；未开赛时带开赛时间、不显示昨天的比分）、`sendable_actions`、`push`（推送中 / 待命及说明）、`highlight`（看点状态和说明）、`danmaku`（高频弹幕状态：已连弹幕 / 待机不连 / 关）、`groups`（群表的行）。`cito_api_key` 不出现在状态里。

图终卡的按群开关保存在数据目录的 `card_optout_groups.json`（只记关掉的群，默认全开）；图终卡、系列终局卡、开播在看卡都按它过滤。

View 通过 `window.AstrBotPluginView`（兼容 `AstrBotPluginPage`）调用相对路径 `dashboard/...`。

本地没有 AstrBot 时，直接打开 `views/dashboard/index.html`（或用静态服务器）进入预览模式，顶部标明「预览样例，非生产数据」；开关、群表和调试操作只改样例，不会发到 QQ。

## 限制

- 需要较新的 AstrBot（支持 Plugin Views / `register_web_api` / `astrbot.api.web`）。旧版本会跳过注册；插件主体与配置页仍可用。
- 保存配置只写与 `_conf_schema.json` 对齐的键，不另起配置文件。
- 看点走斗鱼官方弹幕；没真开播、轮播、或不在推送中时不会推。
- 高频弹幕与看点共用一条弹幕连接，但面板状态分开显示；轮播 / 未开播只显示待机不连。
