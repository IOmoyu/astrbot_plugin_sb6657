import unittest

from dual_codec import process, trace
from test_dual import sample


class Validation(unittest.TestCase):
    def test_inconsistent_rounds(self):
        rows = sample(3)
        rows[0]["body"]["match"]["bouts_state"][0]["t1_stats"]["fh_data"] = [0, 1]
        self.assertEqual(process(rows, "123", {})["mode"], "hold")

    def test_round_trace(self):
        rec = {
            "t1_stats": dict(fh_data=[1, 0, 0], sh_data=[0, 2], ot_data=[0, 2]),
            "t2_stats": dict(fh_data=[0, 2, 0], sh_data=[1, 0], ot_data=[1, 0]),
        }
        self.assertEqual(trace(rec), ["AB", "BA", "BA"])

    def test_early_result(self):
        rows = sample(1)
        for rec in rows:
            m = rec["body"]["match"]
            if "global_state" in m:
                m["global_state"]["status"] = "2"
            else:
                m["status"] = 3
        self.assertEqual(process(rows, "123", {})["mode"], "hold")

    def test_invalid_live_series(self):
        rows = sample(1)
        rows[0]["body"]["match"]["global_state"]["t2_score"] = 0
        rows[1]["body"]["match"]["score2"] = 0
        self.assertEqual(process(rows, "123", {})["mode"], "hold")

    def test_bp_direction(self):
        rows = sample(1)
        rows[0]["body"]["match"]["global_state"]["bp_map_item"] = [
            dict(map_name="Nuke", bp_type="ban", team_side="t1")
        ]
        m = rows[1]["body"]["match"]
        m["singleMatchDataDTOS"] = [dict(homeTeamId=55, awayTeamId=56)]
        m["mapBPDTOS"] = [dict(mapName="nuke", teamId=55, type=1)]
        self.assertTrue(process(rows, "123", {})["bp_equal"])
        m["mapBPDTOS"][0]["teamId"] = 56
        self.assertFalse(process(rows, "123", {})["bp_equal"])
