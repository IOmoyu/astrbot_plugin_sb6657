import json
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dual_codec import process
import pathlib, urllib
from dual_http import pull


def sample(n=0):
    maps = [("inferno", 10, 13), ("anubis", 13, 9), ("ancient", 16, 12)]
    a, b = [(0, 0), (0, 1), (1, 1), (2, 1)][n]
    fm = []
    wm = []
    for i, (name, x, y) in enumerate(maps):
        fm.append(
            dict(
                map_name=name,
                status="2" if i < n else "-1",
                result="t1" if x > y else "t2",
                t1_stats={"all_score": x},
                t2_stats={"all_score": y},
            )
        )
        if i < n:
            wm.append(
                dict(
                    mapDTO={"nameEn": name},
                    score1=x,
                    score2=y,
                    winnerTeamId=1 if x > y else 2,
                )
            )
    f = dict(
        mc_info=dict(
            id="csgo_mc_123",
            format="3",
            plan_ts="1000",
            t1_info=dict(id="hltv_team_1", disp_name="A"),
            t2_info=dict(id="csgo_tm_2", disp_name="B"),
        ),
        global_state=dict(status="2" if n == 3 else "1", t1_score=a, t2_score=b),
        bouts_state=fm,
    )
    w = dict(
        matchId=123,
        bo="bo3",
        startTime=1000000,
        team1Id=1,
        team2Id=2,
        team1DTO={"name": "A"},
        team2DTO={"name": "B"},
        status=3 if n == 3 else 1,
        score1=a,
        score2=b,
        statsDTOList=wm,
    )
    return [
        dict(at="mock", source=k, body={"match": v})
        for k, v in [("five", f), ("wm", w)]
    ]


def run(n, state):
    return process(sample(n), "123", state)


class Cases(unittest.TestCase):
    def test_replay(self):
        state = {}
        self.assertEqual(
            [run(i, state)["events"] for i in (0, 1, 1, 2, 3, 3)],
            [[], ["map:inferno"], [], ["map:anubis"], ["map:ancient", "final"], []],
        )

    def test_restart(self):
        state = {}
        run(0, state)
        run(1, state)
        self.assertEqual(run(1, json.loads(json.dumps(state)))["events"], [])

    def test_no_historical_spam(self):
        self.assertEqual(run(3, {})["events"], [])

    def test_drop_unplayed(self):
        self.assertEqual(len(run(2, {})["maps"]), 2)

    def test_quick_ignored(self):
        rows = sample(0)
        x = rows[0]["body"]["match"]["bouts_state"][0]
        x.update(
            status="1",
            t1_stats=dict(all_score=6, quick_score=7),
            t2_stats=dict(all_score=4),
        )
        self.assertEqual(process(rows, "123", {})["maps"][0]["score"], [6, 4])

    def test_failover(self):
        for index, mode in [(0, "single-wm"), (1, "single-five")]:
            st = {}
            run(0, st)
            rows = sample(3)
            rows[index]["error"] = "HTTP 429"
            r = process(rows, "123", st)
            self.assertEqual((r["mode"], r["events"]), (mode, []))
            self.assertFalse(st["123"]["final"])

    def test_double_loss(self):
        self.assertEqual(
            process(
                [dict(source=k, error="timeout", at="mock") for k in ["five", "wm"]],
                "123",
                {},
            )["mode"],
            "offline",
        )

    def test_identity(self):
        rows = sample(1)
        rows[1]["body"]["match"]["team1Id"] = 77
        self.assertEqual(process(rows, "123", {})["mode"], "identity_conflict")

    def test_conflict(self):
        rows = sample(3)
        rows[1]["body"]["match"]["statsDTOList"][1]["score1"] = 12
        self.assertEqual(process(rows, "123", {})["mode"], "hold")

    def test_rollback(self):
        st = {}
        run(2, st)
        self.assertEqual(run(1, st)["mode"], "hold")

    def test_stale_final(self):
        st = {}
        run(3, st)
        self.assertEqual(run(2, st)["mode"], "hold")

    def test_cooldown(self):
        with (
            TemporaryDirectory() as d,
            patch(
                "urllib.request.urlopen",
                side_effect=urllib.error.HTTPError(
                    "x", 429, "limit", {"Retry-After": "90000"}, None
                ),
            ) as get,
        ):
            root = pathlib.Path(d)
            self.assertEqual(pull(root, "five", "123")["http"], 429)
            self.assertEqual(pull(root, "five", "123")["error"], "cooldown")
            self.assertEqual(get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
