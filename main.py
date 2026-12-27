from future import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

from config import load_config
from db import DB
from handlers import admin, user
from services import jobs
from services.pool import SessionPool

logging.basicConfig(level=logging.INFO)


async def main() -> None:
    cfg = load_config()
    db = DB(cfg.db_path)
    await db.init()

    bot = Bot(cfg.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher()
    pool = SessionPool(db)
    jobs.setup(bot, db, pool)

    dp["db"] = db
    dp["pool"] = pool
    dp["cfg"] = cfg

    dp.include_router(admin.router)
    dp.include_router(user.router)

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await pool.close()
        await bot.session.close()


if name == "main":
    asyncio.run(main())
