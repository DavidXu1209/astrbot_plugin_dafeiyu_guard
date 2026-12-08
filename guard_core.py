"""Pure logic for the guard plugin (no AstrBot imports)."""
from __future__ import annotations

import json
import time
from pathlib import Path

BALANCE_MARKERS = ("余额不足", "无可用资源包", "insufficient balance", "insufficient_quota")


def is_balance_error(text: str) -> bool:
    """True for a provider error saying the account has no money left (Zhipu code 1113 etc.)."""
    if not text:
        return False
    t = str(text)
    if any(m in t for m in BALANCE_MARKERS):
        return True
    return "1113" in t and ("429" in t or "Error code" in t)


class State:
    def __init__(self, root: Path) -> None:
        self.path = Path(root) / "state.json"

    def load(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def should_alert(self, now: float | None = None, cooldown_hours: float = 12) -> bool:
        now = time.time() if now is None else now
        last = float(self.load().get("last_balance_alert", 0) or 0)
        return now - last >= cooldown_hours * 3600

    def mark_alert(self, now: float | None = None) -> None:
        d = self.load()
        d["last_balance_alert"] = time.time() if now is None else now
        d["alerts"] = int(d.get("alerts", 0)) + 1
        self.save(d)
