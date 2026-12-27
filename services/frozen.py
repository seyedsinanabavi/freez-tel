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
from future import annotations

import random

from telethon import functions
from telethon.errors import FloodWaitError

from services import jobs


async def read_flags(target: dict, checker_id: int, owner_id: int | None = None) -> dict:
    flags = {"restricted": False, "reason": "", "send_blocked": None, "edit_blocked": None}

    async with jobs.pool.acquire(checker_id) as client:
        entity = await client.get_entity(
            int(target["value"]) if target["kind"] == "id" else target["value"]
        )
        try:
            full = await client(functions.users.GetFullUserRequest(entity))
            user = getattr(full, "user", None)
            if user is None and getattr(full, "users", None):
                user = full.users[0]
            if user:
                flags["restricted"] = bool(getattr(user, "restricted", False))
                reasons = getattr(user, "restriction_reason", None) or []
                flags["reason"] = " | ".join(
                    f"{getattr(r, 'platform', '?')}:{getattr(r, 'text', '')}" for r in reasons
                )
        except Exception:
            pass

    if owner_id:
        async with jobs.pool.acquire(owner_id) as client:
            try:
                await client(functions.account.UpdateProfileRequest(
                    first_name=random.choice(["Ali", "Reza", "Sara", "Nima"])
                ))
                flags["edit_blocked"] = False
            except FloodWaitError:
                flags["edit_blocked"] = None
            except Exception:
                flags["edit_blocked"] = True

            try:
                me = await client.get_me()
                await client.send_message("me", ".")
                flags["send_blocked"] = False
            except Exception as e:
                flags["send_blocked"] = "flood" in str(e).lower() or "limit" in str(e).lower()

    return flags


def is_frozen(flags: dict) -> bool:
    if not flags["restricted"]:
        return False
    if flags["send_blocked"] is False or flags["edit_blocked"] is False:
        return False
    return True
