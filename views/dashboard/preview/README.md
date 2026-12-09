预览夹具（样例数据，不是生产配置）。

直接用浏览器打开 `index.html` 就会进入预览模式：没有面板桥时，所有数据来自这里的样例。
- `status.json`：没开播、还没有在看的比赛。
- `status-standby.json`：开播中、在看一场比赛、推送中。
- `card-*.png`：各张卡片的样例图。

## 离线重建预览图

在插件根目录运行：

```bash
python tests/generate_previews.py
```

需要 Pillow 和本地中文字体；也可明确指定字体文件：

```bash
python tests/generate_previews.py --font /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
```

脚本使用 `preview_samples.py`、插件 Logo 和 `fixtures/team_logos/` 中的本地队标，生成 11 种图卡与额外的深色推梗预览，不访问网络、不启动机器人、不发送消息。图内均标注“示例数据”，日期固定为 2026-12-07。

`manifest.json` 记录每张图的尺寸、字节数和 SHA-256。字体、Pillow 版本和本地素材一致时，可重复生成相同结果。`--output-dir` 可指定另一个输出目录；默认更新本目录中的同名 PNG，不修改 JSON 面板数据夹具。
