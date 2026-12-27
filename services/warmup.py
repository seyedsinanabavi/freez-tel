from future import annotations

import asyncio
import random

from telethon import functions

from config import load_config
from services import jobs

cfg = load_config()

OPENERS = ["Ø³Ù„Ø§Ù…", "Ú†Ø·ÙˆØ±ÛŒØŸ", "Ø³Ù„Ø§Ù… Ø®ÙˆØ¨ÛŒ", "Ù‡ÛŒ"]
REPLIES = ["Ø³Ù„Ø§Ù…", "Ù…Ù…Ù†ÙˆÙ† ØªÙˆ Ú†Ø·ÙˆØ±ÛŒ", "Ø®ÙˆØ¨Ù… Ù…Ø±Ø³ÛŒ", "Ø³Ù„Ø§Ù… Ø¹Ø²ÛŒØ²"]


async def _profile(client) -> None:
    try:
        await client(functions.account.UpdateProfileRequest(
            first_name=random.choice(["Ali", "Reza", "Sara", "Nima", "Hasti"]),
            bio=random.choice(["", "Ø¹Ù„Ø§Ù‚Ù‡â€ŒÙ…Ù†Ø¯ Ø¨Ù‡ ØªÚ©Ù†ÙˆÙ„ÙˆÚ˜ÛŒ", "Ø§ÛŒÙ†Ø¬Ø§Ù… Ø¨Ø±Ø§ÛŒ Ú†Øª"]),
        ))
    except Exception:
        pass


async def _join(client) -> None:
    for group in cfg.warm_groups:
        try:
            await client(functions.channels.JoinChannelRequest(group))
            await asyncio.sleep(random.uniform(20, 60))
        except Exception:
            continue


async def warm_one(sid: int, partners: list[int]) -> bool:
    """Ø³Ø´Ù† Ø±Ø§ Ø¨Ø§ Ú†Øª Ø¯ÙˆØ·Ø±ÙÙ‡ Ùˆ Ø¬ÙˆÛŒÙ† Ú¯Ø±ÙˆÙ‡ Ú¯Ø±Ù… Ù…ÛŒâ€ŒÚ©Ù†Ø¯."""
    try:
        await _join(sid)
        await _profile(sid)
        for pid in partners:
            async with jobs.sem:
                try:
                    async with jobs.pool.acquire(sid) as a:
                        me = await a.get_me()
                        await a.send_message(pid, random.choice(OPENERS))
                    await asyncio.sleep(random.uniform(30, 120))
                    async with jobs.pool.acquire(pid) as b:
                        await b.send_message(me.id, random.choice(REPLIES))
                except Exception:
                    continue
        await jobs.db.mark_trust(sid, "warm")
        return True
    except Exception:
        return False


async def run_warmup(sids: list[int], user_id: int) -> None:
    await jobs.notify(user_id, f"Ú¯Ø±Ù…â€ŒÚ©Ø±Ø¯Ù† {len(sids)} Ø³Ø´Ù† Ø´Ø±ÙˆØ¹ Ø´Ø¯.")
    ok = 0
    for i, sid in enumerate(sids):
        partners = [s for s in sids if s != sid][:3]
        if await warm_one(sid, partners):
            ok += 1
        if i % 5 == 4:
            await jobs.notify(user_id, f"{i + 1}/{len(sids)} â€” Ù…ÙˆÙÙ‚: {ok}")
            await asyncio.sleep(random.uniform(120, 300))
    await jobs.notify(user_id, f"Ú¯Ø±Ù…â€ŒÚ©Ø±Ø¯Ù† ØªÙ…Ø§Ù… Ø´Ø¯. Ù…ÙˆÙÙ‚: {ok}")
