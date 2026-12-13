import json
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from webui import _watching_payload, apply_config_payload, build_config_payload
from sports import PALETTES

class ConsoleTest(TestCase):
    def setUp(self):
        rows = [dict(nick="A",pid="private",adr=80,k=1,d=1,a=1)]*5
        self.m = SimpleNamespace(team1="G2",team2="test",team1_score=0,team2_score=0,
            best_of=3, match_id="match", status="live", source="dual",
            event="test",current_map="Dust2",map_label=lambda:"0:0",
            maps=[dict(name="Dust2",state="live",s1=0,s2=0,extra="private")],
            raw=dict(players={"dust2":{"team1":rows,"team2":rows}}))
        self.p = SimpleNamespace(config={},_score=SimpleNamespace(bound=self.m),_player_stats_enabled=lambda: True)

    def test_current(self):
        data = _watching_payload(self.p)
        self.assertEqual(data["score"],"0 : 0")
        self.assertEqual(data["map_rows"][0]["s1"],0)
        self.assertEqual(data["players"][0][0]["nick"],"A")
        self.assertNotIn("private",json.dumps(data))
        self.assertTrue(data["badges"][0])
        self.assertFalse(data["badges"][1])

    def test_hidden(self):
        self.p._player_stats_enabled=lambda: False
        self.assertNotIn("players",_watching_payload(self.p))
        self.p._tonight_override={"kind":"no_match"}
        self.assertFalse(_watching_payload(self.p)["active"])

    def test_partial(self):
        self.m.raw["players"]["dust2"]["team1"]=[]
        self.assertNotIn("players",_watching_payload(self.p))
        self.m.status="completed"
        self.assertNotIn("players",_watching_payload(self.p))

    def test_palettes(self):
        self.assertEqual(build_config_payload(self.p)["config"]["match_palette"],"cobalt")
        js=(Path(__file__).resolve().parents[1]/"views/dashboard/app.js").read_text()
        for key,cols in PALETTES.items():
            line=next(s for s in js.splitlines() if 'value:"'+key+'"' in s)
            self.assertTrue(all(c in line for c in cols))
            apply_config_payload(self.p, {"match_palette":key})
            self.assertEqual(self.p.config["match_palette"],key)
        with self.assertRaises(ValueError):
            apply_config_payload(self.p, {"match_palette":"invalid"})
