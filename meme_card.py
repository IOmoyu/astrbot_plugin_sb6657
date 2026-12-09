"""Single-meme image card unified with the 6657 CS2 Studio card system."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple, Union

try:
    from .daily_top_card import (
        CARD_WIDTH,
        DEFAULT_LOGO_PATH,
        FontUnavailable,
        PillowUnavailable,
        _frame_circular_logo,
        _text_height,
        _text_width,
        draw_text_mixed,
        format_copy_label,
        load_emoji_font,
        load_plugin_logo,
        resolve_cjk_fonts,
        render_cache_context,
        wrap_cjk,
    )
except ImportError:
    from daily_top_card import (
        CARD_WIDTH,
        DEFAULT_LOGO_PATH,
        FontUnavailable,
        PillowUnavailable,
        _frame_circular_logo,
        _text_height,
        _text_width,
        draw_text_mixed,
        format_copy_label,
        load_emoji_font,
        load_plugin_logo,
        resolve_cjk_fonts,
        render_cache_context,
        wrap_cjk,
    )

TITLE_DEFAULT = "新梗"


def _accent_for_title(title: str) -> Tuple[int, int, int]:
    t = title or ""
    if "高频" in t or "弹幕" in t:
        return (229, 72, 77)
    if "热门" in t or "高位" in t or "热榜" in t:
        return (229, 169, 59)
    if "看点" in t or "最新" in t:
        return (48, 164, 108)
    return (59, 130, 246)


def render_meme_card(
    text: str,
    *,
    out_path: Path,
    copy_count: Optional[Union[str, int]] = None,
    title: str = TITLE_DEFAULT,
    subtitle: str = "",
    logo_path: Optional[Path] = None,
    theme: str = "dark",
) -> Path:
    """Render one meme onto a unified 6657 studio card (dark default, light supported)."""
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except Exception as exc:
        raise PillowUnavailable(f"Pillow 不可用：{exc!r}") from exc

    body = (text or "").strip()
    if not body:
        raise ValueError("烂梗卡片没有可绘制的正文")

    dark = str(theme or "dark").strip().lower() != "light"
    accent = _accent_for_title(title)

    sizes = (26, 26, 17)
    fonts = resolve_cjk_fonts((26, 17), prefer_bold_for=(26,))
    font_title = fonts[26]
    font_body = resolve_cjk_fonts((26,), prefer_bold_for=())[26]
    font_meta = fonts[17]
    emoji_font = load_emoji_font()
    emoji_px = max(24, _text_height(font_body, "高A"))

    if dark:
        body_bg = (11, 13, 17)
        surface = (20, 23, 31)
        quote_bg = (28, 32, 43)
        border = (42, 47, 61)
        text_color = (244, 245, 247)
        muted = (142, 149, 165)
        pill_bg = (32, 36, 48)
        ring_col = (62, 68, 86)
    else:
        body_bg = (244, 245, 247)
        surface = (255, 255, 255)
        quote_bg = (248, 249, 251)
        border = (226, 229, 236)
        text_color = (24, 27, 34)
        muted = (104, 112, 130)
        pill_bg = (240, 242, 245)
        ring_col = (216, 221, 230)

    logo_raw = load_plugin_logo(logo_path or DEFAULT_LOGO_PATH)
    logo = _frame_circular_logo(logo_raw, size=40, ring_color=ring_col) if logo_raw is not None else None

    margin = 20
    radius = 12
    pad_x = 28
    header_h = 74
    row_pad_y = 24

    inner_w = CARD_WIDTH - margin * 2
    quote_pad_x = 24
    text_max = inner_w - pad_x * 2 - quote_pad_x * 2
    lines = wrap_cjk(body, font_body, max(80, text_max), emoji_font=emoji_font, emoji_px=emoji_px)
    if len(lines) > 10:
        lines = lines[:10]
        lines[-1] = lines[-1].rstrip() + "…"
    line_h = max(38, _text_height(font_body, "高A") + 11)
    quote_box_h = row_pad_y * 2 + line_h * len(lines)
    body_h = quote_box_h + 36

    label = format_copy_label(str(copy_count) if copy_count is not None else None)
    footer_h = 50
    inner_h = header_h + body_h + footer_h
    height = max(margin * 2 + inner_h, 280)

    im = Image.new("RGB", (CARD_WIDTH, height), body_bg)
    overlay = Image.new("RGBA", (CARD_WIDTH, height), (0, 0, 0, 0))
    card_box = [margin, margin, CARD_WIDTH - margin - 1, height - margin - 1]
    shadow_box = [card_box[0] + 2, card_box[1] + 5, card_box[2] + 2, card_box[3] + 5]
    try:
        ImageDraw.Draw(overlay).rounded_rectangle(shadow_box, radius=radius, fill=(0, 0, 0, 88 if dark else 20))
        im = Image.alpha_composite(im.convert("RGBA"), overlay.filter(ImageFilter.GaussianBlur(radius=6))).convert("RGB")
        body_layer = Image.new("RGBA", (CARD_WIDTH, height), (0, 0, 0, 0))
        ImageDraw.Draw(body_layer).rounded_rectangle(card_box, radius=radius, fill=surface + (255,), outline=border + (255,), width=1)
        im = Image.alpha_composite(im.convert("RGBA"), body_layer).convert("RGB")
    except Exception:
        ImageDraw.Draw(im).rounded_rectangle(card_box, radius=radius, fill=surface, outline=border, width=1)

    dr = ImageDraw.Draw(im)
    x0, y0 = margin, margin
    mid = y0 + header_h // 2

    # Header: accent dot + title on left, pill + circular 6657 logo on right
    hx = x0 + pad_x
    dr.ellipse([hx, mid - 5, hx + 10, mid + 5], fill=accent)
    hx += 22
    th = _text_height(font_title, title)
    dr.text((hx, mid - th / 2 - 1), title, fill=text_color, font=font_title)

    rx = x0 + inner_w - pad_x
    if logo is not None:
        lx = rx - logo.size[0]
        ly = mid - logo.size[1] // 2
        im = im.convert("RGBA")
        im.alpha_composite(logo, (int(lx), int(ly)))
        im = im.convert("RGB")
        dr = ImageDraw.Draw(im)
        rx = lx - 12

    if label:
        lw = _text_width(font_meta, label)
        lh = _text_height(font_meta, label)
        pw = int(lw + 24)
        ph = 32
        px0 = rx - pw
        py0 = mid - ph // 2
        dr.rounded_rectangle([px0, py0, rx, py0 + ph], radius=8, fill=pill_bg, outline=border, width=1)
        dr.text((px0 + 12, py0 + (ph - lh) / 2 - 1), label, fill=text_color, font=font_meta)

    div_y = y0 + header_h
    dr.line([(x0 + 1, div_y), (x0 + inner_w - 2, div_y)], fill=border, width=1)

    # Clean quote container (no orange rails)
    qx0 = x0 + pad_x
    qy0 = div_y + 18
    qx1 = x0 + inner_w - pad_x
    qy1 = qy0 + quote_box_h
    dr.rounded_rectangle([qx0, qy0, qx1, qy1], radius=10, fill=quote_bg, outline=border, width=1)

    ty = qy0 + row_pad_y
    tx = qx0 + quote_pad_x
    for line in lines:
        draw_text_mixed(im, dr, (tx, ty), line, font_body, text_color, emoji_font, emoji_px)
        ty += line_h

    # Footer
    foot_y = div_y + body_h
    dr.line([(x0 + 1, foot_y), (x0 + inner_w - 2, foot_y)], fill=border, width=1)
    left_meta = subtitle or "sb6657 烂梗库"
    bh = _text_height(font_meta, left_meta)
    dr.text((qx0, foot_y + (footer_h - bh) / 2 - 1), left_meta, fill=muted, font=font_meta)
    right_meta = "6657 梗图"
    rw = _text_width(font_meta, right_meta)
    dr.text((qx1 - rw, foot_y + (footer_h - bh) / 2 - 1), right_meta, fill=muted, font=font_meta)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, "PNG", optimize=True)
    return out_path


try:
    from .render_cache_utils import cached_png
except ImportError:
    from render_cache_utils import cached_png

render_meme_card = cached_png(render_cache_context)(render_meme_card)
