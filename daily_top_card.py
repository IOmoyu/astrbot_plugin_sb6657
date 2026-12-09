"""今日高位 Top image card (Pillow + CJK fonts).

Layout follows Tabler's official card + flush list-group / leaderboard pattern
(the same community template as 6657管理面板): header, hairline rows, rank on
the left, copy-count as meta on the right. Colors are Tabler 1.7 light tokens
from the vendored CSS. Fonts are resolved from common Ubuntu / Noto / Source
Han / WenQuanYi paths, user-local fonts and explicit local font paths; the plugin does not vendor a CJK TTC.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from collections import OrderedDict
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple, Union
from zoneinfo import ZoneInfo

try:
    from .render_cache_utils import cached_png, file_stamp
except ImportError:  # script / tests
    from render_cache_utils import cached_png, file_stamp

TZ_SHANGHAI = ZoneInfo("Asia/Shanghai")
logger = logging.getLogger("sb6657.daily_top_card")

CARD_WIDTH = 900
TITLE = "今日高位 Top"
DEFAULT_LOGO_PATH = Path(__file__).resolve().parent / "logo.png"
LOGO_MAX_HEIGHT = 72

# Prefer SC faces. TTC collections usually put SC at index 2.
_TTC_INDEX_ORDER = (2, 0, 1, 3, 4, 7)

FONT_CANDIDATES = (
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Bold.otf",
    "/usr/share/fonts/truetype/noto/NotoSansCJKsc-Regular.otf",
    "/usr/share/fonts/truetype/noto/NotoSansCJKsc-Bold.otf",
    "/usr/share/fonts/truetype/noto/NotoSansSC-Regular.otf",
    "/usr/share/fonts/truetype/noto/NotoSansSC-Bold.otf",
    "/usr/share/fonts/opentype/source-han-sans/SourceHanSansSC-Regular.otf",
    "/usr/share/fonts/opentype/source-han-sans/SourceHanSansSC-Bold.otf",
    "/usr/share/fonts/truetype/source-han-sans/SourceHanSansSC-Regular.otf",
    "/usr/share/fonts/opentype/adobe-source-han-sans/SourceHanSansSC-Regular.otf",
    "/usr/share/fonts/opentype/source-han-sans/SourceHanSans-Regular.otf",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/arphic/uming.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/truetype/droid/DroidSansFallback.ttf",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
)

BOLD_NAME_HINTS = ("Bold", "Medium", "Heavy", "Black")
_CJK_FONT_PATH: ContextVar[str] = ContextVar("sb6657_cjk_font_path", default="")
_CJK_NAME = re.compile(r"cjk|noto.?sans.?sc|noto.?serif.?sc|source.?han|wenquan|wqy|droid.?sans.?fallback|simhei|simsun|msyh|ukai|uming|pingfang|heiti", re.I)


def current_cjk_font_path() -> str:
    """Explicit renderer config wins; an environment setting is an optional fallback."""
    return (_CJK_FONT_PATH.get()
            or os.environ.get("SB6657_CJK_FONT_PATH", "").strip()
            or os.environ.get("SB6657_CJK_FONT", "").strip())


def render_with_cjk_font(font_path, renderer, *args, **kwargs):
    """Scope a font override to a single render; concurrent plugin renders do not share state."""
    token = _CJK_FONT_PATH.set(str(font_path or "").strip())
    try:
        return renderer(*args, **kwargs)
    finally:
        _CJK_FONT_PATH.reset(token)


def _font_files(root: Path, *, known_names: bool) -> List[str]:
    """Enumerate bounded local candidate files (no external discovery or downloads)."""
    if not root.is_dir():
        return []
    matches = []
    visited_dirs = visited_files = 0
    try:
        for directory, dirs, names in os.walk(root, followlinks=False):
            visited_dirs += 1
            if visited_dirs > 256:
                break
            dirs.sort()
            if len(Path(directory).relative_to(root).parts) >= 4:
                dirs[:] = []
            for name in sorted(names):
                visited_files += 1
                if visited_files > 4096:
                    return matches
                if Path(name).suffix.lower() not in {".ttf", ".otf", ".ttc", ".otc"}:
                    continue
                if known_names and not _CJK_NAME.search(name):
                    continue
                matches.append(str(Path(directory) / name))
                if len(matches) >= 256:
                    return matches
    except OSError:
        pass
    return matches


def cjk_font_candidates(font_path: Optional[str] = None) -> Tuple[str, ...]:
    """Prefer administrator-selected file/directory, then known system/user-local fonts."""
    configured = current_cjk_font_path() if font_path is None else str(font_path).strip()
    found: List[str] = []
    if configured:
        path = Path(configured).expanduser()
        if path.is_file():
            found.append(str(path))
        elif path.is_dir():
            found.extend(_font_files(path, known_names=False))
    found.extend(FONT_CANDIDATES)
    home = Path.home()
    for root in (home / ".local/share/fonts", home / ".fonts", Path("/usr/local/share/fonts"), Path(__file__).resolve().parent / "fonts"):
        found.extend(_font_files(root, known_names=True))
    # de-duplicate while preserving priority
    return tuple(dict.fromkeys(found))


def font_has_cjk_glyphs(font) -> bool:
    """Reject missing-glyph/tofu substitutes instead of mistaking a valid bounding box for CJK support."""
    try:
        def mask(text: str):
            glyph = font.getmask(text)
            return glyph.size, bytes(glyph)
        missing = mask("\u0378")  # designated unassigned codepoint
        samples = [mask(ch) for ch in "高位队"]
        return all(sample != missing and any(sample[1]) for sample in samples) and len(set(samples)) == len(samples)
    except Exception:
        return False

# Realistic sample memes for pack-time / panel fixture preview.
SAMPLE_ITEMS = (
    {"rank": 1, "text": "ZywOo 这一枪打完，对面教练直接把战术板合上了", "copy_count": "1823"},
    {"rank": 2, "text": "手枪局赢了等于先拿三分，剩下十分靠信念", "copy_count": "1560"},
    {"rank": 3, "text": "ECO 局起沙鹰是相信自己，全甲起沙鹰是不相信队友", "copy_count": "1342"},
    {"rank": 4, "text": "这波转点假得连自己队内指挥都信了", "copy_count": "1108"},
    {"rank": 5, "text": "暂停叫完战术很简单：各自找手感", "copy_count": "986"},
)


class PillowUnavailable(RuntimeError):
    """Pillow is not importable."""


class FontUnavailable(RuntimeError):
    """No usable CJK font was found on this machine."""


@dataclass
class DailyTopItem:
    rank: int
    text: str
    copy_count: Optional[str] = None

    @classmethod
    def from_mapping(cls, raw: Union["DailyTopItem", dict], fallback_rank: int) -> "DailyTopItem":
        if isinstance(raw, DailyTopItem):
            return raw
        text = str(raw.get("text") or "").strip()
        cnt = raw.get("copy_count")
        if cnt is None or str(cnt).strip() == "":
            cnt_s: Optional[str] = None
        else:
            cnt_s = str(cnt).strip()
        try:
            rank = int(raw.get("rank") or fallback_rank)
        except Exception:
            rank = fallback_rank
        return cls(rank=rank, text=text, copy_count=cnt_s)


def format_shanghai_date(when: Optional[datetime] = None) -> str:
    now = when or datetime.now(TZ_SHANGHAI)
    if now.tzinfo is None:
        now = now.replace(tzinfo=TZ_SHANGHAI)
    else:
        now = now.astimezone(TZ_SHANGHAI)
    return f"{now.year}年{now.month:02d}月{now.day:02d}日"


def format_copy_label(copy_count: Optional[str]) -> str:
    if copy_count is None or str(copy_count).strip() == "":
        return ""
    raw = str(copy_count).strip()
    if raw.startswith("复制"):
        return raw
    return f"复制 {raw}"


EMOJI_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
    "/usr/share/fonts/truetype/noto-color-emoji/NotoColorEmoji.ttf",
    "/usr/share/fonts/truetype/google-noto-emoji/NotoColorEmoji.ttf",
)
EMOJI_NATIVE_SIZE = 109
_EMOJI_RE = re.compile(
    r"(?:"
    r"[\U0001F1E6-\U0001F1FF]{2}"
    r"|[0-9#*]\uFE0F?\u20E3"
    r"|(?:[\U0001F000-\U0001FAFF]|[\U00002600-\U000027BF])"
    r"(?:\uFE0F|\U0001F3FB-\U0001F3FF)?"
    r"(?:\u200D(?:[\U0001F000-\U0001FAFF]|[\U00002600-\U000027BF])\uFE0F?)*"
    r")"
)
_EMOJI_GLYPH_CACHE: OrderedDict = OrderedDict()
_EMOJI_GLYPH_LOCK = threading.Lock()
_EMOJI_GLYPH_CACHE_MAX = 128


def iter_text_units(text: str) -> List[Tuple[str, bool]]:
    """Split text into (unit, is_emoji) so emoji stay intact when wrapping."""
    out: List[Tuple[str, bool]] = []
    pos = 0
    for m in _EMOJI_RE.finditer(text or ""):
        if m.start() > pos:
            for ch in text[pos:m.start()]:
                out.append((ch, False))
        out.append((m.group(), True))
        pos = m.end()
    if text and pos < len(text):
        for ch in text[pos:]:
            out.append((ch, False))
    return out


@lru_cache(maxsize=8)
def _load_emoji_font_cached(path: str, stamp: tuple):
    from PIL import ImageFont

    return ImageFont.truetype(path, size=EMOJI_NATIVE_SIZE)


def load_emoji_font():
    """Noto Color Emoji at its native CBDT size, or None if the font is missing."""
    try:
        from PIL import ImageFont
    except Exception:
        return None
    for path in EMOJI_FONT_CANDIDATES:
        if not Path(path).is_file():
            continue
        try:
            return _load_emoji_font_cached(path, file_stamp(path))
        except Exception:
            continue
    return None


def _remember_emoji(key, glyph):
    with _EMOJI_GLYPH_LOCK:
        _EMOJI_GLYPH_CACHE[key] = glyph
        _EMOJI_GLYPH_CACHE.move_to_end(key)
        while len(_EMOJI_GLYPH_CACHE) > _EMOJI_GLYPH_CACHE_MAX:
            _EMOJI_GLYPH_CACHE.popitem(last=False)
    return glyph


def render_emoji_glyph(unit: str, emoji_font, emoji_px: int):
    path = getattr(emoji_font, "path", None)
    stamp = file_stamp(path) if path else (id(emoji_font),)
    key = (unit, int(emoji_px), stamp, getattr(emoji_font, "index", 0))
    with _EMOJI_GLYPH_LOCK:
        if key in _EMOJI_GLYPH_CACHE:
            _EMOJI_GLYPH_CACHE.move_to_end(key)
            return _EMOJI_GLYPH_CACHE[key]
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return _remember_emoji(key, None)
    pad = 16
    tmp = Image.new("RGBA", (EMOJI_NATIVE_SIZE + pad * 2, EMOJI_NATIVE_SIZE + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(tmp).text((0, 0), unit, font=emoji_font, embedded_color=True)
    bbox = tmp.getbbox()
    if not bbox:
        return _remember_emoji(key, None)
    tmp = tmp.crop(bbox)
    scale = max(1, int(emoji_px)) / max(tmp.height, 1)
    nw = max(1, int(round(tmp.width * scale)))
    nh = max(1, int(round(tmp.height * scale)))
    tmp = tmp.resize((nw, nh), Image.Resampling.LANCZOS)
    return _remember_emoji(key, tmp)


def _unit_width(unit: str, is_emoji: bool, font, emoji_font, emoji_px: int) -> float:
    if is_emoji and emoji_font is not None and emoji_px:
        glyph = render_emoji_glyph(unit, emoji_font, emoji_px)
        return float(glyph.width if glyph is not None else emoji_px)
    return _text_width(font, unit)


def _text_width(font, text: str) -> float:
    if hasattr(font, "getlength"):
        try:
            return float(font.getlength(text))
        except Exception:
            pass
    if hasattr(font, "getbbox"):
        box = font.getbbox(text)
        return float(box[2] - box[0])
    w, _ = font.getsize(text)  # type: ignore[attr-defined]
    return float(w)


def _text_height(font, text: str = "高") -> int:
    if hasattr(font, "getbbox"):
        box = font.getbbox(text)
        return int(box[3] - box[1])
    if hasattr(font, "getsize"):
        return int(font.getsize(text)[1])
    return 20


_WORD_CHAR_RE = re.compile(r"[A-Za-z0-9'_]")
_OPEN_PUNCT = set("([{（【《「『“‘")
_CLOSE_PUNCT = set(")]}）】》」』，。、！？；：,.:;!?\"”’")
_NUMERIC_SEP = set(".~-")


def _is_ascii_digit(ch: str) -> bool:
    return ch.isascii() and ch.isdigit()


def _wrap_tokens(text: str) -> List[Tuple[str, str]]:
    """Group ASCII word / numeric runs and glue CJK punctuation.

    English words and dates such as ``2026.3.6~2026.3.8`` stay whole, opening
    punctuation sticks to the next token, and closing punctuation sticks to
    the previous one so a wrap never leaves a lone ``(`` at a line end or
    starts a line with ``）`` / ``)，``.
    """
    units = iter_text_units(text)
    raw: List[Tuple[str, str]] = []
    i = 0
    while i < len(units):
        unit, is_em = units[i]
        if is_em:
            raw.append((unit, "emoji"))
            i += 1
            continue
        if unit in _OPEN_PUNCT or unit in _CLOSE_PUNCT:
            raw.append((unit, "char"))
            i += 1
            continue
        if _is_ascii_digit(unit):
            j = i
            word = ""
            while j < len(units):
                u, em = units[j]
                if em or not u.isascii():
                    break
                if _is_ascii_digit(u):
                    word += u
                    j += 1
                    continue
                if u in _NUMERIC_SEP and j + 1 < len(units):
                    nxt, nxt_em = units[j + 1]
                    if not nxt_em and _is_ascii_digit(nxt):
                        word += u
                        j += 1
                        continue
                break
            while j < len(units):
                u, em = units[j]
                if em or not _WORD_CHAR_RE.fullmatch(u):
                    break
                word += u
                j += 1
            raw.append((word, "word"))
            i = j
        elif _WORD_CHAR_RE.fullmatch(unit):
            j = i
            word = ""
            while j < len(units):
                u, em = units[j]
                if em or not _WORD_CHAR_RE.fullmatch(u):
                    break
                word += u
                j += 1
            raw.append((word, "word"))
            i = j
        else:
            raw.append((unit, "char"))
            i += 1

    tokens: List[Tuple[str, str]] = []
    for word, kind in raw:
        if kind == "char" and word in _CLOSE_PUNCT and tokens and tokens[-1][1] != "emoji":
            prev, _prev_kind = tokens[-1]
            tokens[-1] = (prev + word, "word")
        else:
            tokens.append((word, kind))

    i = len(tokens) - 1
    while i >= 0:
        word, kind = tokens[i]
        if (
            kind == "char"
            and word in _OPEN_PUNCT
            and i + 1 < len(tokens)
            and tokens[i + 1][1] != "emoji"
        ):
            nxt, _nxt_kind = tokens[i + 1]
            tokens[i + 1] = (word + nxt, "word")
            del tokens[i]
        i -= 1
    return tokens


def wrap_cjk(
    text: str,
    font,
    max_width: float,
    *,
    emoji_font=None,
    emoji_px: int = 0,
) -> List[str]:
    text = (text or "").replace("\r", "").strip()
    if not text:
        return [""]
    lines: List[str] = []
    for para in text.split("\n"):
        current = ""
        cur_w = 0.0
        for token, kind in _wrap_tokens(para):
            if kind == "word":
                w = _text_width(font, token)
                if w > max_width:
                    # Last resort: a single word wider than the line may split.
                    if current:
                        lines.append(current.rstrip())
                        current = ""
                        cur_w = 0.0
                    for ch in token:
                        cw = _text_width(font, ch)
                        if current and cur_w + cw > max_width:
                            lines.append(current.rstrip())
                            current = ch
                            cur_w = cw
                        else:
                            current += ch
                            cur_w += cw
                elif current and cur_w + w > max_width:
                    lines.append(current.rstrip())
                    current = token
                    cur_w = w
                else:
                    current += token
                    cur_w += w
                continue
            w = _unit_width(token, kind == "emoji", font, emoji_font, emoji_px)
            if current and cur_w + w > max_width:
                lines.append(current.rstrip())
                current = token
                cur_w = w
            else:
                current += token
                cur_w += w
        if current:
            lines.append(current.rstrip())
    return lines or [""]


def draw_text_mixed(im, dr, xy, text: str, font, fill, emoji_font, emoji_px: int) -> None:
    x, y = float(xy[0]), float(xy[1])
    th = _text_height(font, "高A")
    for unit, is_em in iter_text_units(text or ""):
        if is_em and emoji_font is not None and emoji_px:
            glyph = render_emoji_glyph(unit, emoji_font, emoji_px)
            if glyph is not None:
                py = int(round(y + (th - glyph.height) / 2))
                im.paste(glyph, (int(round(x)), py), glyph)
                x += glyph.width
                continue
        dr.text((x, y), unit, fill=fill, font=font)
        x += _text_width(font, unit)


def _font_name(font) -> str:
    try:
        family, style = font.getname()
        return f"{family} {style}".strip()
    except Exception:
        return ""


def _looks_like_sc(font) -> bool:
    name = _font_name(font)
    if "Mono" in name:
        return False
    return "SC" in name or "Hans" in name or "CJK" in name or "WenQuanYi" in name or "Droid" in name or "Source Han" in name


@lru_cache(maxsize=256)
def _try_face_cached(path: str, size: int, index: int, stamp: tuple):
    from PIL import ImageFont

    try:
        try:
            font = ImageFont.truetype(str(path), size=size, index=index)
        except TypeError:
            font = ImageFont.truetype(str(path), size=size)
        return font if font_has_cjk_glyphs(font) else None
    except Exception:
        return None


def _try_face(path: Path, size: int, index: int):
    return _try_face_cached(str(path), size, index, file_stamp(path))


def _load_at_size(path: Path, size: int, prefer_bold: bool):
    is_collection = path.suffix.lower() in {".ttc", ".otc"}
    best = None
    if is_collection:
        for idx in _TTC_INDEX_ORDER:
            font = _try_face(path, size, idx)
            if font is None:
                continue
            name = _font_name(font)
            is_bold = any(h in name for h in BOLD_NAME_HINTS)
            if prefer_bold and is_bold and "SC" in name and "Mono" not in name:
                return font
            if (not prefer_bold) and (not is_bold) and "SC" in name and "Mono" not in name:
                return font
            if best is None and _looks_like_sc(font):
                best = font
        if best is None:
            # last try: index 0
            best = _try_face(path, size, 0)
        return best
    return _try_face(path, size, 0)


def resolve_cjk_fonts(
    sizes: Sequence[int], *, prefer_bold_for: Optional[Iterable[int]] = None,
    font_path: Optional[str] = None,
) -> dict:
    """Return genuine Chinese-capable fonts (selected path or fallback), else FontUnavailable."""
    try:
        from PIL import ImageFont  # noqa: F401
    except Exception as exc:
        raise PillowUnavailable(f"Pillow 不可用：{exc!r}") from exc

    prefer_bold_for = set(prefer_bold_for or ())
    configured = current_cjk_font_path() if font_path is None else str(font_path).strip()
    candidates = cjk_font_candidates(configured)
    # A configured regular-only file is valid for all requested weights. Select
    # a bold face if available inside the override, otherwise use that file for
    # both regular and bold before choosing a different system font.
    selected: List[Path] = []
    fallback: List[Path] = []
    explicit = Path(configured).expanduser() if configured else None
    for raw in candidates:
        path = Path(raw)
        if not path.is_file():
            continue
        if explicit is not None and (path == explicit or explicit in path.parents):
            selected.append(path)
        else:
            fallback.append(path)

    fonts = {}
    for size in dict.fromkeys(sizes):
        prefer_bold = size in prefer_bold_for
        for paths in (selected, fallback):
            # Stable sorting keeps the preferred source order within each weight.
            ordered = sorted(paths, key=lambda p: (not any(h.lower() in p.name.lower() for h in BOLD_NAME_HINTS)) if prefer_bold else any(h.lower() in p.name.lower() for h in BOLD_NAME_HINTS))
            for path in ordered:
                font = _load_at_size(path, size, prefer_bold=prefer_bold)
                if font is not None:
                    fonts[size] = font
                    break
            if size in fonts:
                break
        if size not in fonts:
            raise FontUnavailable("找不到可用的 CJK 字体；请配置 cjk_font_path 或安装 Noto Sans CJK")
    return fonts


def normalize_items(items: Sequence[Union[DailyTopItem, dict]], limit: int = 5) -> List[DailyTopItem]:
    out: List[DailyTopItem] = []
    for raw in items:
        item = DailyTopItem.from_mapping(raw, fallback_rank=len(out) + 1)
        if not item.text:
            continue
        if item.rank <= 0:
            item.rank = len(out) + 1
        out.append(item)
        if len(out) >= limit:
            break
    return out


def load_plugin_logo(path: Optional[Path] = None, max_height: int = LOGO_MAX_HEIGHT):
    """Load the plugin egg icon, cropped and scaled, or None if missing."""
    try:
        from PIL import Image
    except Exception:
        return None
    src = Path(path) if path else DEFAULT_LOGO_PATH
    if not src.is_file():
        logger.warning(f"sb6657 今日高位卡片找不到插件图标: {src}")
        return None
    try:
        im = Image.open(src).convert("RGBA")
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        if im.height <= 0 or im.width <= 0:
            return None
        h = max(1, int(max_height))
        w = max(1, int(round(im.width * h / im.height)))
        return im.resize((w, h), Image.Resampling.LANCZOS)
    except Exception as exc:
        logger.warning(f"sb6657 今日高位卡片无法加载插件图标: {exc!r}")
        return None


def _frame_circular_logo(logo, size: int = 58, ring_color=(229, 231, 235)):
    """Place logo cleanly inside an anti-aliased circular avatar badge."""
    from PIL import Image, ImageDraw

    s2 = size * 2
    out = Image.new("RGBA", (s2, s2), (0, 0, 0, 0))
    # Crop/fit logo to square
    w, h = logo.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    sq = logo.crop((left, top, left + side, top + side)).resize((s2 - 8, s2 - 8), Image.Resampling.LANCZOS)
    mask = Image.new("L", (s2 - 8, s2 - 8), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, s2 - 9, s2 - 9], fill=255)
    out.paste(sq, (4, 4), mask)
    ImageDraw.Draw(out).ellipse([2, 2, s2 - 3, s2 - 3], outline=ring_color + (255,), width=4)
    return out.resize((size, size), Image.Resampling.LANCZOS)


def _parse_numeric_count(raw: Optional[str]) -> float:
    if not raw:
        return 0.0
    s = str(raw).strip().replace(",", "").lower()
    mult = 1.0
    if s.endswith(("w", "万")):
        mult = 10000.0
        s = s[:-1]
    elif s.endswith("k"):
        mult = 1000.0
        s = s[:-1]
    try:
        return max(0.0, float(s) * mult)
    except ValueError:
        return 0.0


def render_daily_top_card(
    items: Sequence[Union[DailyTopItem, dict]],
    *,
    out_path: Path,
    when: Optional[datetime] = None,
    title: str = TITLE,
    logo_path: Optional[Path] = None,
    theme: str = "dark",
) -> Path:
    """Render the Daily Top card to out_path and return that path (supports light/dark themes).

    Raises PillowUnavailable or FontUnavailable if the card cannot be drawn.
    """
    try:
        from PIL import Image, ImageChops, ImageDraw, ImageFilter
    except Exception as exc:
        raise PillowUnavailable(f"Pillow 不可用：{exc!r}") from exc

    rows = normalize_items(items, 5)
    if not rows:
        raise ValueError("今日高位卡片没有可绘制的条目")

    dark = str(theme or "dark").strip().lower() != "light"

    sizes = (34, 24, 22, 17)
    fonts = resolve_cjk_fonts(sizes, prefer_bold_for=(34, 24))
    font_title = fonts[34]
    font_rank = fonts[24]
    font_body = fonts[22]
    font_meta = fonts[17]
    emoji_font = load_emoji_font()
    emoji_px = max(20, _text_height(font_body, "高A"))

    if dark:
        body_bg = (11, 13, 17)
        surface = (20, 23, 31)
        row_alt = (24, 28, 38)
        border = (42, 47, 61)
        text = (244, 245, 247)
        muted = (142, 149, 165)
        accent_top = (229, 169, 59)
        bar_bg = (32, 36, 48)
        bar_fill = (229, 169, 59)
        ring_col = (62, 68, 86)
        rank_badges = {
            1: ((229, 169, 59), (18, 20, 24)),
            2: ((160, 168, 184), (18, 20, 24)),
            3: ((184, 128, 86), (18, 20, 24)),
        }
        rank_default = ((32, 36, 48), (156, 163, 178))
    else:
        body_bg = (244, 245, 247)
        surface = (255, 255, 255)
        row_alt = (248, 249, 251)
        border = (226, 229, 236)
        text = (24, 27, 34)
        muted = (104, 112, 130)
        accent_top = (212, 148, 36)
        bar_bg = (238, 240, 245)
        bar_fill = (212, 148, 36)
        ring_col = (216, 221, 230)
        rank_badges = {
            1: ((229, 169, 59), (24, 20, 12)),
            2: ((168, 176, 190), (24, 27, 34)),
            3: ((190, 138, 98), (255, 255, 255)),
        }
        rank_default = ((240, 242, 245), (104, 112, 130))

    logo_raw = load_plugin_logo(logo_path)
    logo = _frame_circular_logo(logo_raw, size=56, ring_color=ring_col) if logo_raw is not None else None

    margin = 24
    radius = 12
    pad_x = 28
    header_h = 100
    row_pad_y = 18
    rank_col = 52
    meta_gap = 18

    labels = [format_copy_label(item.copy_count) for item in rows]
    nums = [_parse_numeric_count(item.copy_count) for item in rows]
    max_num = max(nums) if nums else 0.0

    meta_w = 0.0
    for lab in labels:
        if lab:
            meta_w = max(meta_w, _text_width(font_meta, lab))
    if meta_w > 0:
        meta_w = max(meta_w, 86.0)
    text_max = CARD_WIDTH - margin * 2 - pad_x * 2 - rank_col - (meta_w + meta_gap if meta_w else 0)

    wrapped: List[Tuple[DailyTopItem, List[str], str, float]] = []
    row_heights: List[int] = []
    line_h = max(32, _text_height(font_body, "高A") + 9)
    for item, label, num in zip(rows, labels, nums):
        lines = wrap_cjk(item.text, font_body, max(80, text_max), emoji_font=emoji_font, emoji_px=emoji_px)
        if len(lines) > 8:
            lines = lines[:8]
            lines[-1] = lines[-1].rstrip() + "…"
        h = row_pad_y * 2 + line_h * len(lines)
        h = max(h, row_pad_y * 2 + 38)
        wrapped.append((item, lines, label, num))
        row_heights.append(int(h))

    inner_w = CARD_WIDTH - margin * 2
    footer_h = 40
    inner_h = header_h + sum(row_heights) + footer_h
    height = margin * 2 + inner_h
    height = max(height, 420)

    im = Image.new("RGB", (CARD_WIDTH, height), body_bg)
    overlay = Image.new("RGBA", (CARD_WIDTH, height), (0, 0, 0, 0))
    dr_o = ImageDraw.Draw(overlay)
    card_box = [margin, margin, CARD_WIDTH - margin - 1, height - margin - 1]
    shadow_box = [card_box[0] + 2, card_box[1] + 5, card_box[2] + 2, card_box[3] + 5]
    try:
        dr_o.rounded_rectangle(shadow_box, radius=radius, fill=(0, 0, 0, 80 if dark else 24))
        shadow = overlay.filter(ImageFilter.GaussianBlur(radius=6))
        im = Image.alpha_composite(im.convert("RGBA"), shadow).convert("RGB")
        overlay = Image.new("RGBA", (CARD_WIDTH, height), (0, 0, 0, 0))
        dr_o = ImageDraw.Draw(overlay)
        dr_o.rounded_rectangle(card_box, radius=radius, fill=surface + (255,), outline=border + (255,), width=1)
        im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")

    except Exception:
        dr = ImageDraw.Draw(im)
        dr.rounded_rectangle(card_box, radius=radius, fill=surface, outline=border, width=1)

    dr = ImageDraw.Draw(im)
    x0 = margin
    y0 = margin

    title_x = x0 + pad_x
    title_y = y0 + 22
    dr.ellipse([title_x, title_y + 13, title_x + 10, title_y + 23], fill=accent_top)
    dr.text((title_x + 20, title_y), title, fill=text, font=font_title)
    date_label = format_shanghai_date(when)
    subtitle = f"{date_label}  ·  近 24 小时最热"
    sub_y = title_y + _text_height(font_title, title) + 8
    dr.text((title_x + 20, sub_y), subtitle, fill=muted, font=font_meta)

    if logo is not None:
        lx = x0 + inner_w - pad_x - logo.size[0]
        ly = y0 + max(14, (header_h - logo.size[1]) // 2)
        im = im.convert("RGBA")
        im.alpha_composite(logo, (int(lx), int(ly)))
        im = im.convert("RGB")
        dr = ImageDraw.Draw(im)

    div_y = y0 + header_h - 1
    dr.line([(x0 + 1, div_y), (x0 + inner_w - 2, div_y)], fill=border, width=1)

    y = y0 + header_h
    for i, ((item, lines, label, num), row_h) in enumerate(zip(wrapped, row_heights)):
        if i % 2 == 1:
            dr.rectangle([x0 + 1, y, x0 + inner_w - 2, y + row_h - 1], fill=row_alt)
        if i > 0:
            dr.line([(x0 + pad_x, y), (x0 + inner_w - pad_x, y)], fill=border, width=1)

        # Rank medal pill
        badge_bg, badge_fg = rank_badges.get(item.rank, rank_default)
        badge_sz = 34
        bx = x0 + pad_x
        by = y + row_pad_y + max(0, (_text_height(font_body, "高") - badge_sz) // 2)
        dr.rounded_rectangle([bx, by, bx + badge_sz, by + badge_sz], radius=9, fill=badge_bg)
        rank_s = str(item.rank)
        dr.text((bx + badge_sz / 2, by + badge_sz / 2), rank_s, fill=badge_fg, font=font_rank, anchor="mm")

        tx = x0 + pad_x + rank_col
        ty = y + row_pad_y
        for line in lines:
            draw_text_mixed(im, dr, (tx, ty), line, font_body, text, emoji_font, emoji_px)
            ty += line_h

        if label:
            lw = _text_width(font_meta, label)
            lh = _text_height(font_meta, label)
            meta_x = x0 + inner_w - pad_x - lw
            first_line_h = _text_height(font_body, lines[0] if lines else '高')
            meta_y = y + row_pad_y + max(0, (first_line_h - lh) / 2)
            dr.text((meta_x, meta_y), label, fill=muted, font=font_meta)

        y += row_h

    # Clean footer branding
    foot_y = y0 + header_h + sum(row_heights)
    dr.line([(x0 + 1, foot_y), (x0 + inner_w - 2, foot_y)], fill=border, width=1)
    foot_txt = "sb6657 烂梗库  ·  每日高位 Top 5"
    fw = _text_width(font_meta, foot_txt)
    fh = _text_height(font_meta, foot_txt)
    dr.text((x0 + (inner_w - fw) / 2, foot_y + (footer_h - fh) / 2 - 1), foot_txt, fill=muted, font=font_meta)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, "PNG", optimize=True)
    return out_path


def render_cache_context() -> tuple:
    """Include effective font/assets and the automatic daily-card date in keys."""
    root = Path(__file__).resolve().parent
    assets = [*cjk_font_candidates(), *EMOJI_FONT_CANDIDATES,
              str(DEFAULT_LOGO_PATH), str(root / "fonts" / "BarlowCondensed-Bold.ttf"),
              str(root / "fonts" / "BarlowCondensed-SemiBold.ttf")]
    return (current_cjk_font_path(), format_shanghai_date(),
            tuple(file_stamp(path) for path in dict.fromkeys(assets)))


render_daily_top_card = cached_png(render_cache_context)(render_daily_top_card)
