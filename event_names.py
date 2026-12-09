"""Chinese names for CS2 tournaments and stages on cards (precompiled + LRU-cached)."""
from __future__ import annotations
import re
from functools import lru_cache
from typing import List
SEP = "・"
_SERIES_RE = re.compile(
    r"(?<![a-z0-9])(?:blast|iem|esl|ecl|pgl|starladder|starseries|cct|fissure|thunderpick|betboom|"
    r"perfect world|esports world cup|ewc|major|intel extreme masters)(?![a-z0-9])"
)
_PHRASE_MAP = {
    "intel extreme masters": "IEM", "esports world cup": "电竞世界杯", "perfect world": "完美世界",
    "esl challenger league": "ESL 挑战者联赛", "esl pro league": "ESL 职业联赛",
    "world championship": "世界锦标赛", "world final": "总决赛", "grand final": "总决赛",
    "spring final": "春季总决赛", "fall final": "秋季总决赛", "summer final": "夏季总决赛",
    "winter final": "冬季总决赛", "north america": "北美", "south america": "南美",
    "hong kong": "香港", "rio de janeiro": "里约",
}
_PHRASE_RE = re.compile(
    r"(?<![a-z0-9])(" + "|".join(re.escape(k) for k in sorted(_PHRASE_MAP, key=len, reverse=True)) + r")(?![a-z0-9])"
)
_SEASON_RE = re.compile(r"(?<![a-z0-9])season\s+(\d{1,3})(?![0-9])"); _YEAR_RE = re.compile(r"20\d\d"); _WS_RE = re.compile(r"\s+")
_SPLIT_RE = re.compile(r"\s+-\s+"); _COLON_RE = re.compile(r"\s+([:：])"); _ASCII_ALPHA_RE = re.compile(r"[a-z]")
_WORDS = {
    "ecl": "ESL 挑战者联赛", "ewc": "电竞世界杯", "rivals": "巅峰赛", "open": "公开赛",
    "masters": "大师赛", "championship": "锦标赛", "championships": "锦标赛",
    "europe": "欧洲", "asia": "亚洲", "americas": "美洲", "china": "中国",
    "cologne": "科隆", "katowice": "卡托维兹", "krakow": "克拉科夫", "kraków": "克拉科夫",
    "dallas": "达拉斯", "rio": "里约", "stockholm": "斯德哥尔摩", "austin": "奥斯汀",
    "paris": "巴黎", "copenhagen": "哥本哈根", "budapest": "布达佩斯", "antwerp": "安特卫普",
    "atlanta": "亚特兰大", "shanghai": "上海", "beijing": "北京", "singapore": "新加坡",
    "astana": "阿斯塔纳", "belgrade": "贝尔格莱德", "lisbon": "里斯本", "malta": "马耳他",
    "bucharest": "布加勒斯特", "london": "伦敦", "chengdu": "成都", "riyadh": "利雅得",
    "melbourne": "墨尔本", "sydney": "悉尼", "toronto": "多伦多", "espoo": "埃斯波",
    "warsaw": "华沙", "dubai": "迪拜", "malmo": "马尔默", "malmö": "马尔默",
    "fall": "秋季", "autumn": "秋季", "spring": "春季", "summer": "夏季", "winter": "冬季",
}
_SEASON_CN = frozenset({"秋季", "春季", "夏季", "冬季"})
_UPPER_KEEP = frozenset({"blast", "iem", "esl", "pgl", "cct", "ecl", "ewc", "eu", "na", "cis", "fissure", "major"})
_STAGE_RES = tuple(
    (re.compile(r"(?<![A-Za-z0-9])" + p + r"(?![A-Za-z0-9])", re.I), rep)
    for p, rep in (
        (r"upper\s+bracket", "胜者组"), (r"lower\s+bracket", "败者组"), (r"group\s+stage", "小组赛"),
        (r"swiss\s+stage", "瑞士轮"), (r"opening\s+stage", "首轮阶段"), (r"elimination\s+stage", "淘汰阶段"),
        (r"play-?\s?ins?", "附加赛"), (r"playoffs?", "淘汰赛"), (r"quarter-?\s?finals?", "四分之一决赛"),
        (r"semi-?\s?finals?", "半决赛"), (r"grand\s+finals?", "总决赛"), (r"finals?", "决赛"),
        (r"stage\s+(\d+)", r"第\1阶段"), (r"round\s+(\d+)", r"第\1轮"),
    )
)
def _has_cjk(text: str) -> bool:
    return any("\u2e80" <= ch <= "\u9fff" for ch in (text or ""))
def _restore_case(tok: str, orig: dict) -> str:
    if tok in orig:
        return orig[tok]
    if tok in _UPPER_KEEP:
        return "Major" if tok == "major" else tok.upper()
    return tok.capitalize()
@lru_cache(maxsize=512)
def cn_event_name(raw: str) -> str:
    text = _WS_RE.sub(" ", (raw or "").replace("_", " ").replace("/", " ")).strip()
    if not text or _has_cjk(text):
        return (raw or "").strip()
    low = text.lower()
    if not _SERIES_RE.search(low):
        return (raw or "").strip()
    low = _SEASON_RE.sub("\x00第\\1赛季\x00", low); low = _PHRASE_RE.sub(lambda m: "\x00" + _PHRASE_MAP[m.group(1)] + "\x00", low); parts: List[str] = []
    for chunk in low.split("\x00"):
        if not chunk:
            continue
        if _has_cjk(chunk) and not _ASCII_ALPHA_RE.search(chunk):
            parts.append(chunk.strip())
        else:
            parts.extend(chunk.split())
    orig = {t.lower(): t for t in text.split()}; out = [_WORDS[t] if t in _WORDS else (t if _has_cjk(t) else _restore_case(t, orig)) for t in parts]
    if "Major" in out:
        out.remove("Major"); out.insert(next((k for k, t in enumerate(out) if _YEAR_RE.fullmatch(t)), len(out)), "Major")
    yi = next((k for k, t in enumerate(out) if _YEAR_RE.fullmatch(t)), -1)
    if yi >= 0:
        seasons = [t for t in out if t in _SEASON_CN]
        if seasons:
            out = [t for t in out if t not in _SEASON_CN]; yi = next(k for k, t in enumerate(out) if _YEAR_RE.fullmatch(t)); out[yi + 1 : yi + 1] = seasons
    return _COLON_RE.sub(r"\1", " ".join(out))
@lru_cache(maxsize=512)
def cn_stage_name(raw: str) -> str:
    s = (raw or "").strip()
    if not s or _has_cjk(s):
        return s
    for pat, rep in _STAGE_RES:
        s = pat.sub(rep, s)
    return _WS_RE.sub(" ", s).strip()
@lru_cache(maxsize=512)
def cn_event_label(event: str, *, base_override: str = "") -> str:
    parts = _SPLIT_RE.split((event or "").strip(), maxsplit=1); stage = cn_stage_name(parts[1]) if len(parts) == 2 else ""
    base = cn_event_name((base_override or parts[0] or "").strip())
    return f"{base}{SEP}{stage}" if base and stage else (base or stage)
