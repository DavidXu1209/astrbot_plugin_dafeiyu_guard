import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from guard_core import State, is_balance_error


class Core(unittest.TestCase):
    def test_detects_zhipu_balance(self):
        s = ("Chat Model dafeiyu_paid/glm-5.3-flashx request error: Error code: 429 - "
             "{'error': {'code': '1113', 'message': '余额不足或无可用资源包,请充值。'}}")
        self.assertTrue(is_balance_error(s))
        self.assertTrue(is_balance_error("Error code: 429 - {'error': {'code': '1113'}}"))

    def test_ignores_other_errors(self):
        for s in ["[diary] provider dafeiyu_paid/glm-5.3-flashx failed: RateLimitError",
                  "Error code: 429 - {'error': {'code': '1302', 'message': '并发数过高'}}",
                  "qzone auto bind attempt 1/3 failed", "", None, "端口 11130 已占用"]:
            self.assertFalse(is_balance_error(s), s)

    def test_cooldown(self):
        T = 1_800_000_000
        with tempfile.TemporaryDirectory() as d:
            st = State(Path(d))
            self.assertTrue(st.should_alert(now=T))
            st.mark_alert(now=T)
            self.assertFalse(st.should_alert(now=T + 3600, cooldown_hours=12))
            self.assertTrue(st.should_alert(now=T + 12 * 3600, cooldown_hours=12))
            self.assertEqual(st.load()["alerts"], 1)


if __name__ == "__main__":
    unittest.main()
