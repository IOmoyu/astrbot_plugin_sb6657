from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, AsyncMock
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from pathlib import Path
from presets import PRESETS, detect_active_preset
from predictions import MatchPredictionStore
import daily_top_card as dt
import match_card

class SwitchTests(IsolatedAsyncioTestCase):
    def test_palette(self):
        colors = set()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"preview.png"
            for key in ('ice', 'ember', 'jade', 'iris', 'cobalt', 'clay', 'carbon', 'nord', 'mocha', 'oxblood', 'ultra', 'mono', 'solar', 'latte', 'sage', 'irisfog', 'blush', 'sky'):
                dt.render_with_cjk_font("",match_card.render_prediction_card,team_a="a",team_b="b",out_path=path,match_palette=key)
                colors.add(path.read_bytes())
                self.assertEqual(dt.MATCH_PALETTE.get(), "cobalt")
        self.assertEqual(len(colors),18)

    def test_presets(self):
        for mode,preset in PRESETS.items():
            self.assertNotIn("prediction_enabled",preset["config"])
            for enabled in (True,False):
                self.assertEqual(detect_active_preset(dict(preset["config"],prediction_enabled=enabled)), mode)

    async def test_midgame_disable(self):
        from main import SB6657BarragePlugin as Plugin
        from webui import apply_config_payload
        p=Plugin.__new__(Plugin)
        p.config={}
        p._group_modes={"100000001":"high"}
        self.assertFalse(await p._maybe_open_prediction_window(object()))
        self.assertIn("关闭",await p._cmd_predict(None,"1"))
        self.assertIn("关闭",p._cmd_predict_leaderboard(None))
        self.assertFalse(await p._push_send("",SimpleNamespace(kind="prediction")))
        p._group_modes={"100000001":"low"}
        p.config["prediction_enabled"]=True
        p._prediction_close_tasks={}
        p._score_output_allowed=Mock(return_value=True)
        p._migrate_optin_stores_if_needed=Mock()
        p._optin_groups={"100000001":dict(enabled=True,umo="snowluma:GroupMessage:100000001")}
        p._push=Mock(submit=AsyncMock())
        m=SimpleNamespace(match_id="m",team1="A",team2="B",source="dual",raw={"mode":"dual"},status="live",event="CS2")
        with TemporaryDirectory() as tmp:
            p._predictions=MatchPredictionStore(Path(tmp)/"predictions.json")
            self.assertTrue(await p._maybe_open_prediction_window(m))
            self.assertTrue(p._predictions.is_window_open("m"))
            for name in ("_sync_meme_gate_from_config","_maybe_start_live_poller","_maybe_start_meme_poller","_maybe_start_highlight_listener","_configure_score_provider","_maybe_start_score_poller","_maybe_start_daily_top_task"):
                setattr(p,name,Mock())
            apply_config_payload(p,{"prediction_enabled":False,"match_palette":"jade"})
            self.assertEqual(p.config["match_palette"],"jade")
            self.assertFalse(p._prediction_close_tasks)
            self.assertFalse(p._predictions.is_window_open("m"))
            self.assertEqual(await p._close_prediction_window_and_push("m","A","B"),0)
            p._push.submit.assert_awaited_once()
