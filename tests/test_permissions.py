from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock


def message(role="member", bot=False, gid="100000001"):
    raw = dict(group_id=int(gid), sender=dict(user_id=123456, role=role))
    return NS(get_group_id=lambda: gid, get_sender_id=lambda: "123456",
              unified_msg_origin="snowluma:GroupMessage:"+gid,
              is_admin=lambda: bot, message_obj=NS(raw_message=raw))


class Permissions(IsolatedAsyncioTestCase):
    def setUp(self):
        from main import SB6657BarragePlugin as Plugin
        self.p = Plugin.__new__(Plugin)
        self.p._unloaded = False
        self.p.config = {}
        self.p._group_modes = {}
        self.p._cmd_switch = AsyncMock(return_value="ok")
        self.p._cmd_tonight_clear = Mock(return_value="ok")
        self.p._cmd_monitor_off = Mock(return_value="ok")
        self.p._cmd_quiet = Mock(return_value="ok")
        self.p._cmd_live_list = AsyncMock(return_value="list")

    async def test_global_controls(self):
        p = self.p
        for role in ["member","admin","owner"]:
            event = message(role)
            for cmd in ["监控开","监控停","换 队名","换播","确认 1","在播设 G2","今晚播 清",
                        "自动匹配","没看比赛","加外号 A B","诊断","第二场"]:
                with self.subTest(cmd=cmd, role=role):
                    self.assertEqual(await p._dispatch(event,cmd,{}),p._GLOBAL_DENIED)
            for action in ["confirm","clear","switch_text"]:
                self.assertEqual(await p._dispatch_onair_action(event,action,"1"),p._GLOBAL_DENIED)
        p._cmd_switch.assert_not_awaited()
        p._cmd_monitor_off.assert_not_called()
        p._cmd_tonight_clear.assert_not_called()
        for cmd in ["监控停","换 G2","清钉"]:
            self.assertEqual(await p._dispatch(message(bot=True),cmd,{}),"ok")

    async def test_group_roles_and_identity(self):
        p = self.p
        for cmd in ["推梗 开","推梗 关","推梗 赛事 1","开播提醒 开","开播提醒 关","模式 跟随全局",
                    "关注 G2","取关 G2","静音 30","取消勿扰"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(await p._dispatch(message(),cmd,{}),p._GROUP_DENIED)
        for field in ["user_id","role"]:
            event = message("admin")
            del event.message_obj.raw_message["sender"][field]
            self.assertEqual(await p._dispatch(event,"静音 30",{}),p._GROUP_DENIED)
        event = message("owner")
        event.message_obj.raw_message["group_id"] = 100000002
        self.assertEqual(await p._dispatch(event,"静音 30",{}),p._GROUP_DENIED)
        event.unified_msg_origin = "snowluma:GroupMessage:100000002"
        self.assertIsNone(await p._dispatch(event,"静音 30",{}))
        p._cmd_quiet.assert_not_called()
        for event in [message("admin"),message("owner"),message(bot=True)]:
            self.assertEqual(await p._dispatch(event,"静音 30",{}),"ok")

    async def test_reads_and_votes_stay_available(self):
        p = self.p
        p._match_card_reply = AsyncMock(return_value="card")
        p._cmd_predict = AsyncMock(return_value="vote")
        for cmd, expected in [("换","list"),("直播列表","list"),("赛况","card"),("竞猜 1","vote")]:
            self.assertEqual(await p._dispatch(message(),cmd,{}),expected)
        self.assertIn("跟随全局", await p._dispatch(message(),"模式",{}))
        p._cmd_live_list.assert_awaited_with(interactive=False)
