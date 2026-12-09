"""Sample matches & telemetry for dashboard card previews."""
from __future__ import annotations
import copy, time
from typing import Any, Dict, List, Tuple
try:
    from .external_score import ExternalMatch
    from .map_events import MapEvent
except ImportError:
    from external_score import ExternalMatch
    from map_events import MapEvent
SAMPLE_ID = "preview-sample"; SAMPLE_EVENT = "BLAST Rivals Fall 2026 - Group B"; SAMPLE_NEXT = {"time": "22:30", "team_a": "Falcons", "team_b": "MOUZ"}
def _maps(*rows: Tuple[str, Any, Any, str]):
    return [{"name": n, "s1": a, "s2": b, "state": st, "winner": None} for n, a, b, st in rows]
def sample_live_match() -> ExternalMatch:
    return ExternalMatch(
        source="sample", match_id=SAMPLE_ID, team1="Vitality", team2="G2",
        team1_score=1, team2_score=0, map_score1=12, map_score2=10, best_of=3, status="live",
        event=SAMPLE_EVENT, current_map="Mirage", current_round=23,
        maps=_maps(("Inferno", 13, 9, "done"), ("Mirage", 12, 10, "live"), ("Nuke", None, None, "pending")),
        start_ts=time.time() - 3000,
    )
def sample_finished_match() -> ExternalMatch:
    m = sample_live_match(); m.team1_score, m.team2_score, m.map_score1, m.map_score2, m.status, m.current_map = 2, 0, None, None, "completed", ""
    m.maps = _maps(("Inferno", 13, 9, "done"), ("Mirage", 13, 7, "done"), ("Nuke", None, None, "pending"))
    return m
def sample_map_event(final: bool) -> Tuple[ExternalMatch, MapEvent]:
    if final:
        m = sample_finished_match()
        return m, MapEvent("final", SAMPLE_ID, 1, 2, "Mirage", (13, 7), (2, 0), "", copy.deepcopy(m.maps))
    m = sample_live_match(); maps = _maps(("Inferno", 13, 9, "done"), ("Mirage", None, None, "pending"), ("Nuke", None, None, "pending"))
    return m, MapEvent("map", SAMPLE_ID, 0, 1, "Inferno", (13, 9), (1, 0), "Mirage", maps)
def sample_schedule_rows() -> List[Dict[str, Any]]:
    return [
        {"match_id": SAMPLE_ID, "team1": "Vitality", "team2": "G2", "score": "1:0", "status": "live", "bo": "BO3", "tier": "S", "event": "BLAST 巅峰赛 2026 秋季"},
        {"match_id": "sample-2", "team1": "Team Spirit", "team2": "Falcons", "score": "0:1", "status": "live", "bo": "BO3", "tier": "S", "event": "BLAST 巅峰赛 2026 秋季"},
        {"match_id": "sample-3", "team1": "MOUZ", "team2": "Natus Vincere", "status": "upcoming", "time_label": "22:30", "bo": "BO3", "tier": "S", "event": "BLAST 巅峰赛 2026 秋季"},
        {"match_id": "sample-4", "team1": "FURIA", "team2": "The MongolZ", "status": "upcoming", "time_label": "01:00", "bo": "BO3", "tier": "A+", "event": "IEM 成都 2026"},
    ]
def sample_velocity() -> Dict[str, Any]:
    return {
        "msgs_per_min": 148, "peak_msgs_per_min": 212, "unique_senders_per_min": 96,
        "hype_level": "极高", "hype_code": "nuclear", "total_observed": 3420,
        "top_phrases": [
            {"text": "ZywOo 这一枪太离谱了", "count": 29, "senders": 24},
            {"text": "裁判快 pause 吧", "count": 18, "senders": 15},
            {"text": "小蜜蜂今天全员开挂", "count": 14, "senders": 12},
            {"text": "NiKo 沙鹰又要名场面了", "count": 11, "senders": 9},
            {"text": "玩机器复盘预警", "count": 8, "senders": 7},
        ],
        "recent_emitted": [{"text": "ZywOo 这一枪太离谱了", "count": 29, "senders": 24, "ts": time.time() - 45}],
    }
def card_titles() -> Dict[str, str]:
    return {
        "match": "赛况卡", "map_end": "图终卡", "series_end": "系列终局卡", "golive": "开播在看卡",
        "schedule": "赛程卡", "recap": "热度战报卡", "meme": "单条梗卡", "prediction": "竞猜支持率卡",
        "welcome": "10秒上手卡", "help": "帮助小卡", "daily_top": "今日高位",
    }
