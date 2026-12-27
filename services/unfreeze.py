from future import annotations

import asyncio
import random

from config import load_config
from services import frozen, jobs, spambot

cfg = load_config()

TEXTS = [
    "Ø³Ù„Ø§Ù…ØŒ Ø§Ú©Ø§Ù†ØªÙ… ÙØ±ÛŒØ² Ø´Ø¯Ù‡. Ø±Ø¨Ø§Øª Ù†ÛŒØ³ØªÙ…ØŒ ÙÙ‚Ø· Ø¨Ø§ Ø¯ÙˆØ³ØªØ§Ù† Ùˆ Ù‡Ù…Ú©Ø§Ø±Ø§Ù† Ú†Øª Ù…ÛŒâ€ŒÚ©Ù†Ù….",
    "Ø§Ú©Ø§Ù†ØªÙ… Ù…Ø­Ø¯ÙˆØ¯ Ø´Ø¯Ù‡ØŒ Ù„Ø·ÙØ§Ù‹ Ø¨Ø±Ø±Ø³ÛŒ Ú©Ù†ÛŒØ¯. Ú©Ø§Ø±Ø¨Ø±Ø¯ Ø¹Ø§Ø¯ÛŒ Ø¯Ø§Ø±Ù… Ùˆ Ø±ÙˆØ²ÛŒ Ú†Ù†Ø¯ Ù¾ÛŒØ§Ù… Ù…ÛŒâ€ŒÙØ±Ø³ØªÙ….",
    "Ø³Ù„Ø§Ù…ØŒ ÙØ±ÛŒØ² Ø´Ø¯Ù…. Ø§Ú©Ø§Ù†Øª Ø´Ø®ØµÛŒ Ø§Ø³Øª Ùˆ ØªØ¨Ù„ÛŒØº Ø®Ø§ØµÛŒ Ù†Ù…ÛŒâ€ŒÚ©Ù†Ù…ØŒ Ù…Ù…Ù†ÙˆÙ† Ù…ÛŒâ€ŒØ´ÙˆÙ… Ø±ÙØ¹ Ú©Ù†ÛŒØ¯.",
]


async def _owner(target: dict) -> int | None:
    for row in await jobs.db.list_sessions(1000):
        if target["kind"] == "username" and row["label"] == target["value"]:
            return row["id"]
        if target["kind"] == "id" and row["phone"] and row["phone"].endswith(target["value"][-7:]):
            return row["id"]
    return None


async def run_unfreeze(tid: int, user_id: int, price: int) -> None:
    target = await jobs.db.get_target(tid)
    owner = await _owner(target)

    if not owner:
        await jobs.notify(
            user_id,
            "Ø³Ø´Ù† Ø®ÙˆØ¯ Ù‡Ø¯Ù Ù„Ø§Ø²Ù… Ø§Ø³Øª. Ø§Ú©Ø§Ù†Øª Ø±Ø§ Ø¨Ø§ Ø¨Ø±Ú†Ø³Ø¨ Ø¨Ø±Ø§Ø¨Ø± ÛŒÙˆØ²Ø±Ù†ÛŒÙ…Ø´ Ø«Ø¨Øª Ú©Ù†.",
        )
        if price:
            await jobs.db.add_credits(user_id, price)
        return

    for attempt in range(1, cfg.unfreeze_appeals + 1):
        try:
            async with jobs.pool.acquire(owner) as client:
                ok, info = await spambot.appeal(client, random.choice(TEXTS))
        except Exception as e:
            ok, info = False, str(e)[:200]

        await jobs.notify(user_id, f"Ø§Ù¾ÛŒÙ„ {attempt}: {info[:120]}")
        await asyncio.sleep(90)

        flags = await frozen.read_flags(target, owner, owner)
        if not frozen.is_frozen(flags):
            await jobs.db.update_target(tid, "unfrozen")
            await jobs.notify(user_id, f"âœ… <b>{target['value']}</b> Ø¢Ø²Ø§Ø¯ Ø´Ø¯.")
            return

        await asyncio.sleep(random.uniform(600, 1800))

    await jobs.db.update_target(tid, "failed")
    if price:
        await jobs.db.add_credits(user_id, price)
    await jobs.notify(user_id, "Ø§Ù¾ÛŒÙ„â€ŒÙ‡Ø§ Ø¬ÙˆØ§Ø¨ Ù†Ø¯Ø§Ø¯. Ú†Ù†Ø¯ Ø³Ø§Ø¹Øª Ø¨Ø¹Ø¯ Ø¯ÙˆØ¨Ø§Ø±Ù‡ Ø¨Ø²Ù†.")
