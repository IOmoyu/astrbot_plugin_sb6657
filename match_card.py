"""Public render functions and plain-text fallbacks for 6657 Sports."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from .daily_top_card import (
        cjk_font_candidates,
        current_cjk_font_path,
        render_cache_context,
        resolve_cjk_fonts,
    )
    from .render_cache_utils import cached_png, file_stamp
except ImportError:
    from daily_top_card import (
        cjk_font_candidates,
        current_cjk_font_path,
        render_cache_context,
        resolve_cjk_fonts,
    )
    from render_cache_utils import cached_png, file_stamp

_FONT_DIR = Path(__file__).resolve().parent / "fonts"
_LATIN_BOLD = (
    str(_FONT_DIR / "BarlowCondensed-Bold.ttf"),
    "/usr/share/fonts/truetype/sand-box/google/Barlow Condensed/BarlowCondensed-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
_LATIN_SEMI = (
    str(_FONT_DIR / "BarlowCondensed-SemiBold.ttf"),
    "/usr/share/fonts/truetype/sand-box/google/Barlow Condensed/BarlowCondensed-SemiBold.ttf",
    str(_FONT_DIR / "BarlowCondensed-Bold.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)
_CJK_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
)
_CJK_BOLD_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Bold.otf",
) + _CJK_CANDIDATES


def _truetype(path: str, size: int):
    from PIL import ImageFont

    p = Path(path)
    if not p.is_file():
        return None
    if p.suffix.lower() == ".ttc":
        for i in (2, 0, 1):  # 2 = SC in Noto CJK collections
            try:
                return ImageFont.truetype(str(p), size=size, index=i)
            except Exception:
                continue
        return None
    try:
        return ImageFont.truetype(str(p), size=size)
    except Exception:
        return None


@lru_cache(maxsize=256)
def _cached_font(paths: Tuple[str, ...], size: int, configured: str, stamps: tuple):
    from PIL import ImageFont

    if paths in (_CJK_CANDIDATES, _CJK_BOLD_CANDIDATES):
        # Use the same verified CJK resolver as daily and meme cards.
        return resolve_cjk_fonts(
            (size,),
            prefer_bold_for=(size,) if paths == _CJK_BOLD_CANDIDATES else (),
            font_path=configured,
        )[size]
    for path in paths:
        f = _truetype(path, size)
        if f is not None:
            return f
    try:
        return ImageFont.load_default(size=size)  # scalable fallback (Pillow >= 10.1)
    except Exception:
        return ImageFont.load_default()


def _font(paths: Tuple[str, ...], size: int):
    # Replacements at the same font path must invalidate this cache as well.
    configured = current_cjk_font_path()
    candidates = (
        cjk_font_candidates(configured)
        if paths in (_CJK_CANDIDATES, _CJK_BOLD_CANDIDATES)
        else paths
    )
    stamps = tuple(file_stamp(p) for p in candidates)
    return _cached_font(paths, size, configured, stamps)


_font.cache_clear = _cached_font.cache_clear


def _has_cjk(text: str) -> bool:
    return any(
        "\u2e80" <= ch <= "\u9fff" or "\uff00" <= ch <= "\uffef" for ch in text or ""
    )


def _fit_font(latin: Tuple[str, ...], text: str, size: int):
    """Font for ``text``: CJK-capable face when the text has Chinese, else Latin condensed."""
    if _has_cjk(text):
        return _font(_CJK_BOLD_CANDIDATES, max(8, int(size * 0.86)))
    return _font(latin, size)


def _text_width(font, text: str) -> float:
    if hasattr(font, "getlength"):
        try:
            return float(font.getlength(text))
        except Exception:
            pass
    box = font.getbbox(text)
    return float(box[2] - box[0])


def _parse_score(score: str) -> Tuple[str, str]:
    raw = (score or "").strip()
    for sep in (" : ", ":", " - ", "-"):
        if sep in raw:
            a, b = raw.split(sep, 1)
            return a.strip() or "-", b.strip() or "-"
    return "-", "-"


def _has_score(a: str, b: str) -> bool:
    return a.isdigit() and b.isdigit()


def _score_text(a: str, b: str, *, compact: bool = False) -> str:
    if not _has_score(a, b):
        return "VS"
    return f"{a}:{b}" if compact else f"{a} : {b}"


def _load_logo(path: Optional[Path], max_h: int = 40, max_w: Optional[int] = None):
    """Logo trimmed to its content and fitted inside max_w x max_h."""
    if not path:
        return None
    src = Path(path)
    if not src.is_file():
        return None
    try:
        from PIL import Image

        im = Image.open(src).convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        mw = int(max_w or max_h)
        scale = min(max_h / max(im.height, 1), mw / max(im.width, 1))
        w = max(1, int(round(im.width * scale)))
        h = max(1, int(round(im.height * scale)))
        return im.resize((w, h), Image.Resampling.LANCZOS)
    except Exception:
        return None


def render_hltv_style_card(
    *,
    title: str,
    team_a: str = "TBD",
    team_b: str = "TBD",
    score: str = "- : -",
    event: str = "",
    bo: str = "",
    footnote: str = "",
    out_path: Optional[Path] = None,
    status: str = "",
    start_label: str = "",
    event_logo: Optional[Path] = None,
    maps: Optional[Sequence[Dict[str, Any]]] = None,
    logo_a: Optional[Path] = None,
    logo_b: Optional[Path] = None,
    banner: str = "",
    prediction_summary: Optional[Dict[str, Any]] = None,
    winner: str = "",
    veto: Sequence[Dict[str, Any]] = (),
) -> Tuple[Optional[Path], str]:
    """Return (path_or_None, text_fallback). Path when Pillow is available.

    ``banner`` is an optional line under the header, e.g. 玩机器在看：A vs B.
    """
    event_name = (event or title or "Match").strip()
    score_a, score_b = _parse_score(score)
    scored = _has_score(score_a, score_b)
    lines = [event_name, f"{team_a}  {_score_text(score_a, score_b)}  {team_b}"]
    winner = (
        winner
        if status in ("completed", "finished") and winner in (team_a, team_b)
        else ""
    )
    if not scored and status in ("live", "completed", "finished"):
        lines.append("暂无比分数据")
    if winner:
        lines.append(f"胜者：{winner}")
    if footnote:
        lines.append(footnote)
    if bo:
        lines.append(bo)
    if start_label:
        lines.append(start_label)
    elif status:
        lines.append(status)
    if banner:
        lines.insert(0, banner)
    text = "\n".join(lines)

    try:
        if __package__:
            from . import sports
        else:
            import sports
    except ImportError:
        return None, text
    return sports.compact(locals()), text


def render_map_end_card(
    *,
    event: str,
    team_a: str,
    team_b: str,
    series: Tuple[Optional[int], Optional[int]],
    map_name: str,
    map_no: int,
    map_score: Tuple[Optional[int], Optional[int]],
    maps: Optional[Sequence[Dict[str, Any]]] = None,
    next_map: str = "",
    final: bool = False,
    bo: str = "",
    players: Optional[Dict[str, Any]] = None,
    footnote: str = "",
    out_path: Optional[Path] = None,
    event_logo: Optional[Path] = None,
    logo_a: Optional[Path] = None,
    logo_b: Optional[Path] = None,
    next_match: Optional[Dict[str, str]] = None,
    series_winner: str = "",
    danmaku_highlight: str = "",
) -> Tuple[Optional[Path], str]:
    """Card pushed when a map (or the series) is over. Returns (path_or_None, one-line text)."""
    s1, s2 = series
    r1, r2 = map_score
    sa = "-" if s1 is None else str(s1)
    sb = "-" if s2 is None else str(s2)
    ra = "-" if r1 is None else str(r1)
    rb = "-" if r2 is None else str(r2)
    winner = series_winner if series_winner in (team_a, team_b) else ""
    if final and not winner and s1 is not None and s2 is not None:
        winner = team_a if s1 > s2 else team_b if s2 > s1 else ""
    scored = _has_score(sa, sb)
    has_map = bool(map_name and map_no > 0 and r1 is not None and r2 is not None)
    result = f"{team_a} {_score_text(sa, sb, compact=True)} {team_b}"
    if final:
        text = result + (f" · 胜者：{winner}" if winner else "")
        if not scored:
            text += " · 系列比分暂无"
    else:
        text = result + (f" · {map_name} {ra}-{rb}" if has_map else " · 单图数据暂无")
    if footnote:
        text += "\n" + footnote

    try:
        if __package__:
            from . import sports
        else:
            import sports
    except ImportError:
        return None, text
    return sports.compact(locals()), text


def render_help_card(
    *,
    summary: Optional[Dict[str, Any]] = None,
    commands: Sequence[Tuple[str, str]] = (),
    hint: str = "",
    footnote: str = "",
    out_path: Optional[Path] = None,
    plugin_logo: Optional[Path] = None,
) -> Tuple[Optional[Path], str]:
    """Small help card for a bare ``6657``: the match in progress (if any) and the common commands.

    ``summary`` keys: team_a, team_b, score ("1 : 0"), status ("live"), detail (one line, e.g.
    "Mirage 12:12・加时"), event, logo_a, logo_b. Returns (path_or_None, plain-text fallback).
    """
    cmds = [(c, d) for c, d in commands if c]
    lines: List[str] = []
    if summary and summary.get("team_a"):
        a, b = _parse_score(str(summary.get("score") or ""))
        st = str(summary.get("status") or "")
        lines.append(
            f"{summary.get('team_a')} {_score_text(a, b, compact=True)} {summary.get('team_b')}".strip()
        )
        if (
            not _has_score(a, b)
            and st in ("live", "completed", "finished")
            and not summary.get("detail")
        ):
            lines.append("暂无比分数据")
        if summary.get("detail"):
            lines[-1] += f" · {summary['detail']}"
    else:
        lines.append("暂无进行中的比赛")
    lines += [f"{c}　{d}" for c, d in cmds]
    if hint:
        lines.append(hint)
    if footnote:
        lines.append(footnote)
    text = "\n".join(lines)

    try:
        if __package__:
            from . import sports
        else:
            import sports
    except ImportError:
        return None, text
    return sports.guide(locals()), text


def render_schedule_card(
    matches: Sequence[Dict[str, Any]],
    *,
    title: str = "今晚 CS2 赛程",
    subtitle: str = "",
    watching_id: str = "",
    out_path: Optional[Path] = None,
) -> Tuple[Optional[Path], str]:
    """Render a broadcast-grade CS2 match slate card (up to 8 matches)."""
    rows = list(matches or [])[:8]
    text_lines = [title]
    for idx, m in enumerate(rows, 1):
        ta = str(m.get("team1") or m.get("team_a") or "TBD")
        tb = str(m.get("team2") or m.get("team_b") or "TBD")
        st = str(m.get("status") or "")
        sc = str(m.get("score") or "")
        tm = str(m.get("time_label") or "")
        tag = (
            "LIVE"
            if st == "live"
            else ("已结束" if st in ("completed", "finished") else (tm or "待赛"))
        )
        mark = (
            " ★在看"
            if watching_id and str(m.get("match_id") or "") == watching_id
            else ""
        )
        a, b = _parse_score(sc)
        mid_txt = (
            sc
            if (st in ("live", "completed", "finished") and _has_score(a, b))
            else "vs"
        )
        text_lines.append(f"{idx}. [{tag}] {ta} {mid_txt} {tb}{mark}")
    if not rows:
        text_lines.append("暂无进行中或即将开始的重点赛事。")
    if subtitle:
        text_lines.append(subtitle)
    text_fallback = "\n".join(text_lines)

    try:
        if __package__:
            from . import sports
        else:
            import sports
    except ImportError:
        return None, text_fallback
    return sports.schedule(locals()), text_fallback


def render_recap_card(
    *,
    velocity: Dict[str, Any],
    watching_text: str = "",
    highlights_count: int = 0,
    pushes_count: int = 0,
    footnote: str = "",
    out_path: Optional[Path] = None,
) -> Tuple[Optional[Path], str]:
    """Render a live stream danmaku velocity & hot-phrases recap card."""
    mpm = int(velocity.get("msgs_per_min") or 0)
    peak = int(velocity.get("peak_msgs_per_min") or 0)
    senders = int(velocity.get("unique_senders_per_min") or 0)
    hype = str(velocity.get("hype_level") or "平静")
    hype_code = str(velocity.get("hype_code") or "calm")
    phrases = list(velocity.get("top_phrases") or [])[:5]

    lines = [
        f"6657 实时热度战报（{hype}）",
        f"弹幕流速：{mpm} 条/分 · 活跃发送者：{senders} 人/分 · 峰值：{peak} 条/分",
    ]
    if watching_text:
        lines.append(f"当前在看：{watching_text}")
    if phrases:
        lines.append("当前弹幕热词：")
        for idx, ph in enumerate(phrases, 1):
            lines.append(
                f"  {idx}. {ph.get('text', '')}（{ph.get('count', 0)}次 / {ph.get('senders', 0)}人）"
            )
    if footnote:
        lines.append(footnote)
    text_fallback = "\n".join(lines)

    try:
        if __package__:
            from . import sports
        else:
            import sports
    except ImportError:
        return None, text_fallback
    return sports.recap(locals()), text_fallback


def render_welcome_card(
    *,
    group_enabled: bool = False,
    preset_name: str = "均衡",
    watching_text: str = "",
    footnote: str = "",
    out_path: Optional[Path] = None,
) -> Tuple[Optional[Path], str]:
    """Render a 0-foundation 10-second Quick-Start card for new users."""
    lines = [
        "玩机器在播 · 10 秒上手指南",
        "1. 开启本群订阅：发 6657 开播提醒 开（开播自动推赛况/看点/高频弹幕）",
        "2. 随时观赛查赛程：6657 赛况 | 6657 赛程 | 6657 换 小蜜蜂",
        "3. 群聊互动：6657 押 队名 | 6657 竞猜榜 | 6657 梗图 | 6657 热度",
        "4. 6657 模式 跟随全局 / 低频 / 均衡 / 高频 · 临时勿扰：6657 静音 30",
    ]
    if watching_text:
        lines.append(watching_text)
    if footnote:
        lines.append(footnote)
    text_fallback = "\n".join(lines)

    try:
        if __package__:
            from . import sports
        else:
            import sports
    except ImportError:
        return None, text_fallback
    return sports.guide(locals()), text_fallback


def render_prediction_card(
    *,
    team_a: str,
    team_b: str,
    event: str = "",
    count_a: int = 0,
    count_b: int = 0,
    pct_a: int = 50,
    pct_b: int = 50,
    settled: bool = False,
    closed: bool = False,
    winner: str = "",
    logo_a: Optional[Path] = None,
    logo_b: Optional[Path] = None,
    footnote: str = "",
    out_path: Optional[Path] = None,
) -> Tuple[Optional[Path], str]:
    """Render a visual CS2 Match Prediction / Support-Ratio card."""
    tot = count_a + count_b
    text_fallback = (
        f"🎲 竞猜：{team_a} vs {team_b}\n"
        f"{team_a} {pct_a}% ({count_a}人) vs {team_b} {pct_b}% ({count_b}人)"
    )
    if footnote:
        text_fallback += "\n" + footnote
    try:
        if __package__:
            from . import sports
        else:
            import sports
    except ImportError:
        return None, text_fallback
    return sports.prediction(locals()), text_fallback


# Only encoded PNG bytes are retained; caller-owned UUID paths are not indexed.
render_hltv_style_card = cached_png(render_cache_context)(render_hltv_style_card)
render_map_end_card = cached_png(render_cache_context)(render_map_end_card)
render_help_card = cached_png(render_cache_context)(render_help_card)
render_schedule_card = cached_png(render_cache_context)(render_schedule_card)
render_recap_card = cached_png(render_cache_context)(render_recap_card)
render_welcome_card = cached_png(render_cache_context)(render_welcome_card)
render_prediction_card = cached_png(render_cache_context)(render_prediction_card)
