"""Network-free coverage for shared Douyu listener, group policy and card dispatch."""
import asyncio
import copy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from danmaku_meme import DanmakuMemeTracker
from delivery import score_state
from douyu_highlight_danmaku import import_aiodouyu
from meme_push import SeenIdRing
from push_queue import PushQueue
from result_preferences import resolve_frequency
from webui import build_group_table


class StreamTest(IsolatedAsyncioTestCase):
    def setUp(self):
        from main import SB6657BarragePlugin as Plugin
        p = self.p = Plugin.__new__(Plugin)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p.config = dict(global_push_mode="low", live_platforms="douyu", highlight_push_enabled=False,
                        danmaku_meme_push_enabled=False, meme_push_enabled_global=False)
        p._highlight_seen_path = Path(temp.name) / "seen.json"
        p._highlight_seen = SeenIdRing.load(p._highlight_seen_path)
        p._highlight_stop, p._highlight_wake = asyncio.Event(), asyncio.Event()
        p._reset_heat("checking")
        p._monitor = NS(active=False)
        p._meme_optin_groups, p._optin_groups = {}, {}
        p._migrate_optin_stores_if_needed = Mock()
        p._push_danmaku_candidate = AsyncMock(return_value=0)
        p._send_live_notify = AsyncMock()
        self.snap = NS(is_live=True, rid="6657", is_loop=False, show_time=100)
        self.lib = import_aiodouyu().DanmakuClient

    def test_minute_counts_before_filter_and_peak_between_reads(self):
        t = DanmakuMemeTracker()
        for i in range(6):
            t.observe("a", str(i % 2 + 1), now=10)
        t.observe("hello", "", now=15)
        late = t.velocity_snapshot(now=70)
        self.assertEqual((late["msgs_per_min"], late["unique_senders_per_min"], late["peak_msgs_per_min"]), (1, 0, 7))
        self.assertEqual(t.velocity_snapshot(now=75)["msgs_per_min"], 0)
        t.reset()
        self.assertEqual(t.velocity_snapshot(now=77)["peak_msgs_per_min"], 0)

    async def test_heat_without_match_groups_highlights_or_meme_push(self):
        # Use the bundled async generator. Only the underlying network I/O is faked.
        p = self.p
        self.assertTrue(p._listen_want_listen())
        self.assertFalse(p._highlight_want_listen())
        self.assertFalse(p._danmaku_meme_want_listen())
        incoming = asyncio.Queue()
        ready = asyncio.Event()
        async def read_message():
            ready.set()
            return await incoming.get()
        with patch.object(self.lib, "_connect", new_callable=AsyncMock) as connect, \
             patch.object(self.lib, "_read_message", side_effect=read_message):
            job = asyncio.create_task(p._highlight_listen_session(self.snap))
            try:
                await asyncio.wait_for(ready.wait(), 1)
                self.assertEqual(p._danmaku_velocity_snapshot()["state"], "waiting")
                await asyncio.sleep(2.12)
                self.assertFalse(job.done(), "check timer must not cancel the async generator")
                for i in range(9):
                    incoming.put_nowait(dict(type="chatmsg", uid=str(i % 4 + 1), txt="这也能翻盘"))
                for _ in range(100):
                    if p._danmaku_velocity_snapshot()["total_observed"] == 9: break
                    await asyncio.sleep(.005)
                data = p._danmaku_velocity_snapshot()
                self.assertEqual((data["state"], data["msgs_per_min"], data["unique_senders_per_min"],
                                  data["peak_msgs_per_min"]), ("live", 9, 4, 9))
                self.assertTrue(data["recent_emitted"])
                connect.assert_awaited_once()
                p._push_danmaku_candidate.assert_not_awaited()
                p._send_live_notify.assert_not_awaited()
                incoming.put_nowait(dict(type="rss", ss="1", ivl="1"))
                await asyncio.wait_for(job, 1)
                self.assertEqual(p._danmaku_velocity_snapshot()["state"], "offline")
                self.assertIsNone(p._active_danmaku_tracker)
            finally:
                job.cancel()
                await asyncio.gather(job, return_exceptions=True)

    async def test_live_and_heat_share_a_douyu_check(self):
        p = self.p
        p._douyu_cached = None
        p._douyu_check_lock = asyncio.Lock()
        p._timeout_sec = lambda: 8
        with patch("main.fetch_room_status", return_value=self.snap) as fetch:
            a,b = await asyncio.gather(p._fetch_douyu_snapshot(),p._fetch_douyu_snapshot())
            self.assertIs(a,b)
            fetch.assert_called_once()
            p.config["douyu_rid"]="1234567"
            await p._fetch_douyu_snapshot()
            self.assertEqual(fetch.call_count, 2)

    async def test_same_session_reconnect_and_new_broadcast(self):
        p = self.p
        count = 0
        states = []
        async def messages(client):
            nonlocal count
            count += 1
            yield {"type":"aiodouyu.connected"}
            yield {"type":"chatmsg","uid":str(count),"txt":"反转"}
            states.append(p._danmaku_velocity_snapshot())
            yield {"type":"aiodouyu.disconnected"}
            states.append(p._danmaku_velocity_snapshot())
        with patch.object(self.lib, "_iterate", messages):
            for start in [100,100,500]:
                self.snap.show_time = start
                await p._highlight_listen_session(self.snap)
        self.assertEqual([x["peak_msgs_per_min"] for x in states[::2]], [1,2,1])
        self.assertEqual([x["state"] for x in states[1::2]], ["reconnecting"]*3)

    async def test_loop_and_disabled(self):
        p = self.p
        self.snap.is_loop = True
        with patch.object(self.lib, "_connect", new_callable=AsyncMock) as connect:
            await p._highlight_listen_session(self.snap)
            self.assertEqual(p._danmaku_velocity_snapshot()["state"], "offline")
            p.config["danmaku_heat_enabled"] = False
            self.snap.is_loop = False
            self.assertFalse(p._listen_want_listen())
            await p._highlight_listen_session(self.snap)
            self.assertEqual(p._danmaku_velocity_snapshot()["state"], "disabled")
            connect.assert_not_awaited()
        p.config.update(danmaku_heat_enabled=True, live_platforms="douyin")
        self.assertFalse(p._listen_want_listen())

    async def test_meme_push_still_works_when_heat_disabled(self):
        p = self.p
        p.config.update(danmaku_heat_enabled=False, global_push_mode="high", meme_push_enabled_global=True,
                        danmaku_meme_push_enabled=True)
        p._meme_optin_groups["100000001"] = dict(umo="snowluma:GroupMessage:100000001", enabled=True)
        async def messages(client):
            for i in range(9):
                yield dict(type="chatmsg", uid=str(i+1), txt="这也能翻盘")
        with patch.object(self.lib, "_iterate", messages):
            await p._highlight_listen_session(self.snap)
        self.assertEqual(p._danmaku_velocity_snapshot()["state"], "disabled")
        p._push_danmaku_candidate.assert_awaited_once()


class GroupTest(IsolatedAsyncioTestCase):
    def setUp(self):
        from main import SB6657BarragePlugin as Plugin
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p = self.p = Plugin.__new__(Plugin)
        p._data_dir = Path(temp.name)
        p.config = dict(global_push_mode="low", result_frequency="series", watch_card_push_enabled=True,
                        highlight_push_enabled=True, meme_push_enabled_global=True, map_end_push_enabled=True)
        self.a, self.b = "100000001", "100000002"
        p._optin_groups = {gid:dict(umo="snowluma:GroupMessage:"+gid, enabled=True) for gid in (self.a,self.b)}
        p._meme_optin_groups = copy.deepcopy(p._optin_groups)
        p._daily_top_groups = copy.deepcopy(p._optin_groups)
        p._group_modes, p._card_optout, p._result_overrides = {}, {}, {}
        p._group_modes_path = p._data_dir / "group_modes.json"
        p._watch_card_path = p._data_dir / "watch.json"
        p._watch_cards_sent = {}
        p._watch_card_lock = asyncio.Lock()
        p._unloaded = False
        p._migrate_optin_stores_if_needed = Mock()
        p._render_series_card = AsyncMock(return_value=None)
        p.context = NS(send_message=AsyncMock(return_value=True))
        p._telemetry = Mock()
        p._quiet_mode = NS(is_quiet=Mock(return_value=False))
        self.match = NS(match_id="dual:99", source="dual", status="live", stale=False, raw={"mode":"dual"},
                        team1="A", team2="B")
        p._monitor = NS(active=True, external_match_id=self.match.match_id)
        p._score = NS(bound=self.match)
        p._push = PushQueue(p._push_send, min_gap_sec=0)
        self.addAsyncCleanup(p._push.aclose)

    async def test_modes_preserve_subscriptions_and_follow(self):
        p, a, b = self.p, self.a, self.b
        original = copy.deepcopy((p._optin_groups, p._meme_optin_groups, p._daily_top_groups))
        p._set_group_mode(a, "high")
        self.assertEqual(p._load_group_modes(), {a:"high"})
        self.assertEqual([r["result_effective"] for r in build_group_table(p)], ["map", "series"])
        self.assertEqual([g for g,_ in p._meme_targets()], [a])
        self.assertEqual([g for g,_ in p._enabled_daily_top_optins()], [a])
        await p._send_live_notify("highlight", kind="highlight")
        p.context.send_message.assert_awaited_once()
        self.assertTrue(p.context.send_message.await_args.args[0].endswith(a))
        p._set_group_mode(a, "inherit")
        self.assertEqual(p._load_group_modes(), {})
        self.assertEqual(resolve_frequency(p, a), "series")
        p.config.update(global_push_mode="high", result_frequency="follow")
        p._set_group_mode(b, "low")
        self.assertEqual([g for g,_ in p._meme_targets()], [a])
        self.assertEqual([r["mode_effective"] for r in build_group_table(p)], ["high", "low"])
        self.assertEqual(original,(p._optin_groups, p._meme_optin_groups, p._daily_top_groups))
        self.assertEqual(await p._push_watch_card(self.match),1)
        self.assertEqual(await p._push_watch_card(self.match),0)
        p._result_overrides[a] = "off"
        self.assertEqual(resolve_frequency(p,a), "off")

    async def test_retry_only_failed_watch_and_concurrent_calls(self):
        p = self.p
        p.config["global_push_mode"] = "high"
        p.context.send_message.side_effect = [False, True, True]
        self.assertEqual(await p._push_watch_card(self.match),1)
        self.assertEqual(p._delivery_log[self.a]["status"],"failed")
        self.assertEqual(p._delivery_log[self.b]["status"],"sent")
        self.assertEqual(sum(await asyncio.gather(*(p._push_watch_card(self.match) for _ in range(3)))), 1)
        self.assertEqual(p.context.send_message.await_count,3)
        self.assertEqual(len(p._watch_cards_sent),2)
        self.assertEqual(p._watch_cards_sent,p._load_watch_cards())

    async def test_queued_watch_respects_subsequent_mode_change(self):
        p = self.p
        p._set_group_mode(self.a, "high")
        umo = p._optin_groups[self.a]["umo"]
        group = p._push._g(umo)
        group.inflight = 10
        self.assertEqual(await p._push_watch_card(self.match),1)
        self.assertEqual(await p._push_watch_card(self.match),0)
        self.assertEqual(p._push.pending(umo),1)
        self.assertEqual(p._delivery_log[self.a]["status"],"queued")
        p._set_group_mode(self.a,"low")
        group.inflight = 0
        await asyncio.wait_for(group.task,1)
        self.assertFalse(p._watch_cards_sent)
        self.assertEqual(p._delivery_log[self.a]["status"],"skipped")
        p.context.send_message.assert_not_awaited()

    async def test_wait_reason_and_watch_guards(self):
        p = self.p
        p.config["global_push_mode"]="high"
        p._monitor.active = False
        p._selection_wait = "当前没有符合自动选场条件的 S / S+ 赛事"
        self.assertIn("6657 换",score_state(p)["text"])
        self.assertEqual(await p._push_watch_card(self.match),0)
        p._monitor.active = True
        self.match.raw["mode"] = "pending"
        self.assertEqual(await p._push_watch_card(self.match),0)
        self.match.raw["mode"] = "dual"
        p._quiet_mode.is_quiet.return_value = True
        self.assertEqual(await p._push_watch_card(self.match),0)
        p._quiet_mode.is_quiet.return_value = False
        p.config["watch_card_push_enabled"] = False
        self.assertEqual(await p._push_watch_card(self.match),0)
        p.context.send_message.assert_not_awaited()
