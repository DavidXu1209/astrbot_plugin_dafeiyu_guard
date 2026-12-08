"""大肥鱼守护：智谱余额用完时，让她私聊提醒主人一声（12 小时内最多一次）。"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, MessageChain, filter
from astrbot.api.star import Context, Star, StarTools

from .guard_core import State, is_balance_error

PLUGIN = "astrbot_plugin_dafeiyu_guard"
DEFAULT_MSG = ("跟你说个事……我那个聪明的脑子没饭吃了（智谱账户余额用完了），"
               "现在先用备用的陪你聊，可能会有点笨笨的。你有空去智谱开放平台充一下值嘛～")


class _BalanceWatch(logging.Handler):
    def __init__(self, on_hit) -> None:
        super().__init__(level=logging.WARNING)
        self.on_hit = on_hit
        self._busy = False

    def emit(self, record: logging.LogRecord) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            if is_balance_error(record.getMessage()):
                self.on_hit()
        except Exception:
            pass
        finally:
            self._busy = False


class DafeiyuGuard(Star):
    def __init__(self, context: Context, config: dict | None = None) -> None:
        super().__init__(context)
        self.config = config or {}
        self.state = State(Path(StarTools.get_data_dir(PLUGIN)))
        self._handler: _BalanceWatch | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._pending: asyncio.Task | None = None

    @property
    def owner(self) -> str:
        return str(self.config.get("owner_qq", "") or "").strip()

    def owner_umo(self) -> str:
        return f"{self.config.get('adapter_id', 'dafeiyu_qq')}:FriendMessage:{self.owner}"

    async def initialize(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._handler = _BalanceWatch(self._on_hit)
        logging.getLogger("astrbot").addHandler(self._handler)

    async def terminate(self) -> None:
        if self._handler:
            logging.getLogger("astrbot").removeHandler(self._handler)
            self._handler = None

    def _on_hit(self) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        loop.call_soon_threadsafe(self._schedule)

    def _schedule(self) -> None:
        if self._pending and not self._pending.done():
            return
        self._pending = asyncio.ensure_future(self.balance_alert())

    async def balance_alert(self, force: bool = False, delay: float | None = None) -> bool:
        if not self.config.get("balance_alert_enabled", True) or not self.owner:
            return False
        hours = float(self.config.get("cooldown_hours", 12))
        if not force and not self.state.should_alert(cooldown_hours=hours):
            return False
        if not force:
            self.state.mark_alert()
        await asyncio.sleep(float(self.config.get("delay_seconds", 20)) if delay is None else delay)
        text = str(self.config.get("balance_message") or DEFAULT_MSG)
        try:
            await self.context.send_message(self.owner_umo(), MessageChain().message(text))
            return True
        except Exception as exc:
            logger.warning(f"[守护] 余额提醒发送失败: {type(exc).__name__}")
            return False

    @filter.command("守护")
    async def guard_cmd(self, event: AstrMessageEvent, arg: str = ""):
        if str(event.get_sender_id()) != self.owner:
            return
        event.stop_event()
        if arg.strip() == "测试":
            await self.balance_alert(force=True, delay=0)
            yield event.plain_result("（已发送一条余额提醒测试）")
            return
        d = self.state.load()
        yield event.plain_result(f"守护插件在运行。余额提醒已发过 {d.get('alerts', 0)} 次。")
