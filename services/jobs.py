from future import annotations

import asyncio

from aiogram import Bot

from config import load_config
from db import DB
from services import spambot
from services.pool import SessionPool

cfg = load_config()
bot: Bot | None = None
db: DB
pool: SessionPool
sem = asyncio.Semaphore(cfg.concurrency)
tasks: dict[int, asyncio.Task] = {}


def setup(b: Bot, database: DB, p: SessionPool) -> None:
    global bot, db, pool
    bot, db, pool = b, database, p


async def notify(user_id: int, text: str) -> None:
    if bot is None:
        return
    try:
        await bot.send_message(user_id, text, parse_mode="HTML")
    except Exception:
        pass


async def run_status(tid: int, user_id: int) -> None:
    from services import frozen

    target = await db.get_target(tid)
    rows = await db.pick_healthy(1)
    if not rows:
        await notify(user_id, "Ø³Ø´Ù† Ø³Ø§Ù„Ù…ÛŒ Ù†ÛŒØ³Øª.")
        return
    flags = await frozen.read_flags(target, rows[0]["id"])
    state = "â„ï¸ ÙØ±ÛŒØ²" if frozen.is_frozen(flags) else ("Ù…Ø­Ø¯ÙˆØ¯" if flags["restricted"] else "Ø¢Ø²Ø§Ø¯")
    await notify(user_id, f"ÙˆØ¶Ø¹ÛŒØª <b>{target['value']}</b>: {state}\nØ¹Ù„Øª: {flags['reason'] or '-'}")
