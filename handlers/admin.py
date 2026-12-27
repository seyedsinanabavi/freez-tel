from future import annotations

import asyncio

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import keyboards as kb
from config import Config
from db import DB
from services import jobs, preflight, warmup

router = Router()


class Add(StatesGroup):
    label = State()
    phone = State()
    api_id = State()
    api_hash = State()
    session = State()
    proxy = State()


class Charge(StatesGroup):
    user = State()
    amount = State()


def guard(e, cfg: Config) -> bool:
    return e.from_user.id in cfg.admins


@router.message(Command("panel"))
async def panel(msg: Message, cfg: Config) -> None:
    if guard(msg, cfg):
        await msg.answer("Ù¾Ù†Ù„:", reply_markup=kb.admin_menu())


@router.callback_query(F.data == "admin")
async def admin_panel(call: CallbackQuery, cfg: Config) -> None:
    if not guard(call, cfg):
        await call.answer("Ø§Ø¯Ù…ÛŒÙ† Ù†ÛŒØ³ØªÛŒ", show_alert=True)
        return
    await call.message.edit_text("Ù¾Ù†Ù„:", reply_markup=kb.admin_menu())
    await call.answer()


@router.callback_query(F.data == "a_stats")
async def stats(call: CallbackQuery, db: DB, cfg: Config) -> None:
    if not guard(call, cfg):
        return
    s = await db.stats()
    pool = await db.pool_size()
    await call.message.edit_text(
        f"Ú©Ø§Ø±Ø¨Ø±: {s['users']}\nØ³Ø§Ù„Ù…: {s['sessions']}\n"
        f"Ù„ÛŒÙ…ÛŒØª: {pool.get('limited', 0)}\nÙ…Ø±Ø¯Ù‡: {pool.get('dead', 0)}\n"
        f"ÙØ±ÛŒØ² Ù…Ø§Ù‡: {s['frozen']}\nÚ¯Ø²Ø§Ø±Ø´: {s['reports']}",
        reply_markup=kb.admin_menu(),
    )
    await call.answer()


@router.callback_query(F.data == "a_list")
async def list_sessions(call: CallbackQuery, db: DB, cfg: Config) -> None:
    if not guard(call, cfg):
        return
    rows = await db.list_sessions()
    if not rows:
        await call.answer("Ø®Ø§Ù„ÛŒ Ø§Ø³Øª", show_alert=True)
        return
    await call.message.edit_text("Ø³Ø´Ù†â€ŒÙ‡Ø§:", reply_markup=kb.sessions_list(rows))
    await call.answer()


@router.callback_query(F.data.startswith("s:"))
async def session_card(call: CallbackQuery, db: DB, cfg: Config) -> None:
    if not guard(call, cfg):
        return
    sid = int(call.data.split(":")[1])
    r = await db.get_session(sid)
    if not r:
        await call.answer("Ù†ÛŒØ³Øª", show_alert=True)
        return
    await call.message.edit_text(
        f"#{sid} {r['label'] or r['phone']}\nØ³Ù„Ø§Ù…Øª: {r['health']}\nØ§Ø¹ØªÙ…Ø§Ø¯: {r['trust']}\n"
        f"Ú¯Ø²Ø§Ø±Ø´: {r['reports_sent']}",
        reply_markup=kb.session_card(sid, r["health"]),
    )
    await call.answer()


@router.callback_query(F.data.startswith("soff:"))
async def s_off(call: CallbackQuery, db: DB, cfg: Config) -> None:
    if guard(call, cfg):
        await db.set_session_status(int(call.data.split(":")[1]), "paused")
        await list_sessions(call, db, cfg)


@router.callback_query(F.data.startswith("son:"))
async def s_on(call: CallbackQuery, db: DB, cfg: Config) -> None:
    if guard(call, cfg):
        await db.set_session_status(int(call.data.split(":")[1]), "active")
        await list_sessions(call, db, cfg)


@router.callback_query(F.data.startswith("sdel:"))
async def s_del(call: CallbackQuery, db: DB, cfg: Config) -> None:
    if guard(call, cfg):
        await db.delete_session(int(call.data.split(":")[1]))
        await list_sessions(call, db, cfg)


@router.callback_query(F.data == "a_pre")
async def preflight_run(call: CallbackQuery, db: DB, cfg: Config) -> None:
    if not guard(call, cfg):
        return
    ids = [r["id"] for r in await db.list_sessions(1000)]
    await call.message.edit_text(f"Ø¨Ø±Ø±Ø³ÛŒ {len(ids)} Ø³Ø´Ù†...")
    await call.answer()
    ok = await preflight.validate(ids)
    await call.message.edit_text(
        f"Ø³Ø§Ù„Ù…: {len(ok)} Ø§Ø² {len(ids)}", reply_markup=kb.admin_menu()
    )
@router.callback_query(F.data == "a_warm")
async def warm_start(call: CallbackQuery, db: DB, cfg: Config) -> None:
    if not guard(call, cfg):
        return
    ids = [r["id"] for r in await db.list_sessions(1000) if r["health"] == "ok"]
    await call.message.edit_text(f"Ú¯Ø±Ù…â€ŒÚ©Ø±Ø¯Ù† {len(ids)} Ø³Ø´Ù† Ø´Ø±ÙˆØ¹ Ø´Ø¯.")
    await call.answer()
    asyncio.create_task(warmup.run_warmup(ids, call.from_user.id))


@router.callback_query(F.data == "a_add")
async def add_start(call: CallbackQuery, state: FSMContext, cfg: Config) -> None:
    if not guard(call, cfg):
        return
    await state.set_state(Add.label)
    await call.message.edit_text("Ø¨Ø±Ú†Ø³Ø¨ (Ø¨Ø±Ø§ÛŒ Ù‡Ø¯Ùâ€ŒÙ‡Ø§ = ÛŒÙˆØ²Ø±Ù†ÛŒÙ…):")
    await call.answer()


@router.message(Add.label)
async def a1(msg: Message, state: FSMContext) -> None:
    await state.update_data(label=msg.text.strip())
    await state.set_state(Add.phone)
    await msg.answer("Ø´Ù…Ø§Ø±Ù‡:")


@router.message(Add.phone)
async def a2(msg: Message, state: FSMContext) -> None:
    await state.update_data(phone=msg.text.strip())
    await state.set_state(Add.api_id)
    await msg.answer("api_id:")


@router.message(Add.api_id)
async def a3(msg: Message, state: FSMContext) -> None:
    await state.update_data(api_id=int(msg.text.strip()))
    await state.set_state(Add.api_hash)
    await msg.answer("api_hash:")


@router.message(Add.api_hash)
async def a4(msg: Message, state: FSMContext) -> None:
    await state.update_data(api_hash=msg.text.strip())
    await state.set_state(Add.session)
    await msg.answer("Session String:")


@router.message(Add.session)
async def a5(msg: Message, state: FSMContext) -> None:
    await state.update_data(session=msg.text.strip())
    await state.set_state(Add.proxy)
    await msg.answer("Ù¾Ø±Ø§Ú©Ø³ÛŒ socks5://user:pass@host:port ÛŒØ§ -")


@router.message(Add.proxy)
async def a6(msg: Message, state: FSMContext, db: DB) -> None:
    d = await state.get_data()
    proxy = None if msg.text.strip() in {"-", ""} else msg.text.strip()
    sid = await db.add_session(
        d["label"], d["phone"], d["api_id"], d["api_hash"], d["session"], proxy
    )
    await state.clear()
    await msg.answer(f"#{sid} Ø«Ø¨Øª Ø´Ø¯. Ù‚Ø¨Ù„ Ø§Ø² Ø§Ø³ØªÙØ§Ø¯Ù‡ Ù¾ÛŒØ´â€ŒÙ¾Ø±ÙˆØ§Ø² Ø¨Ø²Ù†.", reply_markup=kb.admin_menu())


@router.callback_query(F.data == "a_charge")
async def ch_start(call: CallbackQuery, state: FSMContext, cfg: Config) -> None:
    if not guard(call, cfg):
        return
    await state.set_state(Charge.user)
    await call.message.edit_text("Ø¢ÛŒØ¯ÛŒ Ú©Ø§Ø±Ø¨Ø±:")
    await call.answer()


@router.message(Charge.user)
async def ch1(msg: Message, state: FSMContext) -> None:
    await state.update_data(user=int(msg.text.strip()))
    await state.set_state(Charge.amount)
    await msg.answer("Ù…Ù‚Ø¯Ø§Ø± (Ù…Ù†ÙÛŒ = Ú©Ø³Ø±):")


@router.message(Charge.amount)
async def ch2(msg: Message, state: FSMContext, db: DB) -> None:
    d = await state.get_data()
    await db.add_credits(d["user"], int(msg.text.strip()))
    await state.clear()
    await msg.answer("Ø§Ù†Ø¬Ø§Ù… Ø´Ø¯.", reply_markup=kb.admin_menu())
