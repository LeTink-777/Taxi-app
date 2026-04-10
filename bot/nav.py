"""
Shared navigation helper: shows the correct client main menu
depending on whether the client has an active order.
"""
from aiogram import Bot
from aiogram.fsm.context import FSMContext

from bot.db import queries
from bot.i18n import t
from bot.keyboards.client_kb import active_order_main_menu_kb, client_main_menu_kb
from bot.states import ClientStates
from bot.utils import get_status_active_label, send_or_edit


async def show_client_main_menu(
    bot: Bot,
    chat_id: int,
    state: FSMContext,
    tg_id: int,
    default_text: str | None = None,
) -> None:
    """
    Show client main menu.  If the user has an active order the menu is
    replaced with the active-order view; otherwise the normal menu is shown.
    `default_text` overrides the client_menu translation when there is no active order.
    """
    user = await queries.get_user(tg_id)
    lang = (user["language"] if user and user["language"] else None) or "en"

    active = await queries.get_active_order_for_client(tg_id)
    if active and active["status"] in ("pending", "accepted", "in_progress"):
        status_label = get_status_active_label(active["status"], lang)
        price_line = f"💰 {t('price', lang)}: <b>{active['price']} ₽</b>" if active["price"] else "💰 " + t("price", lang)
        text = t("main_menu_active_order", lang,
            order_id=active["id"],
            status=status_label,
            point_a=active["point_a"],
            point_b=active["point_b"],
            price_line=price_line,
        )
        await state.set_state(ClientStates.main_menu)
        await send_or_edit(bot, chat_id, state, text, active_order_main_menu_kb(active["id"], lang=lang))
    else:
        text = default_text if default_text is not None else t("client_menu", lang)
        await state.set_state(ClientStates.main_menu)
        await send_or_edit(bot, chat_id, state, text, client_main_menu_kb(lang=lang))
