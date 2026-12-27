from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    bot_token: str
    admins: frozenset[int]
    db_path: str
    freeze_price: int
    monthly_ban_quota: int
    reports_min: int
    reports_max: int
    concurrency: int
    round_gap: int
    max_cycles: int
    assurance_interval: int
    max_refreeze: int
    warm_groups: tuple[str, ...]
    warm_min_age_hours: int
    unfreeze_appeals: int


def load_config() -> Config:
    return Config(
        bot_token=os.environ["BOT_TOKEN"],
        admins=frozenset(
            int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x
        ),
        db_path=os.getenv("DB_PATH", "freezer.db"),
        freeze_price=int(os.getenv("FREEZE_PRICE", "1")),
        monthly_ban_quota=int(os.getenv("MONTHLY_BAN_QUOTA", "3")),
        reports_min=int(os.getenv("REPORTS_PER_ROUND_MIN", "25")),
        reports_max=int(os.getenv("REPORTS_PER_ROUND_MAX", "40")),
        concurrency=int(os.getenv("BURST_CONCURRENCY", "12")),
        round_gap=int(os.getenv("ROUND_GAP", "1200")),
        max_cycles=int(os.getenv("MAX_CYCLES", "3")),
        assurance_interval=int(os.getenv("ASSURANCE_INTERVAL", "600")),
        max_refreeze=int(os.getenv("MAX_REFREEZE", "5")),
        warm_groups=tuple(
            g.strip() for g in os.getenv("WARM_GROUPS", "").split(",") if g.strip()
        ),
        warm_min_age_hours=int(os.getenv("WARM_MIN_AGE_HOURS", "48")),
        unfreeze_appeals=int(os.getenv("UNFREEZE_APPEALS", "4")),
    )
