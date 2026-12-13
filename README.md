<div align="center">

<img src="logo.png" width="56" alt="SB6657">

# 玩机器观赛助手 · SB6657

**在 QQ 群里跟玩机器看 CS2：开播提醒、赛况与战报图卡、弹幕热度与烂梗库。**

[![AstrBot](https://img.shields.io/badge/AstrBot-QQ-1747c4?style=flat-square)](https://github.com/AstrBotDevs/AstrBot)
[![Version](https://img.shields.io/badge/版本-v1.1.0-1747c4?style=flat-square)](CHANGELOG.md)
[![License](https://img.shields.io/badge/License-MIT-44546a?style=flat-square)](LICENSE)

[快速上手](#快速上手) · [推送模式](#推送模式) · [常用指令](#常用指令) · [面板与推送](WEBUI.md) · [赛事数据与升级](EXTERNAL_SCORE.md) · [更新日志](CHANGELOG.md)

</div>

[![G2 对阵 1W 的实时赛况、单图战报和系列赛终局战报](docs/preview.png)](docs/preview.png)

<p align="center"><a href="views/dashboard/preview/card-match.png">赛况卡</a> · <a href="views/dashboard/preview/card-map-end.png">单图战报</a> · <a href="views/dashboard/preview/card-series-end.png">终局战报</a></p>

## 快速上手

1. **安装**：在 AstrBot 插件管理中粘贴[仓库链接](https://github.com/IOmoyu/astrbot_plugin_sb6657)，或上传 [Release](https://github.com/IOmoyu/astrbot_plugin_sb6657/releases) 中的 ZIP 包。
2. **手动查询**：在 QQ 群发 `6657 赛程` 查看当天比赛，发 `6657 赛况 G2` 查比分，或发 `6657 1` 抽一条梗。手动查询无需订阅，也无需配置模型 API Key。
3. **开启自动推送（可选）**：打开 AstrBot「扩展功能 → 6657 管理面板 → 群管理」添加群，开启「开播提醒」和「图卡」，并在「设置 → 赛事战报」确认开启自动发送战报后保存。

已在 Python 3.12、AstrBot 4.30.4 下验证。从旧版升级请先查看[升级与回滚说明](EXTERNAL_SCORE.md#升级与回滚)。

## 主要功能

- **实时赛况与战报**：展示 BP、逐图比分和选手数据，数据齐全时附带 ADR、KAST 与 Rating。
- **开播提醒与弹幕热度**：支持斗鱼、抖音开播/下播提醒；斗鱼开播时自动统计近一分钟弹幕热度。
- **烂梗与胜负竞猜**：支持随机抽梗、关键词搜梗、近 24 小时热门和每日「今日高位」；可按需开启群内胜负竞猜（默认关闭）。
- **主题配色**：控制面板与赛事图卡共用 18 套配色（默认白底钴蓝），可在「设置 → 主题外观」切换。

<details>
<summary><b>更多样图</b>（赛程、弹幕热度、梗图、竞猜）</summary>

| 近期赛程 | 弹幕热度 |
| :---: | :---: |
| ![赛程](views/dashboard/preview/card-schedule.png) | ![弹幕热度](views/dashboard/preview/card-recap.png) |
| **梗图** | **竞猜** |
| ![梗图](views/dashboard/preview/card-meme.png) | ![竞猜](views/dashboard/preview/card-prediction.png) |

</details>

## 推送模式

以打满三图的 BO3 为例（最后一图只发系列终局卡，不重复发单图卡）：

| 模式 | 比赛图卡 | 其他通知 |
| --- | --- | --- |
| 低频 | 1 张终局 | 开播提醒 |
| 均衡 | 1 张终局 | 开播、推梗、高频弹幕、斗鱼看点、今日高位 |
| 高频 | 1 张开场赛况 + 2 张单图 + 1 张终局 | 同均衡 |

可在面板设置全局默认模式，再为观赛群单独指定「高频」或「每张地图」。详细规则见[面板与推送说明](WEBUI.md)。

## 常用指令

| 用途 | 指令 |
| --- | --- |
| 查开播与当前盯场 | `6657 开播`、`6657 在播` |
| 查赛程与实时赛况 | `6657 赛程`、`6657 赛况`、`6657 赛况 G2` |
| 查近一分钟弹幕热度 | `6657 热度` |
| 抽梗与搜梗 | `6657 1`、`6657 搜 罐头` |
| 梗图与 24 小时热门 | `6657 梗图`、`6657 热门` |
| 参与竞猜与查榜单 | `6657 竞猜 1`、`6657 竞猜 2`、`6657 竞猜榜` |
| 本群模式与帮助 | `6657 模式`、`6657`、`6657 help` |

<details>
<summary><b>管理指令</b>（群管理与全局盯场）</summary>

群主、群管理员或 AstrBot 管理员可修改本群设置：

| 操作 | 示例 |
| --- | --- |
| 开关订阅 | `6657 开播提醒 开`、`6657 推梗 关` |
| 切换本群模式 | `6657 模式 高频`、`6657 模式 跟随全局` |
| 临时静音 | `6657 静音 30`、`6657 解除静音` |
| 主队关注 | `6657 关注 G2`、`6657 取关 G2` |

全局盯场目标仅 AstrBot 管理员可改：`6657 直播列表` 查看候选，`6657 换 G2` 指定比赛，`6657 没看比赛` 暂停盯场，`6657 自动匹配` 恢复自动选场。监控开停、共享外号与 `6657 体检` 同样需要 AstrBot 管理员权限。

</details>

## 常见问题

**能查比分，但没有自动发战报？**  
`6657 赛况` 只是单次查询，用 `6657 在播` 确认当前是否已盯场。自动选场仅在主播开播且存在 S / S+ 赛事时触发，自动战报需等待 5EPlay 与完美电竞双源核对一致。详见[自动推送排查](WEBUI.md#自动推送排查)。

**开了高频，还是只收到终局卡？**  
在「群管理」检查本群的「赛果频率」是否单独指定了「仅发终局」，改回「默认」即可跟随高频模式；同时确认「图卡」和自动战报开关已开启且未静音。

**图卡中文显示为方框？**  
在运行环境安装 Noto Sans CJK 或思源黑体，或在「设置 → 主题外观」填写可用的中文字体路径。

## 数据与许可

运行数据保存在 `data/plugin_data/astrbot_plugin_sb6657/`。代码采用 [MIT 许可](LICENSE)，第三方依赖与素材版权说明见[依赖与第三方组件](DEPENDENCIES_AND_ASSETS.md)。
