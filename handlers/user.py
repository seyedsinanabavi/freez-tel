from future import annotations

import asyncio
import re

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import keyboards as kb
from config import Config
from db import DB
from services import campaign, jobs, unfreeze

router = Router()
USERNAME_RE = re.compile(r"^@?[A-Za-z][A-Za-z0-9_]{3,31}$")


class Ask(StatesGroup):
    target = State()


def admin(uid: int, cfg: Config) -> bool:
    return uid in cfg.admins


@router.message(CommandStart())
async def start(msg: Message, db: DB, cfg: Config) -> None:
    await db.ensure_user(msg.from_user.id, msg.from_user.username)
    user = await db.get_user(msg.from_user.id)
    await msg.answer(
        f"Ø³Ù„Ø§Ù… {msg.from_user.first_name}\nÙ…ÙˆØ¬ÙˆØ¯ÛŒ: {user['credits']} Ú©Ø±Ø¯ÛŒØª\nÙ‡Ø± ÙØ±ÛŒØ² {cfg.freeze_price}",
        reply_markup=kb.main_menu(admin(msg.from_user.id, cfg)),
    )


@router.callback_query(F.data == "home")
async def home(call: CallbackQuery, cfg: Config) -> None:
    await call.message.edit_text("Ù…Ù†Ùˆ:", reply_markup=kb.main_menu(admin(call.from_user.id, cfg)))
    await call.answer()


@router.callback_query(F.data == "balance")
async def balance(call: CallbackQuery, db: DB) -> None:
    u = await db.get_user(call.from_user.id)
    await call.answer(f"Ù…ÙˆØ¬ÙˆØ¯ÛŒ: {u['credits']}", show_alert=True)


@router.callback_query(F.data.in_({"freeze", "unfreeze", "status"}))
async def ask(call: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(action=call.data)
    await state.set_state(Ask.target)
    text = {
        "freeze": "ÛŒÙˆØ²Ø±Ù†ÛŒÙ… ÛŒØ§ Ø¢ÛŒØ¯ÛŒ Ù‡Ø¯Ù:",
        "unfreeze": "ÛŒÙˆØ²Ø±Ù†ÛŒÙ… Ø§Ú©Ø§Ù†Øª ÙØ±ÛŒØ²Ø´Ø¯Ù‡:",
        "status": "ÛŒÙˆØ²Ø±Ù†ÛŒÙ… Ø¨Ø±Ø§ÛŒ Ø§Ø³ØªØ¹Ù„Ø§Ù…:",
    }[call.data]
    await call.message.edit_text(text)
    await call.answer()


@router.message(Ask.target)
async def got(msg: Message, state: FSMContext, db: DB, cfg: Config) -> None:
    raw = msg.text.strip()
    if raw.lstrip("-").isdigit():
        value, kind = raw, "id"
    elif USERNAME_RE.match(raw):
        value, kind = raw.lstrip("@"), "username"
    else:
        await msg.answer("ÙØ±Ù…Øª Ø¯Ø±Ø³Øª Ù†ÛŒØ³Øª.")
        return

    action = (await state.get_data())["action"]
    await state.clear()

    if action == "status":
        tid = await db.create_target(value, kind, msg.from_user.id)
        asyncio.create_task(jobs.run_status(tid, msg.from_user.id))
        await msg.answer("Ø¯Ø± Ø­Ø§Ù„ Ø§Ø³ØªØ¹Ù„Ø§Ù…...")
        return

    price = 0 if admin(msg.from_user.id, cfg) else cfg.freeze_price
    u = await db.get_user(msg.from_user.id)
    if u["credits"] < price:
        await msg.answer(f"Ù…ÙˆØ¬ÙˆØ¯ÛŒ Ú©Ù… Ø§Ø³Øª. Ù„Ø§Ø²Ù…: {price}")
        return

    tid = await db.create_target(value, kind, msg.from_user.id)
    await msg.answer(
        f"{'ÙØ±ÛŒØ²' if action == 'freeze' else 'Ø±ÙØ¹ ÙØ±ÛŒØ²'} <b>{value}</b>ØŸ",
        reply_markup=kb.confirm(action, tid, price),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("go:"))
async def go(call: CallbackQuery, db: DB, cfg: Config) -> None:
    _, action, tid = call.data.split(":")
    tid = int(tid)
    price = 0 if admin(call.from_user.id, cfg) else cfg.freeze_price
    if price and not await db.spend_credits(call.from_user.id, price):
        await call.answer("Ù…ÙˆØ¬ÙˆØ¯ÛŒ Ú©Ù… Ø§Ø³Øª", show_alert=True)
        return
    await call.message.edit_text("Ø¯Ø± Ø­Ø§Ù„ Ø§Ø¬Ø±Ø§...")
    await call.answer()
    runner = campaign.run_campaign if action == "freeze" else unfreeze.run_unfreeze
    asyncio.create_task(runner(tid, call.from_user.id, price))
