"""Professional dark match / map-end cards (HLTV-inspired).

Layout: team logo + large team name on each side, big series score in the middle,
map chips underneath. Type is large on purpose: QQ shows the 900px card at roughly 40%
size on a phone. Barlow Condensed ships inside the plugin (fonts/) because the server
does not have it installed; Noto Sans CJK covers Chinese labels.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from .daily_top_card import (
        cjk_font_candidates, current_cjk_font_path, render_cache_context, resolve_cjk_fonts,
    )
    from .render_cache_utils import cached_png, file_stamp
except ImportError:
    from daily_top_card import (
        cjk_font_candidates, current_cjk_font_path, render_cache_context, resolve_cjk_fonts,
    )
    from render_cache_utils import cached_png, file_stamp

CARD_WIDTH = 900
CARD_HEIGHT = 380  # kept for callers that import it; real height is computed per card

# HLTV-adjacent dark tokens — not the Tabler light meme cards.
BG = (11, 13, 17)
SURFACE = (20, 23, 31)
SURFACE_HI = (28, 32, 43)
BORDER = (42, 47, 61)
ACCENT = (229, 72, 77)
FG = (244, 245, 247)
MUTED = (142, 149, 165)
PILL_BG = (32, 36, 48)
GOLD = (229, 169, 59)
EMERALD = (48, 164, 108)
BLUE_ACCENT = (59, 130, 246)
AMBER = (229, 169, 59)
BORDER_HI = (62, 68, 86)


def _accent_for_status(status: str) -> Tuple[int, int, int]:
    st = (status or "").strip().lower()
    if st in ("completed", "finished"):
        return EMERALD
    if st == "upcoming":
        return BLUE_ACCENT
    return ACCENT


def _detect_tactical_tag(s1: Any, s2: Any) -> str:
    """Return '赛点' or '加时' for CS2 MR12 live maps."""
    try:
        a, b = int(s1), int(s2)
    except (TypeError, ValueError):
        return ""
    if a < 0 or b < 0:
        return ""
    if a >= 12 and b >= 12:
        # OT MR3: win at 16, 19, 22... -> match point at 15, 18, 21 when leading
        ot_target = 16 + 3 * max(0, (min(a, b) - 12) // 3)
        if (a == ot_target - 1 and a > b) or (b == ot_target - 1 and b > a):
            return "加时赛点"
        return "加时"
    if (a == 12 and b < 12) or (b == 12 and a < 12):
        return "赛点"
    return ""


_CS2_MAP_ACCENTS: Dict[str, Tuple[int, int, int]] = {
    "mirage": (232, 182, 74),
    "inferno": (232, 102, 54),
    "dust2": (214, 178, 104),
    "nuke": (74, 152, 232),
    "ancient": (68, 186, 132),
    "anubis": (218, 156, 78),
    "train": (130, 152, 184),
    "overpass": (104, 174, 96),
    "vertigo": (114, 178, 224),
}


def _map_accent_color(name: str) -> Optional[Tuple[int, int, int]]:
    return _CS2_MAP_ACCENTS.get((name or "").strip().lower().replace("de_", ""))


def _parse_bo_num(bo: str) -> int:
    s = (bo or "").upper().strip()
    for d in ("5", "3", "1"):
        if d in s:
            return int(d)
    return 0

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
            (size,), prefer_bold_for=(size,) if paths == _CJK_BOLD_CANDIDATES else (),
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
    candidates = cjk_font_candidates(configured) if paths in (_CJK_CANDIDATES, _CJK_BOLD_CANDIDATES) else paths
    stamps = tuple(file_stamp(p) for p in candidates)
    return _cached_font(paths, size, configured, stamps)


_font.cache_clear = _cached_font.cache_clear


def _has_cjk(text: str) -> bool:
    return any("\u2e80" <= ch <= "\u9fff" or "\uff00" <= ch <= "\uffef" for ch in text or "")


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


def _glyph_box(font, text: str) -> Tuple[int, int, int, int]:
    return font.getbbox(text)


def _draw_text(dr, xy, text: str, font, fill, anchor: str = "la") -> None:
    dr.text(xy, text, fill=fill, font=font, anchor=anchor)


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
    if not _has_score(a,b): return "VS"
    return f"{a}:{b}" if compact else f"{a} : {b}"


def _status_label(status: str, start_label: str) -> Tuple[str, Tuple[int, int, int], Tuple[int, int, int]]:
    """Return (label, bg, fg) for the right-hand status pill."""
    st = (status or "").strip().lower()
    if st == "live":
        return "LIVE", ACCENT, (255, 255, 255)
    if st in ("completed", "finished"):
        return "已结束", PILL_BG, MUTED
    if start_label:
        return start_label, PILL_BG, FG
    if st == "upcoming":
        return "即将开始", PILL_BG, FG
    return "", PILL_BG, FG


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


LIGHT_PLATE = (232, 235, 241)


def _logo_is_dull(logo) -> bool:
    """True when most of the logo is too dark to read on the dark disc (shared rule in team_logos)."""
    try:
        try:
            from .team_logos import needs_light_plate  # type: ignore
        except ImportError:
            from team_logos import needs_light_plate  # type: ignore
        return bool(needs_light_plate(logo))
    except Exception:
        return False


_FALLBACK_COLORS = (
    (184, 62, 68), (196, 132, 44), (56, 118, 186), (48, 144, 108),
    (112, 86, 176), (52, 134, 152), (168, 82, 116), (92, 112, 144),
    (176, 98, 54), (72, 132, 92),
)


def team_initials(name: str) -> str:
    parts = [p for p in (name or "").replace("-", " ").split() if p]
    if len(parts) > 1 and parts[0].lower() in ("the", "team"):
        parts = parts[1:]
    if not parts:
        return "?"
    if len(parts) == 1:
        word = parts[0]
        if _has_cjk(word):
            return word[:2]
        return word.upper() if len(word) <= 4 else word[:2].upper()
    return "".join(p[0] for p in parts[:3]).upper()


_TEAM_BRAND_COLORS: Dict[str, Tuple[int, int, int]] = {
    "vitality": (208, 160, 38),
    "team vitality": (208, 160, 38),
    "g2": (192, 56, 64),
    "g2 esports": (192, 56, 64),
    "navi": (214, 174, 34),
    "natus vincere": (214, 174, 34),
    "spirit": (52, 142, 156),
    "team spirit": (52, 142, 156),
    "falcons": (44, 150, 106),
    "team falcons": (44, 150, 106),
    "mouz": (188, 52, 58),
    "faze": (196, 54, 62),
    "faze clan": (196, 54, 62),
    "liquid": (48, 114, 192),
    "team liquid": (48, 114, 192),
    "astralis": (186, 48, 56),
    "furia": (68, 76, 94),
    "the mongolz": (66, 128, 186),
    "mongolz": (66, 128, 186),
    "aurora": (56, 152, 178),
    "eternal fire": (198, 112, 42),
    "heroic": (176, 62, 68),
    "virtus.pro": (204, 108, 42),
    "complexity": (52, 112, 186),
    "3dmax": (186, 56, 62),
    "tyloo": (188, 52, 58),
    "lynn vision": (56, 126, 188),
    "rare atom": (118, 76, 176),
}


def _fallback_color(name: str) -> Tuple[int, int, int]:
    norm = (name or "?").strip().lower()
    if norm in _TEAM_BRAND_COLORS:
        return _TEAM_BRAND_COLORS[norm]
    h = int(hashlib.sha256(norm.encode("utf-8")).hexdigest()[:8], 16)
    return _FALLBACK_COLORS[h % len(_FALLBACK_COLORS)]


def _wrap_name(name: str, font_for, size_hi: int, size_lo: int, max_w: float, step: int = 4):
    """(lines, font): shrink on one line down to size_lo, then wrap to two lines at size_lo."""
    name = (name or "TBD").strip() or "TBD"
    size = size_hi
    while size >= size_lo:
        f = font_for(name, size)
        if _text_width(f, name) <= max_w:
            return [name], f
        size -= step
    f = font_for(name, size_lo)
    parts = name.split()
    lines: List[str] = []
    if len(parts) >= 2:
        best = None
        for cut in range(1, len(parts)):
            a, b = " ".join(parts[:cut]), " ".join(parts[cut:])
            w = max(_text_width(f, a), _text_width(f, b))
            if best is None or w < best[0]:
                best = (w, [a, b])
        lines = best[1] if best else [name]
    else:
        cur = ""
        for ch in name:
            if cur and _text_width(f, cur + ch) > max_w:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        if cur:
            lines.append(cur)
    out: List[str] = []
    for line in lines[:2]:
        while len(line) > 1 and _text_width(f, line) > max_w:
            line = line[:-1]
        out.append(line)
    return out or [name], f


class _Canvas:
    """Rounded dark card with a red top edge; height is decided by the caller."""

    def __init__(self, height: int, *, accent_color: Tuple[int, int, int] = ACCENT):
        from PIL import Image, ImageChops, ImageDraw, ImageFilter

        self.w, self.h = CARD_WIDTH, int(height)
        self.margin = 20
        self.accent_color = accent_color
        m, w, h = self.margin, self.w, self.h
        self.x0, self.y0 = m, m
        self.inner_w = w - 2 * m
        self.card = [m, m, w - m - 1, h - m - 1]
        radius = 12
        canvas = Image.new("RGB", (w, h), BG).convert("RGBA")
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        c = self.card
        ImageDraw.Draw(sh).rounded_rectangle([c[0] + 2, c[1] + 6, c[2] + 2, c[3] + 6], radius=radius, fill=(0, 0, 0, 105))
        canvas = Image.alpha_composite(canvas, sh.filter(ImageFilter.GaussianBlur(radius=7)))
        body = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(body).rounded_rectangle(c, radius=radius, fill=SURFACE + (255,), outline=BORDER + (255,), width=1)
        canvas = Image.alpha_composite(canvas, body)
        self.img = canvas.convert("RGB")
        self.dr = ImageDraw.Draw(self.img)

    # -- pieces ---------------------------------------------------------
    def header(self, event_name: str, logo_path: Optional[Path], pills: Sequence[Tuple[str, Tuple[int, int, int], Tuple[int, int, int]]]) -> int:
        dr, x0, y0 = self.dr, self.x0, self.y0
        header_h = 76
        pad = 28
        mid = y0 + header_h // 2 + 2
        hx = x0 + pad
        logo = _load_logo(logo_path, max_h=44, max_w=60)
        if logo is not None:
            self.img.paste(logo, (int(hx), int(mid - logo.size[1] // 2)), logo)
            hx += logo.size[0] + 14
        else:
            dr.ellipse([hx, mid - 5, hx + 10, mid + 5], fill=self.accent_color)
            hx += 22
        font_pill = _font(_CJK_BOLD_CANDIDATES, 22)
        pill_h = 36
        px = x0 + self.inner_w - pad
        widths = []
        for label, _bg, _fg in pills:
            widths.append(int(_text_width(font_pill, label) + 28))
        right_edge = px - (sum(widths) + 10 * max(0, len(widths) - 1)) - 16
        avail = max(120, right_edge - hx)
        size = 30
        while size > 20 and _text_width(_fit_font(_LATIN_SEMI, event_name, size), event_name) > avail:
            size -= 2
        font_ev = _fit_font(_LATIN_SEMI, event_name, size) if not _has_cjk(event_name) else _font(_CJK_BOLD_CANDIDATES, size - 4)
        name = event_name
        while len(name) > 4 and _text_width(font_ev, name) > avail:
            name = name[:-1]
        if name != event_name:
            name = name.rstrip() + "…"
        _draw_text(dr, (hx, mid), name, font_ev, FG, anchor="lm")
        for (label, bg, fg), pw in reversed(list(zip(pills, widths))):
            box = [px - pw, mid - pill_h // 2, px, mid + pill_h // 2]
            dr.rounded_rectangle(box, radius=8, fill=bg)
            _draw_text(dr, ((box[0] + box[2]) / 2, mid), label, font_pill, fg, anchor="mm")
            px -= pw + 10
        div_y = y0 + header_h
        dr.line([(x0 + 1, div_y), (x0 + self.inner_w - 2, div_y)], fill=BORDER, width=1)
        return div_y

    def team(self, cx: int, top: int, name: str, logo_path: Optional[Path], color, *, logo_box: int = 132, max_w: int = 292) -> int:
        """Logo above a large name, centred on cx. Returns the bottom y."""
        from PIL import Image, ImageDraw

        dr = self.dr
        cy = top + logo_box // 2
        if logo_path is None:
            try:
                try:
                    from .team_logos import builtin_team_badge
                except ImportError:
                    from team_logos import builtin_team_badge
                logo_path = builtin_team_badge(name)
            except Exception:
                pass
        logo = _load_logo(logo_path, max_h=int(logo_box * 0.76), max_w=int(logo_box * 0.76))
        if logo is not None:
            # soft disc; dark or dull art gets a light disc instead so it never disappears
            r = logo_box // 2
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=LIGHT_PLATE if _logo_is_dull(logo) else SURFACE_HI, outline=BORDER_HI, width=2)
            self.img.paste(logo, (int(cx - logo.size[0] / 2), int(cy - logo.size[1] / 2)), logo)
        else:
            r = logo_box // 2 - 2
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=_fallback_color(name), outline=BORDER_HI, width=2)
            ini = team_initials(name)
            f = _fit_font(_LATIN_BOLD, ini, 62 if len(ini) <= 2 else 50)
            _draw_text(dr, (cx, cy + 2), ini, f, (248, 249, 251), anchor="mm")
        lines, font = _wrap_name(name, lambda t, s: _fit_font(_LATIN_BOLD, t, s), 66, 40, max_w)
        y = top + logo_box + 12
        line_h = int(font.size * 1.08) if hasattr(font, "size") else 60
        for line in lines:
            _draw_text(dr, (cx, y), line, font, color, anchor="ma")
            y += line_h
        return y

    def score(self, cx: int, cy: int, a: str, b: str, size: int = 150, *, best_of: int = 0) -> None:
        dr = self.dr
        font = _font(_LATIN_BOLD, size)
        scored = a.isdigit() and b.isdigit()
        if not scored:
            _draw_text(dr, (cx, cy), "VS", _font(_LATIN_BOLD, int(size * 0.5)), MUTED, anchor="mm")
            return
        ia, ib = int(a), int(b)
        col_a = FG if ia >= ib else MUTED
        col_b = FG if ib >= ia else MUTED
        gap = 18
        colon = ":"
        cw = _text_width(font, colon)
        wa, wb = _text_width(font, a), _text_width(font, b)
        total = wa + cw + wb + 2 * gap
        sx = cx - total / 2
        # optical vertical centre of digits (anchor 'ls' = baseline) — digits have cap height
        asc = font.getbbox("0")
        digit_h = asc[3] - asc[1]
        base = cy + digit_h / 2
        _draw_text(dr, (sx, base), a, font, col_a, anchor="ls")
        _draw_text(dr, (sx + wa + gap, base - digit_h * 0.06), colon, font, MUTED, anchor="ls")
        _draw_text(dr, (sx + wa + gap + cw + gap, base), b, font, col_b, anchor="ls")
        # Series win-pip dots for BO3 / BO5
        need = (best_of // 2) + 1 if best_of in (3, 5) else 0
        if need >= 2:
            pip_r = 5
            pip_gap = 16
            pip_y = int(base + 18)
            # Left team pips (right-aligned to colon left)
            left_start = cx - 26 - (need - 1) * pip_gap
            for idx in range(need):
                px = left_start + idx * pip_gap
                won = idx < ia
                dr.ellipse(
                    [px - pip_r, pip_y - pip_r, px + pip_r, pip_y + pip_r],
                    fill=(GOLD if ia >= need else self.accent_color) if won else SURFACE_HI,
                    outline=BORDER_HI if not won else None,
                    width=1,
                )
            # Right team pips (left-aligned to colon right)
            right_start = cx + 26
            for idx in range(need):
                px = right_start + idx * pip_gap
                won = idx < ib
                dr.ellipse(
                    [px - pip_r, pip_y - pip_r, px + pip_r, pip_y + pip_r],
                    fill=(GOLD if ib >= need else self.accent_color) if won else SURFACE_HI,
                    outline=BORDER_HI if not won else None,
                    width=1,
                )

    def chips(self, cx: int, y: int, maps: Sequence[Dict[str, Any]], *, hot_index: Optional[int] = None, max_w: int = 820) -> int:
        chips = [(i, m) for i, m in enumerate(maps or []) if m.get("name")]
        if not chips:
            return y
        dr = self.dr
        size = 28
        while True:
            font = _fit_font(_LATIN_SEMI, "Dust2", size)
            cjk = _font(_CJK_BOLD_CANDIDATES, int(size * 0.82))
            labels = []
            for i, mp in chips:
                a = "-" if mp.get("s1") is None else str(mp.get("s1"))
                b = "-" if mp.get("s2") is None else str(mp.get("s2"))
                state = mp.get("state")
                nm = str(mp["name"])
                lab = f"{nm}  {a}-{b}" if state in ("done", "live") else f"{nm}  待赛"
                labels.append((i, lab, state, str(mp.get("half") or "") if state == "live" else ""))
            # 待赛 is CJK: measure with the CJK font when present
            widths = [
                int(_text_width(cjk if "待赛" in l else font, l) + (52 if st == "live" else 36))
                for _, l, st, _h in labels
            ]
            gap = 12
            total = sum(widths) + gap * (len(widths) - 1)
            if total <= max_w or size <= 18:
                break
            size -= 2
        chip_h = int(size * 1.7)
        extra = chips_extra_height(maps)
        cur_x = int(cx - total / 2)
        for (i, lab, state, half), w in zip(labels, widths):
            if state == "live":
                box = [cur_x, y, cur_x + w, y + chip_h + extra]
                mp_raw = chips[i][1] if i < len(chips) else {}
                tac = _detect_tactical_tag(mp_raw.get("s1"), mp_raw.get("s2"))
                chip_fill = (212, 46, 54) if not tac else (228, 68, 34)
                dr.rounded_rectangle(box, radius=11, fill=chip_fill, outline=(255, 255, 255), width=2)
                col = (255, 255, 255)
                cy_txt = y + chip_h / 2
                sub_line = f"{half} · {tac}" if (half and tac) else (half or tac)
                if sub_line and extra:
                    half_f = _font(_CJK_BOLD_CANDIDATES, 20)
                    _draw_text(dr, ((box[0] + box[2]) / 2, y + chip_h + extra / 2 - 6), sub_line, half_f, (255, 236, 210) if tac else (255, 232, 232), anchor="mm")
                elif extra:
                    cy_txt = (box[1] + box[3]) / 2 - 2
                _draw_text(dr, ((box[0] + box[2]) / 2, cy_txt), lab, font, col, anchor="mm")
                # Sleek round momentum progress bar at bottom of live chip
                try:
                    r1_v, r2_v = int(mp_raw.get("s1")), int(mp_raw.get("s2"))
                    tot_r = max(1, r1_v + r2_v)
                    bx0, bx1 = box[0] + 12, box[2] - 12
                    by0 = box[3] - 7
                    if bx1 - bx0 >= 40:
                        dr.rounded_rectangle([bx0, by0, bx1, by0 + 3], radius=2, fill=(130, 24, 28))
                        split_x = bx0 + int(round((bx1 - bx0) * (r1_v / tot_r)))
                        if split_x > bx0 + 2:
                            dr.rounded_rectangle([bx0, by0, split_x, by0 + 3], radius=2, fill=(255, 255, 255))
                except (TypeError, ValueError):
                    pass
                cur_x += w + gap
                continue
            top = y + extra // 2
            box = [cur_x, top, cur_x + w, top + chip_h]
            if state == "done":
                dr.rounded_rectangle(box, radius=9, fill=PILL_BG, outline=ACCENT if i == hot_index else None, width=2)
                m_col = _map_accent_color(str(chips[i][1].get("name") or "")) if (i < len(chips) and i != hot_index) else None
                if m_col:
                    dr.rounded_rectangle([box[0] + 6, box[1] + 9, box[0] + 10, box[3] - 9], radius=2, fill=m_col)
                col = FG
            else:
                dr.rounded_rectangle(box, radius=9, outline=BORDER, width=1)
                col = MUTED
            f = cjk if "待赛" in lab else font
            _draw_text(dr, ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2 + 1), lab, f, col, anchor="mm")
            cur_x += w + gap
        return y + chip_h + extra

    def banner(self, y: int, text: str) -> None:
        """Full-width strip: red dot + one line, e.g. 玩机器在看：A vs B."""
        dr = self.dr
        x0, w = self.x0 + 28, self.inner_w - 56
        h = 46
        dr.rounded_rectangle([x0, y, x0 + w, y + h], radius=10, fill=PILL_BG)
        font = _font(_CJK_BOLD_CANDIDATES, 28)
        t = text
        while len(t) > 4 and _text_width(font, t) > w - 80:
            t = t[:-1]
        if t != text:
            t = t.rstrip() + "…"
        tw = _text_width(font, t)
        sx = self.w / 2 - (tw + 30) / 2
        cy = y + h / 2
        dr.ellipse([sx, cy - 7, sx + 14, cy + 7], fill=ACCENT)
        _draw_text(dr, (sx + 30, cy + 1), t, font, FG, anchor="lm")

    def footer(self, text: str) -> None:
        if not text:
            return
        font = _font(_CJK_CANDIDATES, 20)
        _draw_text(self.dr, (self.w / 2, self.card[3] - 18), text[:80], font, MUTED, anchor="ms")


def chips_extra_height(maps: Optional[Sequence[Dict[str, Any]]]) -> int:
    """Extra chip-row height when the map in progress shows its half (上半场 / 下半场 / 加时)."""
    return 30 if any(m.get("name") and m.get("state") == "live" and m.get("half") for m in (maps or [])) else 0


def _geometry():
    pad = 28
    x0 = 20
    inner_w = CARD_WIDTH - 40
    col_cx_left = x0 + pad + 146
    col_cx_right = x0 + inner_w - pad - 146
    return col_cx_left, col_cx_right, CARD_WIDTH // 2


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
    lines = [event_name, f"{team_a}  {_score_text(score_a,score_b)}  {team_b}"]
    winner = winner if status in ("completed", "finished") and winner in (team_a,team_b) else ""
    if not scored and status in ("live", "completed", "finished"): lines.append("暂无比分数据")
    if winner: lines.append(f"胜者：{winner}")
    if footnote: lines.append(footnote)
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
        from PIL import Image  # noqa: F401
    except Exception:
        return None, text

    chips = [m for m in (maps or []) if m.get("name")]
    pills = []
    if bo:
        pills.append((bo.upper() if bo.lower().startswith("bo") else bo, PILL_BG, MUTED))
    slabel, sbg, sfg = _status_label(status, start_label)
    if slabel:
        pills.append((slabel, sbg, sfg))

    cl, cr, cm = _geometry()
    banner_h = 60 if banner else 0
    team_top_off = 24 + banner_h
    # height: header 76 + team block (logo 132 + name) + chips + footer
    name_lines = max(len(_wrap_name(n, lambda t, s: _fit_font(_LATIN_BOLD, t, s), 66, 40, 292)[0]) for n in (team_a, team_b))
    team_h = team_top_off + 132 + 12 + (66 if name_lines == 1 else 100) + 6
    has_pred = bool(prediction_summary and int(prediction_summary.get("total") or 0) > 0)
    pred_h = 54 if has_pred else 0
    has_veto = bool(veto)
    veto_h = 54 if has_veto else 0
    height = 20 + 76 + team_h + (90 + chips_extra_height(chips) if chips else 8) + veto_h + pred_h + 52 + 20
    cv = _Canvas(height, accent_color=_accent_for_status(status))
    div_y = cv.header(event_name, event_logo, pills)
    if banner:
        cv.banner(div_y + 14, banner)
    top = div_y + team_top_off
    scored = score_a.isdigit() and score_b.isdigit()
    col_a = col_b = FG
    if scored:
        if int(score_a) > int(score_b):
            col_b = MUTED
        elif int(score_b) > int(score_a):
            col_a = MUTED
    if winner: col_a, col_b = (GOLD, MUTED) if winner == team_a else (MUTED, GOLD)
    cv.team(cl, top, team_a, logo_a, col_a)
    cv.team(cr, top, team_b, logo_b, col_b)
    cv.score(cm, top + 66, score_a, score_b, best_of=_parse_bo_num(bo))
    if not scored and status in ("live", "completed", "finished"):
        _draw_text(cv.dr, (cm, top + 115), "比分暂无" if not winner else "胜者见金色队名",
                   _font(_CJK_BOLD_CANDIDATES, 19), MUTED, anchor="mm")
    bottom = div_y + team_h
    chips_y = bottom + 24
    if chips:
        chips_y = cv.chips(cm, chips_y, chips) + 16
    if has_veto:
        chips_y = _veto_band(cv, chips_y, veto) + 12
    if has_pred and prediction_summary:
        dr = cv.dr
        # Zero is a valid support rate, not a missing value.
        pa_raw, pb_raw = prediction_summary.get("pct_a"), prediction_summary.get("pct_b")
        pa = int(pa_raw if pa_raw is not None else 50)
        pb = int(pb_raw if pb_raw is not None else 50)
        ca = int(prediction_summary.get("count_a") or 0)
        cb = int(prediction_summary.get("count_b") or 0)
        px0 = cv.x0 + 36
        px1 = cv.x0 + cv.inner_w - 36
        py0 = chips_y + 2
        f_p = _font(_CJK_BOLD_CANDIDATES, 17)
        f_n = _font(_LATIN_BOLD, 20)
        lbl_l = f"本群竞猜  {pa}% ({ca}人)"
        lbl_r = f"({cb}人) {pb}%"
        _draw_text(dr, (px0, py0), lbl_l, f_p, GOLD, anchor="la")
        _draw_text(dr, (px1, py0), lbl_r, f_p, BLUE_ACCENT, anchor="ra")
        by0 = py0 + 24
        bw = px1 - px0
        dr.rounded_rectangle([px0, by0, px1, by0 + 10], radius=5, fill=BLUE_ACCENT)
        split = int(round(bw * (max(6, min(94, pa)) / 100.0)))
        dr.rounded_rectangle([px0, by0, px0 + split, by0 + 10], radius=5, fill=GOLD)
        dr.line([(px0 + split, by0 - 1), (px0 + split, by0 + 11)], fill=SURFACE, width=2)
    cv.footer(footnote)

    if out_path is None:
        out_path = Path("/tmp/sb6657_match_card.png")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv.img.save(out_path, "PNG")
    return out_path, text


def _result_band(cv: _Canvas, y: int, *, map_name: str, map_label: str, r1: Optional[int], r2: Optional[int], winner: str) -> int:
    """Wide band with the finished map's name and round score."""
    dr = cv.dr
    x0, w = cv.x0 + 28, cv.inner_w - 56
    h = 96
    dr.rounded_rectangle([x0, y, x0 + w, y + h], radius=12, fill=PILL_BG)
    cy = y + h // 2
    _draw_text(dr, (x0 + 24, cy), map_label, _font(_CJK_BOLD_CANDIDATES, 24), MUTED, anchor="lm")
    nm = map_name or "-"
    font_nm = _fit_font(_LATIN_BOLD, nm, 52)
    big = _font(_LATIN_BOLD, 74)
    a = "-" if r1 is None else str(r1)
    b = "-" if r2 is None else str(r2)
    win1 = r1 is not None and r2 is not None and r1 > r2
    win2 = r1 is not None and r2 is not None and r2 > r1
    colon_w = _text_width(big, ":")
    wa, wb = _text_width(big, a), _text_width(big, b)
    nm_w = _text_width(font_nm, nm)
    gap = 28
    total = nm_w + gap + wa + colon_w + wb + 28
    sx = cv.w / 2 - total / 2
    _draw_text(dr, (sx, cy), nm, font_nm, FG, anchor="lm")
    sx += nm_w + gap
    _draw_text(dr, (sx, cy + 2), a, big, FG if win1 or not win2 else MUTED, anchor="lm")
    sx += wa + 14
    _draw_text(dr, (sx, cy), ":", big, MUTED, anchor="lm")
    sx += colon_w + 14
    _draw_text(dr, (sx, cy + 2), b, big, FG if win2 or not win1 else MUTED, anchor="lm")
    if winner:
        tag_f = _font(_CJK_BOLD_CANDIDATES, 28)
        name_f = _fit_font(_LATIN_BOLD, winner, 36)
        right = x0 + w - 24
        _draw_text(dr, (right, cy), "胜", tag_f, GOLD, anchor="rm")
        right -= _text_width(tag_f, "胜") + 8
        _draw_text(dr, (right, cy), winner, name_f, GOLD, anchor="rm")
    return y + h



def _veto_band(cv: _Canvas, y: int, veto: Sequence[Dict[str, Any]]) -> int:
    """Compact 1-line Map Veto (BP) summary strip."""
    bans = [str(v.get("map") or "") for v in veto if v.get("action") == "ban" and v.get("map")]
    picks = [str(v.get("map") or "") for v in veto if v.get("action") == "pick" and v.get("map")]
    decs = [str(v.get("map") or "") for v in veto if v.get("action") == "decider" and v.get("map")]
    parts = []
    if picks:
        parts.append("Pick " + " / ".join(picks[:4]))
    if decs:
        parts.append("Decider " + decs[0])
    if bans:
        parts.append("Ban " + " · ".join(bans[:4]))
    if not parts:
        return y
    line = "   |   ".join(parts)
    dr = cv.dr
    x0, w = cv.x0 + 28, cv.inner_w - 56
    h = 42
    dr.rounded_rectangle([x0, y, x0 + w, y + h], radius=8, fill=SURFACE_HI, outline=BORDER, width=1)
    f_tag = _font(_LATIN_BOLD, 20)
    f_txt = _font(_CJK_CANDIDATES, 18)
    cy = y + h // 2
    dr.rounded_rectangle([x0 + 10, cy - 12, x0 + 50, cy + 12], radius=5, fill=PILL_BG)
    _draw_text(dr, (x0 + 30, cy), "BP", f_tag, GOLD, anchor="mm")
    avail = w - 76
    while len(line) > 12 and _text_width(f_txt, line) > avail:
        line = line[:-2] + "…"
    _draw_text(dr, (x0 + 62, cy), line, f_txt, MUTED, anchor="lm")
    return y + h


def _danmaku_highlight_band(cv: _Canvas, y: int, text: str) -> int:
    """Compact 1-line danmaku highlight strip inside a series-end card."""
    msg = (text or "").strip()
    if not msg:
        return y
    dr = cv.dr
    x0, w = cv.x0 + 28, cv.inner_w - 56
    h = 44
    dr.rounded_rectangle([x0, y, x0 + w, y + h], radius=9, fill=SURFACE_HI, outline=BORDER, width=1)
    f_tag = _font(_CJK_BOLD_CANDIDATES, 17)
    f_txt = _font(_CJK_CANDIDATES, 18)
    cy = y + h // 2
    dr.rounded_rectangle([x0 + 10, cy - 13, x0 + 92, cy + 13], radius=6, fill=PILL_BG)
    _draw_text(dr, (x0 + 51, cy), "弹幕高光", f_tag, GOLD, anchor="mm")
    avail = w - 116
    while len(msg) > 10 and _text_width(f_txt, msg) > avail:
        msg = msg[:-2] + "…"
    _draw_text(dr, (x0 + 104, cy), msg, f_txt, FG, anchor="lm")
    return y + h

def _next_match_band(cv: _Canvas, y: int, nxt: Dict[str, str]) -> int:
    """「下一场 HH:MM A vs B」 strip at the bottom of a series-end card."""
    dr = cv.dr
    x0, w = cv.x0 + 28, cv.inner_w - 56
    h = 64
    dr.rounded_rectangle([x0, y, x0 + w, y + h], radius=12, fill=SURFACE_HI)
    cy = y + h // 2
    f_l = _font(_CJK_BOLD_CANDIDATES, 26)
    f_t = _font(_LATIN_BOLD, 40)
    when = str(nxt.get("time") or "")
    a, b = str(nxt.get("team_a") or ""), str(nxt.get("team_b") or "")
    size = 40
    while True:
        f_n = _fit_font(_LATIN_BOLD, a + b, size)
        f_v = _font(_CJK_BOLD_CANDIDATES, 24)
        total = (
            _text_width(f_l, "下一场") + 18
            + (_text_width(f_t, when) + 18 if when else 0)
            + _text_width(f_n, a) + 16 + _text_width(f_v, "vs") + 16 + _text_width(f_n, b)
        )
        if total <= w - 40 or size <= 24:
            break
        size -= 2
    sx = cv.w / 2 - total / 2
    _draw_text(dr, (sx, cy), "下一场", f_l, MUTED, anchor="lm")
    sx += _text_width(f_l, "下一场") + 18
    if when:
        _draw_text(dr, (sx, cy + 1), when, f_t, GOLD, anchor="lm")
        sx += _text_width(f_t, when) + 18
    _draw_text(dr, (sx, cy + 1), a, f_n, FG, anchor="lm")
    sx += _text_width(f_n, a) + 16
    _draw_text(dr, (sx, cy), "vs", f_v, MUTED, anchor="lm")
    sx += _text_width(f_v, "vs") + 16
    _draw_text(dr, (sx, cy + 1), b, f_n, FG, anchor="lm")
    return y + h


def _player_table(cv: _Canvas, y: int, players: Dict[str, Any], names: Tuple[str, str]) -> int:
    """Two side-by-side tables (one per team): nick, K-D, ADR, KAST."""
    dr = cv.dr
    pad = 28
    gap = 16
    panel_w = (cv.inner_w - 2 * pad - gap) // 2
    px_left = cv.x0 + pad
    head_f = _font(_CJK_BOLD_CANDIDATES, 22)
    row_f = _font(_LATIN_SEMI, 32)
    row_h = 50
    top = y
    for k, (key, team) in enumerate((("team1", names[0]), ("team2", names[1]))):
        rows = (players or {}).get(key) or []
        x = px_left + k * (panel_w + gap)
        panel_h = 48 + row_h * len(rows) + 10
        dr.rounded_rectangle([x, top, x + panel_w, top + panel_h], radius=12, fill=SURFACE_HI)
        tf = _fit_font(_LATIN_BOLD, team, 30)
        _draw_text(dr, (x + 18, top + 24), team, tf, FG, anchor="lm")
        cols = (x + panel_w - 190, x + panel_w - 98, x + panel_w - 16)  # K-D, ADR, KAST (right aligned)
        for cx_, lab in zip(cols, ("K-D", "ADR", "KAST")):
            _draw_text(dr, (cx_, top + 24), lab, head_f, MUTED, anchor="rm")
        yy = top + 48
        for r in rows:
            nick = str(r.get("nick") or "?")
            nf = _fit_font(_LATIN_SEMI, nick, 32)
            while len(nick) > 3 and _text_width(nf, nick) > panel_w - 230:
                nick = nick[:-1]
            _draw_text(dr, (x + 18, yy + row_h // 2), nick, nf, FG, anchor="lm")
            kd = f"{r.get('k', '-')}-{r.get('d', '-')}"
            adr = "-" if r.get("adr") is None else f"{float(r['adr']):.0f}"
            kast = "-" if r.get("kast") is None else f"{float(r['kast']) * 100:.0f}%"
            kdn = (r.get("k") or 0) - (r.get("d") or 0)
            _draw_text(dr, (cols[0], yy + row_h // 2), kd, row_f, FG if kdn >= 0 else MUTED, anchor="rm")
            _draw_text(dr, (cols[1], yy + row_h // 2), adr, row_f, FG, anchor="rm")
            _draw_text(dr, (cols[2], yy + row_h // 2), kast, row_f, MUTED, anchor="rm")
            yy += row_h
    longest = max(len((players or {}).get("team1") or []), len((players or {}).get("team2") or []))
    return top + 48 + row_h * longest + 10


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
        if not scored: text += " · 系列比分暂无"
    else:
        text = result + (f" · {map_name} {ra}-{rb}" if has_map else " · 单图数据暂无")
    if footnote: text += "\n" + footnote

    try:
        from PIL import Image  # noqa: F401
    except Exception:
        return None, text

    chips = [m for m in (maps or []) if m.get("name")]
    pills = []
    if bo:
        pills.append((bo.upper() if bo.lower().startswith("bo") else bo, PILL_BG, MUTED))
    pills.append(("系列赛结束" if final else (f"第{map_no}张结束" if has_map else "单图数据暂无"), EMERALD if final else ACCENT, (255, 255, 255)))

    cl, cr, cm = _geometry()
    team_top_off = 24
    name_lines = max(len(_wrap_name(n, lambda t, s: _fit_font(_LATIN_BOLD, t, s), 66, 40, 292)[0]) for n in (team_a, team_b))
    team_h = team_top_off + 132 + 12 + (66 if name_lines == 1 else 100) + 6
    has_players = bool(players and (players.get("team1") or players.get("team2")))
    n_rows = max(len((players or {}).get("team1") or []), len((players or {}).get("team2") or [])) if has_players else 0
    height = 20 + 76 + team_h + 14 + 96 + (18 + 56 + chips_extra_height(chips) if len(chips) > 1 else 0) + (18 + 44 if next_map and not final else 0)
    height += (18 + 48 + 50 * n_rows + 10) if has_players else 0
    show_next = bool(final and next_match and next_match.get("team_a") and next_match.get("team_b"))
    height += (18 + 64) if show_next else 0
    show_hl = bool(final and (danmaku_highlight or "").strip())
    height += (14 + 44) if show_hl else 0
    if not has_map: height -= 42
    height += 52 + 20
    cv = _Canvas(height, accent_color=EMERALD if final else ACCENT)
    div_y = cv.header((event or "").strip() or "Match", event_logo, pills)
    top = div_y + team_top_off
    col_a = col_b = FG
    if s1 is not None and s2 is not None:
        if s1 > s2:
            col_b = MUTED
        elif s2 > s1:
            col_a = MUTED
    if winner and final: col_a, col_b = (GOLD, MUTED) if winner == team_a else (MUTED, GOLD)
    cv.team(cl, top, team_a, logo_a, col_a)
    cv.team(cr, top, team_b, logo_b, col_b)
    cv.score(cm, top + 66, sa, sb)
    y = div_y + team_h + 14
    if has_map:
        map_winner = team_a if r1 > r2 else team_b if r2 > r1 else ""
        y = _result_band(cv, y, map_name=map_name, map_label=f"第{map_no}张", r1=r1, r2=r2, winner=map_winner)
    else:
        result_label = f"胜者：{winner}" if winner else ("系列比分暂无" if final and not scored else
                        "系列终局已确认" if final else "单图数据暂无")
        cv.banner(y, result_label)
        y += 54
    if len(chips) > 1:
        y = cv.chips(cm, y + 18, chips, hot_index=map_no - 1)
    if next_map and not final:
        y += 18
        f_l = _font(_CJK_BOLD_CANDIDATES, 26)
        f_v = _fit_font(_LATIN_BOLD, next_map, 40)
        lab = "下一张"
        wl, wv = _text_width(f_l, lab), _text_width(f_v, next_map)
        sx = cm - (wl + 16 + wv) / 2
        _draw_text(cv.dr, (sx, y + 22), lab, f_l, MUTED, anchor="lm")
        _draw_text(cv.dr, (sx + wl + 16, y + 22), next_map, f_v, FG, anchor="lm")
        y += 44
    if has_players:
        y = _player_table(cv, y + 18, players or {}, (team_a, team_b))
    if show_next:
        y = _next_match_band(cv, y + 18, next_match or {})
    if show_hl:
        y = _danmaku_highlight_band(cv, y + 14, danmaku_highlight)
    cv.footer(footnote)

    if out_path is None:
        out_path = Path("/tmp/sb6657_map_end_card.png")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv.img.save(out_path, "PNG")
    return out_path, text


HELP_TITLE = "6657 烂梗助手"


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
        lines.append(f"{summary.get('team_a')} {_score_text(a,b,compact=True)} {summary.get('team_b')}".strip())
        if not _has_score(a,b) and st in ("live", "completed", "finished") and not summary.get("detail"):
            lines.append("暂无比分数据")
        if summary.get("detail"):
            lines[-1] += f" · {summary['detail']}"
    else:
        lines.append("暂无进行中的比赛")
    lines += [f"{c}　{d}" for c, d in cmds]
    if hint:
        lines.append(hint)
    if "Source: PandaScore" in footnote: lines.append("Source: PandaScore")
    text = "\n".join(lines)

    try:
        from PIL import Image  # noqa: F401
    except Exception:
        return None, text

    has_sum = bool(summary and summary.get("team_a"))
    sum_h = 190 if has_sum else 84
    row_h = 74
    height = 20 + 76 + 16 + sum_h + 12 + row_h * len(cmds) + (46 if hint else 8) + 52 + 20
    cv = _Canvas(height)
    pills: List[Tuple[str, Tuple[int, int, int], Tuple[int, int, int]]] = []
    if has_sum and str(summary.get("status") or "").lower() == "live":
        pills.append(("LIVE", ACCENT, (255, 255, 255)))
    div_y = cv.header(HELP_TITLE, plugin_logo, pills)
    y = div_y + 16
    cm = CARD_WIDTH // 2
    if has_sum:
        sm = summary or {}
        cl, cr = cv.x0 + 28 + 120, cv.x0 + cv.inner_w - 28 - 120
        for cx_, name, logo, dim in (
            (cl, str(sm.get("team_a") or ""), sm.get("logo_a"), False),
            (cr, str(sm.get("team_b") or ""), sm.get("logo_b"), False),
        ):
            cv.team(cx_, y, name, logo, FG, logo_box=84, max_w=240)
        a, b = _parse_score(str(sm.get("score") or ""))
        cv.score(cm, y + 44, a, b, size=96)
        detail = str(sm.get("detail") or "")
        if not detail and not _has_score(a,b) and sm.get("status") in ("live", "completed", "finished"): detail = "暂无比分数据"
        if detail:
            _draw_text(cv.dr, (cm, y + 150), detail, _font(_CJK_BOLD_CANDIDATES, 26), MUTED, anchor="mm")
        y += sum_h
    else:
        _draw_text(cv.dr, (cm, y + 40), "暂无进行中的比赛", _font(_CJK_BOLD_CANDIDATES, 32), MUTED, anchor="mm")
        y += sum_h
    cv.dr.line([(cv.x0 + 28, y), (cv.x0 + cv.inner_w - 28, y)], fill=BORDER, width=1)
    y += 12
    f_cmd = _font(_LATIN_BOLD, 40)
    f_desc = _font(_CJK_BOLD_CANDIDATES, 26)
    for cmd_text, desc in cmds:
        cy = y + row_h // 2
        cw = int(_text_width(_fit_font(_LATIN_BOLD, cmd_text, 40), cmd_text)) + 36
        box = [cv.x0 + 28, cy - 28, cv.x0 + 28 + cw, cy + 28]
        cv.dr.rounded_rectangle(box, radius=10, fill=SURFACE_HI, outline=BORDER_HI, width=1)
        _draw_text(cv.dr, ((box[0] + box[2]) / 2, cy + 1), cmd_text, _fit_font(_LATIN_BOLD, cmd_text, 38), GOLD, anchor="mm")
        _draw_text(cv.dr, (box[2] + 22, cy + 1), desc, f_desc, MUTED, anchor="lm")
        y += row_h
    if hint:
        _draw_text(cv.dr, (cm, y + 24), hint, _font(_CJK_CANDIDATES, 22), MUTED, anchor="mm")
    cv.footer(footnote)
    if out_path is None:
        out_path = Path("/tmp/sb6657_help_card.png")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv.img.save(out_path, "PNG")
    return out_path, text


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
        tag = "LIVE" if st == "live" else ("已结束" if st in ("completed", "finished") else (tm or "待赛"))
        mark = " ★在看" if watching_id and str(m.get("match_id") or "") == watching_id else ""
        a, b = _parse_score(sc)
        mid_txt = sc if (st in ("live", "completed", "finished") and _has_score(a,b)) else "vs"
        text_lines.append(f"{idx}. [{tag}] {ta} {mid_txt} {tb}{mark}")
    if not rows:
        text_lines.append("暂无进行中或即将开始的重点赛事。")
    if "Source: PandaScore" in subtitle: text_lines.append("Source: PandaScore")
    text_fallback = "\n".join(text_lines)

    try:
        from PIL import Image  # noqa: F401
    except Exception:
        return None, text_fallback

    row_h = 74
    body_h = max(120, len(rows) * row_h + 24)
    height = 20 + 76 + body_h + 44 + 20
    has_live = any(str(m.get("status") or "").lower() == "live" for m in rows)
    cv = _Canvas(height, accent_color=ACCENT if has_live else BLUE_ACCENT)
    pills: List[Tuple[str, Tuple[int, int, int], Tuple[int, int, int]]] = [
        (f"{len(rows)} 场赛事", PILL_BG, FG),
    ]
    if has_live:
        pills.append(("LIVE", ACCENT, (255, 255, 255)))
    div_y = cv.header(title, None, pills)

    dr = cv.dr
    x0 = cv.x0 + 24
    w = cv.inner_w - 48
    y = div_y + 16
    f_team = _font(_LATIN_BOLD, 30)
    f_cjk = _font(_CJK_BOLD_CANDIDATES, 22)
    f_small = _font(_CJK_CANDIDATES, 18)
    f_badge = _font(_LATIN_BOLD, 20)

    if not rows:
        _draw_text(dr, (cv.w / 2, y + 48), "暂无重点赛事进行中或即将开赛", f_cjk, MUTED, anchor="mm")
    else:
        for m in rows:
            is_watch = bool(watching_id and str(m.get("match_id") or "") == watching_id)
            st = str(m.get("status") or "").lower()
            is_live = st == "live"
            box = [x0, y, x0 + w, y + row_h - 10]
            dr.rounded_rectangle(
                box,
                radius=10,
                fill=SURFACE_HI if is_watch else (26, 29, 37),
                outline=ACCENT if is_watch else BORDER,
                width=2 if is_watch else 1,
            )
            cy = (box[1] + box[3]) / 2

            # Left status / time pill
            sx0 = box[0] + 14
            if is_live:
                dr.rounded_rectangle([sx0, cy - 14, sx0 + 68, cy + 14], radius=7, fill=ACCENT)
                _draw_text(dr, (sx0 + 34, cy), "LIVE", f_badge, (255, 255, 255), anchor="mm")
            else:
                t_lbl = "已结束" if st in ("completed", "finished") else str(m.get("time_label") or "待赛")[:6]
                dr.rounded_rectangle([sx0, cy - 14, sx0 + 68, cy + 14], radius=7, fill=PILL_BG)
                _draw_text(dr, (sx0 + 34, cy), t_lbl, _fit_font(_LATIN_SEMI, t_lbl, 20), FG, anchor="mm")

            # Tier badge
            tier = str(m.get("tier") or "").upper()
            tx0 = sx0 + 78
            if tier in ("S", "A+", "A"):
                t_col = GOLD if tier == "S" else (BLUE_ACCENT if tier == "A+" else PILL_BG)
                t_fg = (18, 20, 24) if tier == "S" else (255, 255, 255)
                dr.rounded_rectangle([tx0, cy - 13, tx0 + 34, cy + 13], radius=6, fill=t_col)
                _draw_text(dr, (tx0 + 17, cy), tier, f_badge, t_fg, anchor="mm")
                tx0 += 44

            # Matchup + event subtitle
            ta = str(m.get("team1") or m.get("team_a") or "TBD")[:16]
            tb = str(m.get("team2") or m.get("team_b") or "TBD")[:16]
            sc = str(m.get("score") or "")
            a, b = _parse_score(sc)
            mid = f"  {sc}  " if (st in ("live", "completed", "finished") and _has_score(a,b)) else "  vs  "
            line_main = f"{ta}{mid}{tb}"
            ev_name = str(m.get("event") or "")[:34]
            if ev_name:
                _draw_text(dr, (tx0, cy - 11), line_main, _fit_font(_LATIN_BOLD, line_main, 28), FG, anchor="lm")
                _draw_text(dr, (tx0, cy + 15), ev_name, f_small, MUTED, anchor="lm")
            else:
                _draw_text(dr, (tx0, cy), line_main, _fit_font(_LATIN_BOLD, line_main, 30), FG, anchor="lm")

            # Right side: BO + watching badge
            rx = box[2] - 14
            if is_watch:
                bw = 74
                dr.rounded_rectangle([rx - bw, cy - 14, rx, cy + 14], radius=7, fill=ACCENT)
                _draw_text(dr, (rx - bw / 2, cy), "★ 在看", _font(_CJK_BOLD_CANDIDATES, 17), (255, 255, 255), anchor="mm")
                rx -= bw + 8
            bo_lbl = str(m.get("bo") or "").upper()
            if bo_lbl:
                bw = 54
                dr.rounded_rectangle([rx - bw, cy - 13, rx, cy + 13], radius=6, fill=PILL_BG)
                _draw_text(dr, (rx - bw / 2, cy), bo_lbl, f_badge, MUTED, anchor="mm")
            y += row_h

    cv.footer(subtitle or "发送 6657 换 <队名> 切换在看场次  ·  6657 赛况 查看比赛状态")
    if out_path is None:
        out_path = Path("/tmp/sb6657_schedule_card.png")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv.img.save(out_path, "PNG", optimize=True)
    return out_path, text_fallback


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

    lines = [f"6657 实时热度战报（{hype}）", f"弹幕流速：{mpm} 条/分 · 活跃发送者：{senders} 人/分 · 峰值：{peak} 条/分"]
    if watching_text:
        lines.append(f"当前在看：{watching_text}")
    if phrases:
        lines.append("当前弹幕热词：")
        for idx, ph in enumerate(phrases, 1):
            lines.append(f"  {idx}. {ph.get('text', '')}（{ph.get('count', 0)}次 / {ph.get('senders', 0)}人）")
    if "Source: PandaScore" in footnote: lines.append("Source: PandaScore")
    text_fallback = "\n".join(lines)

    try:
        from PIL import Image  # noqa: F401
    except Exception:
        return None, text_fallback

    hype_colors = {
        "nuclear": ACCENT,
        "high": (240, 108, 28),
        "warm": AMBER,
        "calm": BLUE_ACCENT,
    }
    accent = hype_colors.get(hype_code, BLUE_ACCENT)

    watch_h = 56 if watching_text else 0
    kpi_h = 104
    phrase_row_h = 54
    phrases_h = max(84, len(phrases) * phrase_row_h + 44)
    height = 20 + 76 + watch_h + kpi_h + phrases_h + 48 + 20

    cv = _Canvas(height, accent_color=accent)
    pills = [
        (f"热度：{hype}", accent, (255, 255, 255)),
    ]
    div_y = cv.header("6657 实时热度 & 弹幕战报", None, pills)
    dr = cv.dr
    y = div_y + 14

    if watching_text:
        cv.banner(y, watching_text)
        y += 58

    # 3 KPI tiles
    pad = 28
    x0 = cv.x0 + pad
    inner = cv.inner_w - pad * 2
    gap = 14
    tile_w = (inner - gap * 2) // 3
    kpis = [
        ("当前流速", f"{mpm}", "条 / 分钟", accent),
        ("活跃弹幕人", f"{senders}", "人 / 分钟", EMERALD),
        ("本场峰值", f"{peak}", f"看点 {highlights_count} · 推梗 {pushes_count}", GOLD),
    ]
    f_lbl = _font(_CJK_CANDIDATES, 18)
    f_val = _font(_LATIN_BOLD, 44)
    f_sub = _font(_CJK_CANDIDATES, 16)
    for idx, (lbl, val, sub, col) in enumerate(kpis):
        tx = x0 + idx * (tile_w + gap)
        dr.rounded_rectangle([tx, y, tx + tile_w, y + 88], radius=10, fill=SURFACE_HI, outline=BORDER, width=1)
        _draw_text(dr, (tx + 16, y + 14), lbl, f_lbl, MUTED, anchor="la")
        _draw_text(dr, (tx + 16, y + 40), val, f_val, col, anchor="la")
        _draw_text(dr, (tx + tile_w - 14, y + 66), sub, f_sub, MUTED, anchor="rm")
    y += 104

    # Hot phrases section
    f_sec = _font(_CJK_BOLD_CANDIDATES, 22)
    f_row = _font(_CJK_BOLD_CANDIDATES, 22)
    f_cnt = _font(_CJK_CANDIDATES, 18)
    _draw_text(dr, (x0, y), "实时高频热词 Top 5", f_sec, FG, anchor="la")
    y += 34

    if not phrases:
        dr.rounded_rectangle([x0, y, x0 + inner, y + 52], radius=10, fill=(26, 29, 37), outline=BORDER, width=1)
        _draw_text(dr, (cv.w / 2, y + 26), "弹幕监测待机中，开播高能时刻将自动捕捉热词", f_cnt, MUTED, anchor="mm")
    else:
        max_c = max(int(ph.get("count") or 1) for ph in phrases)
        for idx, ph in enumerate(phrases, 1):
            cnt = int(ph.get("count") or 0)
            snd = int(ph.get("senders") or 0)
            txt_p = str(ph.get("text") or "")[:28]
            box = [x0, y, x0 + inner, y + phrase_row_h - 8]
            dr.rounded_rectangle(box, radius=9, fill=(26, 29, 37), outline=BORDER, width=1)
            # Subtle proportional background heat fill
            ratio = min(1.0, cnt / max(1, max_c))
            fill_w = max(8, int((inner - 2) * ratio))
            dr.rounded_rectangle([box[0] + 1, box[3] - 4, box[0] + 1 + fill_w, box[3] - 1], radius=2, fill=accent if idx == 1 else BLUE_ACCENT)
            cy = (box[1] + box[3]) / 2 - 2
            dr.rounded_rectangle([box[0] + 12, cy - 13, box[0] + 38, cy + 13], radius=6, fill=accent if idx == 1 else PILL_BG)
            _draw_text(dr, (box[0] + 25, cy), str(idx), _font(_LATIN_BOLD, 20), (255, 255, 255) if idx == 1 else FG, anchor="mm")
            _draw_text(dr, (box[0] + 50, cy), txt_p, f_row, FG, anchor="lm")
            meta = f"{cnt} 次 · {snd} 人"
            _draw_text(dr, (box[2] - 14, cy), meta, f_cnt, MUTED, anchor="rm")
            y += phrase_row_h

    cv.footer(footnote or "6657 实时弹幕引擎 · 发送 6657 热度 随时查看")
    if out_path is None:
        out_path = Path("/tmp/sb6657_recap_card.png")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv.img.save(out_path, "PNG", optimize=True)
    return out_path, text_fallback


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
        "4. 一键切换风格：6657 模式 低频 / 均衡 / 高频 · 临时勿扰：6657 静音 30",
    ]
    if watching_text: lines.append(watching_text)
    if "Source: PandaScore" in footnote: lines.append("Source: PandaScore")
    text_fallback = "\n".join(lines)

    try:
        from PIL import Image  # noqa: F401
    except Exception:
        return None, text_fallback

    height = 510 if not watching_text else 566
    cv = _Canvas(height, accent_color=EMERALD if group_enabled else BLUE_ACCENT)
    status_pill = ("本群已启用", EMERALD, (14, 24, 18)) if group_enabled else ("未订阅本群", AMBER, (22, 18, 10))
    pills = [
        (f"模式：{preset_name[:6]}", PILL_BG, FG),
        status_pill,
    ]
    div_y = cv.header("6657 玩机器在播 · 10 秒上手", None, pills)
    dr = cv.dr
    y = div_y + 16
    if watching_text:
        cv.banner(y, watching_text)
        y += 58

    pad = 28
    x0 = cv.x0 + pad
    inner = cv.inner_w - pad * 2
    steps = [
        ("01", "一键开启与模式", "6657 模式 均衡", "发 6657 开播提醒 开；支持低频/均衡/高频，静音发 6657 静音 30", EMERALD),
        ("02", "观赛与查赛程", "6657 赛况 / 6657 赛程", "查看赛况、终局与重点赛程；手动切场发 6657 换 小蜜蜂", BLUE_ACCENT),
        ("03", "高频竞猜与热词", "直接回 1 / 2 · 6657 热度", "开赛 5 分钟内免前缀回 1/2 或队名投票（贴 OK 表情），封盘自动出图", ACCENT),
    ]
    f_num = _font(_LATIN_BOLD, 30)
    f_title = _font(_CJK_BOLD_CANDIDATES, 22)
    f_cmd = _font(_CJK_BOLD_CANDIDATES, 20)
    f_desc = _font(_CJK_CANDIDATES, 17)
    row_h = 112
    for num, st_title, cmd_ex, desc, col in steps:
        box = [x0, y, x0 + inner, y + row_h - 12]
        dr.rounded_rectangle(box, radius=11, fill=SURFACE_HI, outline=BORDER, width=1)
        # Step badge
        dr.rounded_rectangle([box[0] + 18, box[1] + 18, box[0] + 64, box[1] + 54], radius=8, fill=PILL_BG)
        _draw_text(dr, (box[0] + 41, box[1] + 36), num, f_num, col, anchor="mm")
        _draw_text(dr, (box[0] + 78, box[1] + 24), st_title, f_title, FG, anchor="la")
        # Command pill on top right
        cw = int(_text_width(f_cmd, cmd_ex) + 26)
        dr.rounded_rectangle([box[2] - 16 - cw, box[1] + 18, box[2] - 16, box[1] + 52], radius=8, fill=(36, 40, 52), outline=BORDER_HI, width=1)
        _draw_text(dr, (box[2] - 16 - cw / 2, box[1] + 35), cmd_ex, f_cmd, GOLD, anchor="mm")
        # Description line
        _draw_text(dr, (box[0] + 78, box[1] + 66), desc, f_desc, MUTED, anchor="la")
        y += row_h

    cv.footer(footnote or "发 6657 体检 一键排障  ·  发 6657 help 查看完整指令表")
    if out_path is None:
        out_path = Path("/tmp/sb6657_welcome_card.png")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv.img.save(out_path, "PNG", optimize=True)
    return out_path, text_fallback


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
    if "Source: PandaScore" in footnote: text_fallback += "\nSource: PandaScore"
    try:
        from PIL import Image  # noqa: F401
    except Exception:
        return None, text_fallback

    height = 510
    cv = _Canvas(height, accent_color=EMERALD if settled else GOLD)
    pills = [
        (f"{tot} 人已上车", PILL_BG, FG),
        ("已结算" if settled else ("已封盘" if closed else "竞猜中"), EMERALD if settled else (BLUE_ACCENT if closed else GOLD), (18, 20, 24) if not closed else (255, 255, 255)),
    ]
    div_y = cv.header(event or "CS2 群聊胜负竞猜", None, pills)
    cl, cr, cm = _geometry()
    top = div_y + 24
    cv.team(cl, top, team_a, logo_a, GOLD if (settled and winner == team_a) else FG, logo_box=112)
    cv.team(cr, top, team_b, logo_b, GOLD if (settled and winner == team_b) else FG, logo_box=112)
    _draw_text(cv.dr, (cm, top + 56), "VS", _font(_LATIN_BOLD, 64), MUTED, anchor="mm")

    # Support ratio split bar
    dr = cv.dr
    pad = 36
    bx0, bx1 = cv.x0 + pad, cv.x0 + cv.inner_w - pad
    bw = bx1 - bx0
    by = top + 250
    f_pct = _font(_LATIN_BOLD, 34)
    f_cnt = _font(_CJK_BOLD_CANDIDATES, 20)
    pa_s = f"{pct_a}%"
    pb_s = f"{pct_b}%"
    _draw_text(dr, (bx0, by - 12), pa_s, f_pct, GOLD, anchor="ls")
    _draw_text(dr, (bx0 + _text_width(f_pct, pa_s) + 10, by - 14), f"{count_a} 人支持", f_cnt, MUTED, anchor="ls")
    _draw_text(dr, (bx1, by - 12), pb_s, f_pct, BLUE_ACCENT, anchor="rs")
    _draw_text(dr, (bx1 - _text_width(f_pct, pb_s) - 10, by - 14), f"{count_b} 人支持", f_cnt, MUTED, anchor="rs")
    bar_h = 18
    dr.rounded_rectangle([bx0, by, bx1, by + bar_h], radius=9, fill=BLUE_ACCENT)
    split = int(round(bw * (max(5, min(95, pct_a)) / 100.0))) if tot > 0 else bw // 2
    dr.rounded_rectangle([bx0, by, bx0 + split, by + bar_h], radius=9, fill=GOLD)
    dr.line([(bx0 + split, by - 2), (bx0 + split, by + bar_h + 2)], fill=SURFACE, width=3)

    hint = f"胜者：{winner} · 发送 6657 竞猜榜 查看战绩" if settled else ("已封盘 · 等待终局自动结算" if closed else f"开赛 5 分钟内直接回复 1 / 2 或队名即可参与（记票自动贴 OK 表情）")
    cv.footer(footnote or hint)
    if out_path is None:
        out_path = Path("/tmp/sb6657_prediction_card.png")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv.img.save(out_path, "PNG", optimize=True)
    return out_path, text_fallback


# Preserve the original layouts, fallback strings, and function signatures.
# Only encoded PNG bytes are retained; caller-owned UUID paths are not indexed.
render_hltv_style_card = cached_png(render_cache_context)(render_hltv_style_card)
render_map_end_card = cached_png(render_cache_context)(render_map_end_card)
render_help_card = cached_png(render_cache_context)(render_help_card)
render_schedule_card = cached_png(render_cache_context)(render_schedule_card)
render_recap_card = cached_png(render_cache_context)(render_recap_card)
render_welcome_card = cached_png(render_cache_context)(render_welcome_card)
render_prediction_card = cached_png(render_cache_context)(render_prediction_card)
