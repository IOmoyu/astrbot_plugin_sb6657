from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image
from dual_codec import verified_live_maps, players, compare, parse
from external_score import ExternalMatch
from score_dual import full_series, stats
from scoreboard import render_board
from test_dual import sample


def sides(mul=1):
    return [
        players(
            [
                dict(
                    name="player" + str(i),
                    id="csgo_pl_" + str(i),
                    kill=14 * mul,
                    death=9 * mul,
                    assist=3 * mul,
                    adr="98.6",
                    kast="81.0%",
                    rating="1.32",
                )
                for i in range(j, j + 5)
            ],
            True,
        )
        for j in (1, 6)
    ]


def result():
    return dict(
        status="final",
        series=[2, 0],
        maps=[dict(status="done", players=sides()) for i in range(2)],
        totals=sides(2),
    )


def record():
    return dict(
        score1=1,
        score2=0,
        mapBPDTOS=[dict(mapName="Mirage", mapId=3, type=2)],
        singleMatchDataDTOS=[
            dict(
                boxNum=1,
                mapId=3,
                scores="7:6,5:1",
                homeWinIcon="232003222000,111110100000",
                awayWinIcon="000440000444,000002000000",
            )
        ],
    )


class Boards(TestCase):
    def test_assist_and_rating(self):
        p = stats(sides())["team1"][0]
        self.assertEqual((p["a"], p["rating"], p["kast"]), (3, 1.32, 0.81))

    def test_no_rating(self):
        a = sides()
        a[0][0][6] = None
        self.assertIsNone(stats(a)["team1"][0]["rating"])

    def test_no_incomplete_roster(self):
        a = sides()
        a[1].pop()
        self.assertEqual(stats(a), {})

    def test_provider_total_not_mean(self):
        x = result()
        x["totals"][0][0][6] = "1.25"
        x["maps"][0]["players"][0].reverse()
        self.assertEqual(full_series(x)["team1"][0]["rating"], 1.25)

    def test_pending_aggregate(self):
        for col in (1, 2, 3, 7):
            x = result()
            x["totals"][0][0][col] = "101"
            self.assertEqual(full_series(x), {})

    def test_in_progress(self):
        x = result()
        x["status"] = "live"
        self.assertFalse(full_series(x))

    def test_split_map(self):
        self.assertEqual(verified_live_maps(record())[0]["score"], [13, 6])

    def test_bad_splits(self):
        for key, val in [
            ("scores", "7:5,5:2"),
            ("homeWinIcon", "null"),
            ("boxNum", 2),
            ("mapId", 99),
        ]:
            x = record()
            x["singleMatchDataDTOS"][0][key] = val
            self.assertFalse(verified_live_maps(x))

    def test_round_order(self):
        src, _ = parse(sample(1), "123")
        src["wm"]["maps"][0]["round_trace"] = "B" * 13 + "A" * 10
        src["five"]["maps"][0]["rounds"] = ["A" * 10 + "B" * 13]
        self.assertEqual(compare("123", src, {})["mode"], "hold")
        src["five"]["maps"][0]["rounds"] = ["B" * 13 + "A" * 10]
        self.assertEqual(compare("123", src, {})["mode"], "dual")

    def test_render_without_logo(self):
        m = ExternalMatch(
            "dual",
            "dual:123",
            "A",
            "B",
            2,
            0,
            best_of=3,
            status="completed",
            winner="A",
        )
        with TemporaryDirectory() as root:
            path = render_board(
                m, full_series(result()), "final", Path(root) / "test.png", (None, None)
            )
            with Image.open(path) as img:
                self.assertEqual(img.width, 1000)
                self.assertGreaterEqual(img.height, 1200)
                img.verify()
