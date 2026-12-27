from future import annotations

import asyncio

from services import jobs


async def validate(sids: list[int]) -> list[int]:
    """Ø³Ø´Ù†â€ŒÙ‡Ø§ÛŒ Ù„ÛŒÙ…ÛŒØª/Ù…Ø±Ø¯Ù‡ Ø±Ø§ Ø­Ø°Ù Ù…ÛŒâ€ŒÚ©Ù†Ø¯."""
    async def check(sid: int) -> int | None:
        try:
            async with jobs.pool.acquire(sid) as client:
                me = await client.get_me()
                if me is None:
                    await jobs.db.mark_health(sid, "dead")
                    return None
                if getattr(me, "restricted", False):
                    await jobs.db.mark_health(sid, "limited")
                    return None
                await jobs.db.mark_health(sid, "ok")
                return sid
        except Exception:
            await jobs.db.mark_health(sid, "dead")
            return None

    out = await asyncio.gather(*(check(s) for s in sids))
    return [s for s in out if s]
