from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu(admin: bool = False) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="â„ï¸ ÙØ±ÛŒØ² Ø§Ú©Ø§Ù†Øª", callback_data="freeze")
    kb.button(text="â™»ï¸ Ø±ÙØ¹ ÙØ±ÛŒØ²", callback_data="unfreeze")
    kb.button(text="ðŸ”Ž Ø§Ø³ØªØ¹Ù„Ø§Ù…", callback_data="status")
    kb.button(text="ðŸ’° Ù…ÙˆØ¬ÙˆØ¯ÛŒ", callback_data="balance")
    if admin:
        kb.button(text="âš™ï¸ Ù¾Ù†Ù„", callback_data="admin")
    kb.adjust(2, 2, 1)
    return kb.as_markup()


def admin_menu() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="âž• Ø§ÙØ²ÙˆØ¯Ù† Ø³Ø´Ù†", callback_data="a_add")
    kb.button(text="ðŸ“‹ Ø³Ø´Ù†â€ŒÙ‡Ø§", callback_data="a_list")
    kb.button(text="ðŸ”¥ Ú¯Ø±Ù…â€ŒÚ©Ø±Ø¯Ù†", callback_data="a_warm")
    kb.button(text="ðŸ©º Ù¾ÛŒØ´â€ŒÙ¾Ø±ÙˆØ§Ø²", callback_data="a_pre")
    kb.button(text="ðŸ“Š Ø¢Ù…Ø§Ø±", callback_data="a_stats")
    kb.button(text="ðŸŽ Ø´Ø§Ø±Ú˜", callback_data="a_charge")
    kb.button(text="ðŸ”™", callback_data="home")
    kb.adjust(2, 2, 2, 1)
    return kb.as_markup()


def sessions_list(rows: list[dict]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    mark = {"ok": "âœ…", "limited": "ðŸš«", "dead": "ðŸ’€", "unknown": "â”"}
    for r in rows:
        label = r["label"] or r["phone"] or str(r["id"])
        kb.button(
            text=f"{mark.get(r['health'], 'â”')} {label} [{r['trust']}]",
            callback_data=f"s:{r['id']}",
        )
    kb.button(text="ðŸ”™", callback_data="admin")
    kb.adjust(1)
    return kb.as_markup()


def session_card(sid: int, health: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if health == "ok":
        kb.button(text="â¸ ØºÛŒØ±ÙØ¹Ø§Ù„", callback_data=f"soff:{sid}")
    else:
        kb.button(text="â–¶ï¸ ÙØ¹Ø§Ù„", callback_data=f"son:{sid}")
    kb.button(text="ðŸ—‘ Ø­Ø°Ù", callback_data=f"sdel:{sid}")
    kb.button(text="ðŸ”™", callback_data="a_list")
    kb.adjust(2, 1)
    return kb.as_markup()


def confirm(action: str, tid: int, price: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text=f"âœ… ØªØ§ÛŒÛŒØ¯ ({price} Ú©Ø±Ø¯ÛŒØª)", callback_data=f"go:{action}:{tid}")
    kb.button(text="âœ–ï¸ Ù„ØºÙˆ", callback_data="home")
    kb.adjust(1)
    return kb.as_markup()
