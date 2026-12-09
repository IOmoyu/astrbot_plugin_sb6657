# 免费 CS2 Live / 比分源调研（2026-11-09）

目标：不依赖 Cito 付费档，也能**真判 BO 系列终局**（系列分 / best-of / completed）。

## 候选表（本环境真机探测）

| 源 | 免费？ | 延迟 | CF/墙 | series score | BO format | completed | 集成难度 | 今夜结论 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Liquipedia MediaWiki** `api.php?action=parse&page=Liquipedia:Matches` | **是，无 key**（须自定义 UA；parse 建议 ≥30–75s 缓存） | 编辑延迟，大赛通常数分钟级 | 本环境 **HTTP 200** | **有**（地图分 `0:3`） | **有**（`(Bo3)`/`(Bo5)`） | **有**（`data-finished="finished"`） | 低：HTML 卡片解析 | **已接入 0.9.1** |
| CitoAPI Free | 是但 **500 次/月**，Live 约 60s | ~60s | 需 key；无 key 401 | 有 | 有 | 有 | 已有 adapter | 保留并列；长盯易耗尽 |
| HLTV.org 页面 | 条款禁爬 | — | **CF challenge**（直连/代理均拦） | — | — | — | 高（浏览器/打码） | 不接 |
| hltv-api.vercel.app | 名义免费 | — | **403 Forbidden** | — | — | — | — | 不可用 |
| 自建 hltv scraper（Playwright / 2Captcha） | 软件免费，验证码可能花钱 | 可变 | 需绕 CF | 可得 | 可得 | 可得 | 高，不适合塞进群 bot | 不接 |
| BO3.gg `api.bo3.gg`（cs2api 所用） | 站点前端用，非正式开放 | 近实时 | **CF Attention Required** | 源码显示有 | 有 | 有 | 中，但本环境过不了 CF | 不接 |
| Crawlora BO3 封装 | 按次计费 | — | 需付费 key | 有 | 有 | 有 | 低 | 非免费 |
| Liquipedia DB / api.liquipedia.net v3 | 商业/申请制；教育开源可申请 | 低 | 无 key → 403 | 有 | 有 | 有 | 低（有 key 后） | 未申请，不接 |
| PandaScore | 有限免费档需注册 | 低 | 无 token 403 | 有 | 有 | 有 | 低 | 非「免 key」 |
| GRID | 商务 | — | — | — | — | — | — | 否 |
| FACEIT Open API | 要 key | — | 无授权 403 | 非 HLTV 大赛为主 | — | — | — | 不适合职业转播 |
| Flashscore / Sofascore | 页面可读，API 403/受限 | — | 反爬 | 不稳定 | — | — | 中高 | 不接 |
| Steam/Valve 公开 | 无职业 BO 比分 | — | — | 无 | 无 | 无 | — | 否 |
| api.csapi.de | 日更非 Live | — | TLS 失败 | 非 Live | — | — | — | 否 |

## 推荐（1–2 条）

1. **主推荐（已落地）：Liquipedia MediaWiki 解析**  
   - `external_score_provider=liquipedia` 或 `auto`（无 Cito key 时）。  
   - 能拿到：队名、赛事、BoN、系列分、完赛标记 → **可真判 BO 终局**。  
   - 不能指望：回合级/炸弹状态；比分依赖 wiki 编辑，大赛通常够用，冷门局可能慢。

2. **可选并列：Cito（有免费 key 时）**  
   - `provider=cito` 或 `auto` + `cito_api_key`。  
   - Live 更细，但 Free 配额不适合通宵高频；**不要买付费档也能先用 Liquipedia**。

双源 fallback 未做成运行时自动切换（避免 silent 错绑）；要切源改配置即可。

## 诚实限制

- Liquipedia **不是**官方实时 feed；终局判定以 wiki 卡片为准。  
- 轮询请 ≥75s，UA 固定为插件标识，勿打爆 parse。  
- HLTV/BO3 在无浏览器过 CF 前，**不能**当作免费稳定源写进 bot。

## 配置（0.9.1）

| 键 | 说明 | 默认 |
| --- | --- | --- |
| `external_score_provider` | `auto` / `liquipedia` / `cito` | `auto` |
| `cito_api_key` | 仅 Cito 需要 | 空 |
| `external_score_poll_sec` | 建议 90 | `90` |

详见 `EXTERNAL_SCORE.md`。
