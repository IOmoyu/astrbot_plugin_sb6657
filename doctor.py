"""Self-diagnostic Doctor for runtime checks."""
from __future__ import annotations
import os, tempfile
from pathlib import Path
from typing import Any, Dict, List
def _check(code: str, title: str, status: str, detail: str, fix: str = "") -> Dict[str, str]:
    return {"code": code, "title": title, "status": status, "detail": detail, "fix": fix}
def run_doctor(plugin: Any, *, group_id: str = "") -> Dict[str, Any]:
    checks: List[Dict[str, str]] = []; root = Path(__file__).resolve().parent
    try:
        import PIL
        checks.append(_check("pillow", "图卡渲染引擎 (Pillow)", "ok", f"已就绪（Pillow {getattr(PIL, '__version__', '?')}）"))
    except Exception as exc:
        checks.append(_check("pillow", "图卡渲染引擎 (Pillow)", "error", f"未安装或不可用：{exc!r}", "执行 pip install Pillow 即可启用高清比分图卡。"))
    barlow = root / "fonts" / "BarlowCondensed-Bold.ttf"
    checks.append(_check("fonts_latin", "内置电竞字体", "ok" if barlow.is_file() else "warn",
                         "Barlow Condensed 字体完整" if barlow.is_file() else "缺少内置 fonts/BarlowCondensed-Bold.ttf",
                         "" if barlow.is_file() else "请重新完整解压插件包。"))
    cfg = getattr(plugin, "config", {}) or {}
    try:
        try:
            from .daily_top_card import resolve_cjk_fonts  # type: ignore
        except ImportError:
            from daily_top_card import resolve_cjk_fonts  # type: ignore
        resolve_cjk_fonts((20,), font_path=str(cfg.get("cjk_font_path", "") or "") or None)
        checks.append(_check("fonts_cjk", "中文字体", "ok", "已找到可用的中文字体，中文图卡正常渲染"))
    except Exception:
        checks.append(_check("fonts_cjk", "中文字体", "warn", "未检测到可绘制中文的字体", "安装 fonts-noto-cjk 或在 cjk_font_path 指定中文字体。"))
    try:
        try:
            from .douyu_highlight_danmaku import aiodouyu_available  # type: ignore
        except ImportError:
            from douyu_highlight_danmaku import aiodouyu_available  # type: ignore
        ok_ad = aiodouyu_available()
        checks.append(_check("aiodouyu", "斗鱼弹幕与看点引擎", "ok" if ok_ad else "warn",
                             "aiodouyu 可用（含内置兜底）" if ok_ad else "aiodouyu 不可用",
                             "" if ok_ad else "执行 pip install -r requirements.txt。"))
    except Exception as exc:
        checks.append(_check("aiodouyu", "斗鱼弹幕与看点引擎", "warn", f"检测异常：{exc!r}"))
    data_dir = getattr(plugin, "_data_dir", None)
    if data_dir is not None:
        try:
            p = Path(data_dir); p.mkdir(parents=True, exist_ok=True); fd, tmp = tempfile.mkstemp(prefix=".doc_", dir=str(p)); os.close(fd); os.unlink(tmp)
            checks.append(_check("storage", "数据目录读写", "ok", "持久化目录可正常读写"))
        except Exception as exc:
            checks.append(_check("storage", "数据目录读写", "error", f"数据目录不可写：{exc!r}", "检查容器挂载目录权限。"))
    optins = getattr(plugin, "_optin_groups", {}) or {}; enabled = [g for g, r in optins.items() if isinstance(r, dict) and r.get("enabled")]
    checks.append(_check("groups", "群订阅状态", "ok" if enabled else "warn",
                         f"已有 {len(enabled)} 个群开启开播提醒与自动推送" if enabled else "当前还没有任何群开启开播提醒",
                         "" if enabled else "在目标群发「6657 开播提醒 开」或在管理面板添加群号。"))
    if group_id:
        rec = optins.get(group_id) or {}
        if rec.get("enabled"):
            qm = getattr(plugin, "_quiet_mode", None); rem = qm.remaining_sec(group_id) if qm is not None else 0
            if rem > 0:
                checks.append(_check("this_group", f"本群 ({group_id}) 状态", "warn", f"已订阅，当前静音勿扰（剩余约 {max(1, (rem + 59) // 60)} 分钟）", "发「6657 解除静音」可立即恢复。"))
            else:
                checks.append(_check("this_group", f"本群 ({group_id}) 状态", "ok", "本群已开启开播提醒与自动推送"))
        else:
            checks.append(_check("this_group", f"本群 ({group_id}) 状态", "warn", "本群尚未开启开播提醒", "发「6657 开播提醒 开」一键开启！"))
    g_on = bool(cfg.get("live_notify_enabled_global", True))
    checks.append(_check("global_live", "开播提醒总开关", "ok" if g_on else "warn",
                         "全局开播提醒已开启" if g_on else "全局开播提醒总开关已关闭",
                         "" if g_on else "在管理面板「设置」打开开播提醒总开关。"))
    tel = getattr(plugin, "_telemetry", None)
    if tel is not None:
        srcs = (tel.snapshot().get("sources") or {}); down = [k for k, v in srcs.items() if v.get("status") == "down"]
        cd = [k for k, v in srcs.items() if v.get("status") == "cooldown"]
        if down:
            checks.append(_check("sources", "外部数据源连接", "error", f"以下数据源连续失败：{', '.join(down)}", "检查网络或稍后重试。"))
        elif cd:
            checks.append(_check("sources", "外部数据源连接", "warn", f"部分数据源限流冷却中：{', '.join(cd)}", "插件已自动退避。"))
        else:
            checks.append(_check("sources", "外部数据源连接", "ok", "所有数据源状态正常或待命"))
    ok_n = sum(1 for c in checks if c["status"] == "ok"); warn_n = sum(1 for c in checks if c["status"] == "warn")
    err_n = sum(1 for c in checks if c["status"] == "error")
    return {"overall": "error" if err_n else ("warn" if warn_n else "ok"),
            "summary": f"通过 {ok_n} 项 · 提示 {warn_n} 项 · 异常 {err_n} 项",
            "ok_count": ok_n, "warn_count": warn_n, "error_count": err_n, "checks": checks}
def format_doctor_text(report: Dict[str, Any]) -> str:
    icons = {"ok": "✅", "warn": "⚠️", "error": "❌"}; lines = [f"🩺 6657 插件一键体检：{report.get('summary', '')}"]
    for c in report.get("checks") or ():
        lines.append(f"{icons.get(c.get('status', 'ok'), '•')} {c.get('title', '')}：{c.get('detail', '')}")
        if c.get("fix"):
            lines.append(f"   ↳ 建议：{c['fix']}")
    return "\n".join(lines)
