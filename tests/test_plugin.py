"""Plugin-level checks; need the AstrBot runtime (run with PYTHONPATH=<core>)."""
import asyncio, importlib, logging, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
try:
    import astrbot.api  # noqa: F401
    HAVE = True
except Exception:
    HAVE = False
    if os.environ.get("REQUIRE_ASTRBOT"):
        raise

ERR = ("Chat Model dafeiyu_paid/glm-5.3-flashx request error: Error code: 429 - "
       "{'error': {'code': '1113', 'message': '余额不足或无可用资源包,请充值。'}}")


@unittest.skipUnless(HAVE, "needs AstrBot")
class PluginFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        sys.path.insert(0, str(ROOT.parent))
        from astrbot.api.star import StarTools
        self.patch = mock.patch.object(StarTools, "get_data_dir", return_value=Path(self.tmp.name))
        self.patch.start()
        self.mod = importlib.import_module(f"{ROOT.name}.main")
        self.sent = []
        sent = self.sent

        class Ctx:
            async def send_message(_, umo, chain):
                sent.append((umo, chain))
                return True
        self.ctx = Ctx()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def make(self, **cfg):
        base = {"owner_qq": "10001", "adapter_id": "dafeiyu_qq", "delay_seconds": 0}
        base.update(cfg)
        return self.mod.DafeiyuGuard(self.ctx, base)

    def test_log_line_triggers_one_alert(self):
        async def run():
            p = self.make()
            await p.initialize()
            try:
                log = logging.getLogger("astrbot")
                log.warning(ERR)
                await asyncio.sleep(0.2)
                log.warning(ERR)
                log.warning("unrelated warning")
                await asyncio.sleep(0.2)
            finally:
                await p.terminate()
        asyncio.run(run())
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.sent[0][0], "dafeiyu_qq:FriendMessage:10001")

    def test_handler_removed_on_terminate(self):
        async def run():
            p = self.make()
            await p.initialize()
            await p.terminate()
            logging.getLogger("astrbot").warning(ERR)
            await asyncio.sleep(0.1)
        asyncio.run(run())
        self.assertEqual(self.sent, [])

    def test_no_owner_no_message(self):
        async def run():
            p = self.make(owner_qq="")
            return await p.balance_alert(delay=0)
        self.assertFalse(asyncio.run(run()))
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
