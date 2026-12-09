# 外部赛事数据源说明

插件支持两个免费赛事源，默认 `external_score_provider=auto` 开箱即用：

| 配置 | 说明 |
| --- | --- |
| `external_score_enabled` | 外部赛事总开关，默认 `true`。 |
| `external_score_provider` | `auto`（填了 PandaScore Key 用 PandaScore，否则自动用免 Key 的 Liquipedia）/ `liquipedia` / `pandascore` / `none`。 |
| `pandascore_api_key` | 可选：个人 PandaScore 免费 API Key，仅在后端 Bearer 请求头中使用。 |
| `external_score_poll_sec` | 共享赛程缓存刷新间隔，默认 `60` 秒（多群共用同一份缓存）。 |

## 数据源对比

| 能力 | Liquipedia（默认免 Key） | PandaScore 免费档（需 Key） |
| --- | --- | --- |
| 赛程 / 直播状态 / BO 终局 | 支持 | 支持 |
| 实时单图比分、上下半场与图终卡 | 支持（按需拉取赛事 wikitext） | 不支持 |
| 限流与礼仪 | 仅走 `api.php`、`gzip`、自定义 UA、`parse` ≥ 60s 缓存、请求间隔 ≥ 2.1s、图卡标注 `Source: Liquipedia`（CC-BY-SA） | 单次最多 6 请求、间隔 ≥ 60s、本地限流 50/分 & 900/时、遵守 `Retry-After` |
