"""Douyu「本场看点」model and text formatter (delivered via aiodouyu danmaku)."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple
PROBE_NOTES = "官方「本场看点」经 aiodouyu 监听 ai_live_highlight_entry/refresh 弹幕获取。"
@dataclass
class HighlightItem:
    hid: str; title: str; summary: str = ""; time_label: str = ""; heat: str = ""; emotes: Dict[str, int] = field(default_factory=dict); raw: Any = None
    def dedupe_key(self) -> str:
        return f"hl:{self.hid}" if self.hid else f"hl:t:{(self.title or '')[:80]}"
def format_highlight_text(item: HighlightItem) -> str:
    lines = ["【本场看点】"]
    if item.time_label:
        lines.append(f"⏱ {item.time_label}")
    if item.heat:
        lines.append(f"热度 {item.heat}")
    title = (item.title or item.summary or "").strip()
    if title:
        lines.append(title)
    if item.summary and item.summary.strip() and item.summary.strip() != title:
        lines.append(item.summary.strip())
    if item.emotes:
        bits = " · ".join(f"{k} {v}" for k, v in list(item.emotes.items())[:6])
        if bits:
            lines.append(bits)
    return "\n".join(lines)
def fetch_highlights(rid: str, *, show_id: str = "", timeout: float = 12.0) -> Tuple[List[HighlightItem], str]:
    return [], "unavailable:" + PROBE_NOTES
