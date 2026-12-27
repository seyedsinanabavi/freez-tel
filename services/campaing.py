"""Ø§Ø¬Ø±Ø§ÛŒ Ú©Ù…Ù¾ÛŒÙ† ÙØ±ÛŒØ²: Ø±Ú¯Ø¨Ø§Ø± Ø±ÛŒÙ¾ÙˆØ±ØªØŒ ØªØ£ÛŒÛŒØ¯ ÙˆØ¶Ø¹ÛŒØªØŒ Ù†Ú¯Ù‡Ø¨Ø§Ù† Ø¨Ø±Ù."""
from __future__ import annotations

import asyncio
import logging
import random

from telethon.errors import FloodWaitError, PeerFloodError

from config import load_config
from services import frozen, jobs, preflight, spambot

log = logging.getLogger(__name__)

cfg = load_config()

FROZEN = "frozen"
CLEAN = "clean"
RESTRICTED = "restricted"
UNKNOWN = "unknown"
FAILED = "failed"


def _jitter() -> tuple[float, float]:
    return getattr(cfg, "report_jitter", (3.0, 9.0))


async def _owner(target: dict) -> int | None:
    """Ø³Ø´Ù† Ù…Ø§Ù„Ú© Ù‡Ø¯Ù (Ø¨Ø±Ø§ÛŒ Ø¨Ø±Ø±Ø³ÛŒ Ù¾Ø±ÙˆÙØ§ÛŒÙ„ Ø§Ø² Ø¯ÛŒØ¯ Ø®ÙˆØ¯Ø´) â€” Ø­Ø¯Ø§Ú©Ø«Ø± ÛŒÚ© Ø¨Ø§Ø± Ø¯Ø± Ú©Ù…Ù¾ÛŒÙ†."""
    rows = await jobs.db.list_sessions(1000)
    kind = target.get("kind")
    value = (target.get("value") or "").strip()

    if kind == "username":
        needle = value.lstrip("@").lower()
        for row in rows:
            if (row["label"] or "").lstrip("@").lower() == needle:
                return row["id"]
        return None

    digits = "".join(ch for ch in value if ch.isdigit())
    if not digits:
        return None
    tail = digits[-7:]
    for row in rows:
        phone = "".join(ch for ch in (row["phone"] or "") if ch.isdigit())
        if phone and (phone == digits or phone.endswith(tail)):
            return row["id"]
    return None


async def _report(target: dict, sid: int) -> bool:
    ok = False
    info: str | None = None
    raw = target.get("value") or ""

    try:
        async with jobs.sem:
            async with jobs.pool.acquire(sid) as client:
                entity = await client.get_entity(
                    int(raw) if target.get("kind") == "id" else raw
                )
                history = []
                try:
                    history = await client.get_messages(entity, limit=1)
                except Exception as exc:
                    log.debug("history %s: %s", sid, exc)

                if history and random.random() < 0.35:
                    ok, info = await spambot.report_forward(client, entity, history[0].id)
                else:
                    ok, info = await spambot.report_dm(client, entity)
    except PeerFloodError:
        await jobs.db.mark_health(sid, "limited")
        info = "peerflood"
    except FloodWaitError as exc:
        await jobs.db.mark_health(sid, "limited")
        info = f"floodwait {exc.seconds}"
    except Exception as exc:
        log.warning("report by %s failed: %r", sid, exc)
        info = repr(exc)

    try:
        await jobs.db.add_report(
            target["id"], sid, ok, None if ok else (info or "error")[:200]
        )
        if ok:
            await jobs.db.mark_used(sid)
    except Exception as exc:
        log.warning("add_report %s/%s: %r", target["id"], sid, exc)

    await asyncio.sleep(random.uniform(*_jitter()))
    return ok


async def _verify(target: dict, owner: int | None, exclude: int | None = None) -> str:
    checker = await jobs.db.pick_healthy(1, exclude)
    if not checker:
        return UNKNOWN
    try:
        flags = await frozen.read_flags(target, checker[0]["id"], owner)
    except Exception as exc:
        log.warning("verify %s failed: %r", target["id"], exc)
        return UNKNOWN
    if frozen.is_frozen(flags):
        return FROZEN
    if flags.get("restricted"):
        return RESTRICTED
    return CLEAN


async def _burst(
    target: dict, cid: int, count: int, owner: int | None
) -> tuple[int, str]:
    count = max(1, min(count, getattr(cfg, "reports_max", count)))
    rows = await jobs.db.pick_healthy(count, cid)
    if not rows:
        return 0, UNKNOWN

    ids = await preflight.validate([r["id"] for r in rows])
    if not ids:
        return 0, UNKNOWN

    results = await asyncio.gather(
        *(_report(target, s) for s in ids), return_exceptions=True
    )
    hits = sum(1 for r in results if r is True)

    tier = await _verify(target, owner, ids[0])
    await jobs.db.bump_campaign(cid, hits, tier, 0)
    await jobs.notify(target["requested_by"], f"Ø±Ú¯Ø¨Ø§Ø± {hits}/{len(ids)} â€” ÙˆØ¶Ø¹ÛŒØª: {tier}")
    return hits, tier


async def _assure(
    target: dict, cid: int, owner: int | None, stop: asyncio.Event
) -> None:
    """Ù†Ú¯Ù‡Ø¨Ø§Ù† Ø¨Ø±Ù: ØªØ§ max_refreeze Ø¨Ø§Ø± ÙˆØ¶Ø¹ÛŒØª Ø±Ø§ Ù…ÛŒÙ¾Ø§ÛŒØ¯ Ùˆ Ø§Ú¯Ø± Ø¨Ø±Ù Ù¾Ø§Ú© Ø´Ø¯ Ø±Ú¯Ø¨Ø§Ø± Ø¬Ø¨Ø±Ø§Ù†ÛŒ Ù…ÛŒØ²Ù†Ø¯."""
    for _ in range(cfg.max_refreeze):
        try:
            await asyncio.wait_for(stop.wait(), timeout=cfg.assurance_interval)
            return
        except asyncio.TimeoutError:
            pass

        checker = await jobs.db.pick_healthy(1)
        if not checker:
            continue
        try:
            flags = await frozen.read_flags(target, checker[0]["id"], owner)
        except Exception as exc:
            log.warning("assure %s failed: %r", target["id"], exc)
            continue
        if frozen.is_frozen(flags):
            continue

        await jobs.notify(target["requested_by"], "Ø¨Ø±Ù Ù¾Ø§Ú© Ø´Ø¯ â€” Ø±Ú¯Ø¨Ø§Ø± Ø¬Ø¨Ø±Ø§Ù†ÛŒ.")
        await _burst(target, cid, cfg.reports_min + 5, owner)


async def run_campaign(
    tid: int, user_id: int, price: int, stop: asyncio.Event | None = None
) -> str:
    if await jobs.db.month_frozen() >= cfg.monthly_ban_quota:
        await jobs.notify(user_id, "Ø³Ù‡Ù…ÛŒÙ‡ Ù…Ø§Ù‡ Ù¾Ø± Ø§Ø³Øª.")
        if price:
            await jobs.db.add_credits(user_id, price)
        return "quota"

    target = await jobs.db.get_target(tid)
    if target.get("status") == FROZEN:
        return FROZEN

    cid = await jobs.db.create_campaign(tid)
    owner = await _owner(target)
    stop = stop or asyncio.Event()
    final = FAILED

    try:
        for _ in range(cfg.max_cycles):
            count = random.randint(cfg.reports_min, cfg.reports_max)
            hits, tier = await _burst(target, cid, count, owner)

            if tier == FROZEN:
                final = FROZEN
                break
            if tier == RESTRICTED:
                log.info("target %s restricted after %s hits", tid, hits)
            if hits == 0:
                log.info("target %s: zero hits this round", tid)

            await asyncio.sleep(cfg.round_gap)
    except Exception:
        log.exception("campaign %s crashed", cid)
    finally:
        if final == FROZEN:
            await jobs.db.update_target(tid, FROZEN)
            await jobs.db.finish_campaign(cid, FROZEN)
            await jobs.notify(
                user_id, f"â„ï¸ <b>{target['value']}</b> ÙØ±ÛŒØ² Ø´Ø¯. Ù†Ú¯Ù‡Ø¨Ø§Ù† Ø¨Ø±Ù Ø±ÙˆØ´Ù† Ø§Ø³Øª."
            )
            await _assure(target, cid, owner, stop)
        else:
            await jobs.db.update_target(tid, FAILED)
            await jobs.db.finish_campaign(cid, FAILED)
            if price:
                await jobs.db.add_credits(user_id, price)
            await jobs.notify(user_id, f"âŒ <b>{target['value']}</b> ÙØ±ÛŒØ² Ù†Ø´Ø¯.")

    return final
