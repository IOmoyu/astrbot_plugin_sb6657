"""1.1.0 settings and replay checks. No network or QQ adapter required."""
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock

from map_events import MapEndTracker
from panel_settings import FIELDS
from predictions import MatchPredictionStore
from presets import PRESETS
from result_preferences import load_overrides, resolve_frequency
from webui import apply_config_payload, apply_group_update, build_config_payload, build_group_table


class OptionsTest(TestCase):
    def test_defaults_and_presets(self):
        plugin = SimpleNamespace(config=dict(site_token="private"))
        defaults = build_config_payload(plugin)["config"]
        self.assertEqual(len(defaults), 57)
        self.assertEqual(set(defaults), set(FIELDS))
        self.assertNotIn("site_token", defaults)
        self.assertEqual(apply_config_payload(plugin, defaults)["changed"], [])
        self.assertEqual(defaults["result_frequency"], "follow")
        self.assertEqual(defaults["prediction_window_minutes"], 5)
        self.assertFalse(defaults["prediction_enabled"])
        for item in PRESETS.values():
            self.assertFalse(set(item["config"]).intersection({
                "result_frequency", "map_end_push_enabled", "prediction_enabled",
                "watch_card_push_enabled", "team_watch_enabled", "daily_top_enabled",
            }))
        demo = Path(__file__).resolve().parents[1] / "views/dashboard/preview/config.json"
        self.assertEqual(json.loads(demo.read_text())["config"], defaults)

    def test_invalid_values_never_partly_saved(self):
        p = SimpleNamespace(config={"site_token": "private"})
        bad = dict(prediction_window_minutes=31, external_score_poll_sec=59,
                   result_frequency="invalid", prediction_settlement_notice="yes",
                   daily_top_time="24:01", player_stats_enabled="why",
                   live_platforms="unknown", min_interval_sec="nan",
                   meme_push_max_batch=1.9, cjk_font_path=[], card_theme="blue")
        for key, value in bad.items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                apply_config_payload(p, {"map_end_push_enabled": False, key: value})
            self.assertEqual(p.config, {"site_token": "private"})

    def test_partial_and_rollback(self):
        class Faulty(dict):
            def save_config(self):
                raise OSError("fail")
        p = SimpleNamespace(config=Faulty(site_token="private", result_frequency="map"))
        with self.assertRaises(RuntimeError):
            apply_config_payload(p, dict(prediction_enabled=True, result_frequency="series"))
        self.assertEqual(p.config, dict(site_token="private", result_frequency="map"))
        p.config = dict(p.config)
        apply_config_payload(p, {"config":{"daily_top_time":"8:30","site_token":"new",
                                           "cjk_font_path":"/font.ttf","prediction_window_minutes":1}})
        self.assertEqual(p.config, dict(site_token="private", result_frequency="map",
            cjk_font_path="/font.ttf", daily_top_time="08:30", prediction_window_minutes=1))


class ReplayTest(IsolatedAsyncioTestCase):
    def setUp(self):
        from main import SB6657BarragePlugin as Plugin
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = self.p = Plugin.__new__(Plugin)
        p.config = {}
        self.gids = ["100000001", "100000002", "100000003"]
        p._optin_groups = {g:dict(umo=f"snowluma:GroupMessage:{g}", enabled=True) for g in self.gids}
        p._meme_optin_groups = {self.gids[0]: dict(p._optin_groups[self.gids[0]])}
        p._group_modes = dict(zip(self.gids, ["low","balanced","high"]))
        p._result_overrides_path = Path(tmp.name) / "result_frequency.json"
        p._result_overrides = {}
        p._card_optout = {}
        p._daily_top_groups = {}
        p._unloaded = False
        p._migrate_optin_stores_if_needed = Mock()
        p._score_token = Mock(return_value=0)
        p._monitor = Mock(disarm=Mock(return_value=False))
        p._map_tracker = MapEndTracker()
        p._map_push_lock = asyncio.Lock()
        p._render_map_event_card = AsyncMock(return_value=None)
        p._push_many = AsyncMock(return_value=1)
        p._push = Mock(submit=AsyncMock())
        p._predictions = MatchPredictionStore(Path(tmp.name)/"predictions.json")
        p._prediction_close_tasks = {}
        p._schedule_prediction_close = Mock()
        self.m = SimpleNamespace(match_id="dual:sample", team1="A", team2="B", event="CS2",
                                 source="dual", status="live", raw={"mode":"dual"}, stale=False,
                                 team1_score=0, team2_score=0, maps=[])

    def override(self, gid, value):
        return apply_group_update(self.p, dict(field="result_frequency", group_id=gid, value=value))

    async def replay(self, bo, winners):
        p, m = self.p, self.m
        p._push_many.reset_mock()
        p._map_tracker = MapEndTracker()
        m.status = "live"
        m.best_of = bo
        m.team1_score = m.team2_score = 0
        m.maps = [dict(name=f"Map{i}", state="pending", s1=0, s2=0) for i in range(bo)]
        await p._after_score_poll(m)
        for i, side in enumerate(winners):
            m.maps[i].update(state="done", s1=13 if side=="A" else 9, s2=13 if side=="B" else 9)
            m.team1_score += int(side=="A")
            m.team2_score += int(side=="B")
            if max(m.team1_score,m.team2_score) > bo//2:
                m.status = "completed"
            await p._after_score_poll(m)
            await p._after_score_poll(m)
        receipts = {g:[] for g in self.gids}
        for args in p._push_many.await_args_list:
            for umo in args.args[0]:
                receipts[umo.split(":")[-1]].append(args.args[1])
        return list(receipts.values())

    async def test_replay_follow_and_explicit(self):
        for bo, winners in [(1,"A"), (3,"AA"), (3,"ABA"), (5,"BAABB")]:
            with self.subTest(bo=bo, winners=winners):
                every = ["map"]*(len(winners)-1)+["final"]
                self.p._group_modes = dict(zip(self.gids, ["low", "balanced", "high"]))
                self.p.config["result_frequency"] = "follow"
                self.assertEqual(await self.replay(bo,winners), [["final"],["final"],every])
                # Explicit group modes override a global result default.
                self.p.config["result_frequency"] = "series"
                self.assertEqual(await self.replay(bo,winners), [["final"],["final"],every])
                self.p._group_modes.clear()
                self.assertEqual(await self.replay(bo,winners), [["final"]]*3)
                self.p.config["result_frequency"] = "map"
                self.assertEqual(await self.replay(bo,winners), [every]*3)

    async def test_groups_and_master_gates(self):
        a,b,c = self.gids
        p = self.p
        for gid,mode in zip(self.gids, ["map","off","series"]):
            self.override(gid,mode)
        p._result_overrides = load_overrides(p._result_overrides_path)
        self.assertEqual([r["result_effective"] for r in build_group_table(p)], ["map","off","series"])
        self.assertEqual(await self.replay(3,"ABA"), [["map","map","final"],[],["final"]])
        self.override(a,"inherit")
        self.assertNotIn(a,load_overrides(p._result_overrides_path))
        self.assertEqual(resolve_frequency(p,a),"series")
        with self.assertRaises(ValueError):
            self.override("100000099", "map")
        with self.assertRaises(ValueError):
            self.override(a, "invalid")
        p._card_optout[a] = "off"
        p._optin_groups[c]["enabled"] = False
        self.assertEqual(await self.replay(3,"AA"), [[],[],[]])
        p._card_optout.clear()
        for k,v in [("map_end_push_enabled",False),("external_score_enabled",False),("external_score_provider","none")]:
            p.config = {k:v}
            self.assertEqual(await self.replay(3,"ABA"), [[],[],[]])
            self.assertFalse(await p._push_send(p._optin_groups[a]["umo"],SimpleNamespace(kind="final")))

            self.assertEqual(p._delivery_log[a]["status"], "skipped")

    async def test_unconfirmed_match_ignored(self):
        for stale, mode in [(True,"dual"),(False,"pending")]:
            self.m.stale, self.m.raw["mode"] = stale, mode
            self.assertEqual(await self.replay(3,"ABA"), [[],[],[]])

    async def test_window_and_bare_reply(self):
        p,m = self.p,self.m
        p.config.update(prediction_enabled=True, prediction_window_minutes=12,
                        prediction_bare_reply=False, prediction_close_notify_empty=False)
        p._score_available = Mock(return_value=True)
        p._extract_group_id = Mock(return_value=self.gids[0])
        p._resolve_card_match = AsyncMock(return_value=m)
        self.assertIn("未记票", await p._cmd_predict(None,"1"))
        self.assertTrue(await p._maybe_open_prediction_window(m))
        p._schedule_prediction_close.assert_called_once_with(m, delay_sec=720)
        notice = p._push.submit.await_args.kwargs["text"]
        self.assertIn("12 分钟", notice)
        self.assertIn("6657 竞猜 1", notice)
        self.assertNotIn("直接回复", notice)
        self.assertFalse(await p._maybe_open_prediction_window(m))
        p._push.submit.reset_mock()
        await p._close_prediction_window_and_push(m.match_id,"A","B")
        p._push.submit.assert_not_awaited()
        self.assertIn("未记票", await p._cmd_predict(None,"2"))

    async def test_settlement_switch_keeps_stats(self):
        p,m = self.p,self.m
        m.status = "completed"
        gid = self.gids[0]
        p.config.update(prediction_enabled=True)
        for switch, cards, expected in [("off",True,0),("on",False,1),("follow",True,1),("follow",False,0)]:
            p.config.update(prediction_settlement_notice=switch,map_end_push_enabled=cards)
            p._push.submit.reset_mock()
            p._predictions = Mock(settle_match=Mock(return_value={gid:"ok"}))
            await p._settle_finished_predictions(m, (2,1))
            p._predictions.settle_match.assert_called_once_with(m.match_id, "A")
            self.assertEqual(p._push.submit.await_count, expected)


    async def test_final_content_respects_switches(self):
        from preview_samples import SAMPLE_NEXT, sample_map_event
        p = self.p
        del p._render_map_event_card
        p._monitor.bo = 3
        p._team_logos = Mock(return_value=(None,None,None))
        p._score_stamp = Mock(return_value="")
        p._card_footnote = Mock(return_value="")
        p._data_dir = p._result_overrides_path.parent
        p._danmaku_velocity_snapshot = Mock(return_value={"peak_msgs_per_min": 100})
        p._render_with_font = Mock(return_value=(None,"ok"))
        for final, highlight, next_match in [(True,True,True), (True,False,True),
                                             (True,True,False), (False,True,True)]:
            p.config.update(series_highlight_enabled=highlight, series_next_match_enabled=next_match)
            m, ev = sample_map_event(final)
            await p._render_map_event_card(m, ev, sample=True, next_match=SAMPLE_NEXT)
            args = p._render_with_font.call_args.kwargs
            self.assertEqual(bool(args["danmaku_highlight"]), final and highlight)
            self.assertEqual(bool(args["next_match"]), final and next_match)
