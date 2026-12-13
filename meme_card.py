"""Single-meme image card unified with the 6657 CS2 Studio card system."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

try:
    from .daily_top_card import PillowUnavailable, render_cache_context
except ImportError:
    from daily_top_card import PillowUnavailable, render_cache_context

TITLE_DEFAULT = "新梗"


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
        pass
    except Exception as exc:
        raise PillowUnavailable(f"Pillow 不可用：{exc!r}") from exc

    body = (text or "").strip()
    if not body:
        raise ValueError("烂梗卡片没有可绘制的正文")

    dark = str(theme or "dark").strip().lower() != "light"
    if __package__:
        from .sports import editorial
    else:
        from sports import editorial
    return editorial(locals())


try:
    from .render_cache_utils import cached_png
except ImportError:
    from render_cache_utils import cached_png

render_meme_card = cached_png(render_cache_context)(render_meme_card)
