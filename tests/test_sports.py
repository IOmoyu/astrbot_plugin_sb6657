from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from PIL import Image
import match_card as c
import daily_top_card as d
import meme_card as meme
import preview_samples as samples


class Sports(TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.p = Path(root.name) / "card.png"

    def check(self, fn, *args, **kwargs):
        result = fn(*args, out_path=self.p, **kwargs)
        if isinstance(result, tuple):
            self.assertTrue(result[1])
            self.assertEqual(result[0], self.p)
        else:
            self.assertEqual(result, self.p)
        with Image.open(self.p) as im:
            self.assertEqual(im.width, 1000)
            im.verify()

    def test_empty_schedule(self):
        self.check(c.render_schedule_card, [])

    def test_full_schedule(self):
        self.check(c.render_schedule_card, samples.sample_schedule_rows() * 2)

    def test_text(self):
        for theme in ["dark", "light"]:
            self.check(
                meme.render_meme_card, "反转了！🔥\n" + "调一下状态" * 40, theme=theme
            )
            self.check(d.render_daily_top_card, d.SAMPLE_ITEMS, theme=theme)

    def test_no_votes(self):
        self.check(c.render_prediction_card, team_a="A" * 100, team_b="试验队")

    def test_closed_and_settled(self):
        for settled in [True, False]:
            self.check(
                c.render_prediction_card,
                team_a="A",
                team_b="B",
                closed=True,
                settled=settled,
                winner="A" if settled else "",
                count_a=7,
                count_b=0,
                pct_a=100,
                pct_b=0,
            )

    def test_no_events(self):
        self.check(c.render_recap_card, velocity={})
        self.check(c.render_welcome_card)
        self.check(c.render_help_card, commands=[("6657 赛程", "查看赛程")])

    def test_compact(self):
        self.check(
            c.render_hltv_style_card,
            title="CS2",
            team_a="TBD",
            team_b="B",
            status="upcoming",
            start_label="20:00 开赛",
        )
        self.check(
            c.render_map_end_card,
            team_a="A",
            team_b="B",
            series=(1, 1),
            event="Major",
            map_name="Ancient",
            map_no=2,
            map_score=(5, 13),
            next_map="Dust2",
        )
