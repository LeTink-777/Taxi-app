"""
In-ride messaging between client and driver.
All messaging callbacks and text handlers live here.
"""
import html
import logging

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot import bot_instance
from bot.db import queries
from bot.keyboards.client_kb import active_ride_client_kb, write_cancel_kb
from bot.keyboards.driver_kb import active_order_kb, write_cancel_driver_kb
from bot.states import ClientStates, DriverStates
from bot.i18n import t
from bot.utils import get_payment_label, safe_delete, send_or_edit

router = Router(name="messages")
logger = logging.getLogger(__name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _ulang(tg_id: int) -> str:
    user = await queries.get_user(tg_id)
    return (user["language"] if user and user["language"] else None) or "en"

async def _get_state_for(tg_id: int) -> FSMContext:
    key = StorageKey(
        bot_id=bot_instance.bot_id,
        chat_id=tg_id,
        user_id=tg_id,
    )
    return FSMContext(storage=bot_instance.storage, key=key)


def _reply_kb(order_id: int, for_role: str, lang: str = "en") -> InlineKeyboardMarkup:
    """Build the 'Reply' button sent with a notification message."""
    cb = f"client_reply_{order_id}" if for_role == "client" else f"driver_reply_{order_id}"
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="↩️ " + t("btn_reply", lang), callback_data=cb))
    return builder.as_markup()


async def _active_order_for(tg_id: int) -> tuple[int | None, str]:
    """Returns (order_id, role) for the user's current active order, or (None, '')."""
    user = await queries.get_user(tg_id)
    if not user:
        return None, ""
    if user["is_driver"]:
        driver = await queries.get_driver_by_user_id(user["id"])
        if driver:
            order = await queries.get_active_order_for_driver(driver["id"])
            if order:
                return order["id"], "driver"
    else:
        order = await queries.get_active_order_for_client(tg_id)
        if order:
            return order["id"], "client"
    return None, ""


# ═══════════════════════════════════════════════════════════════════════════════
# Driver writes to client
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("driver_write_"))
async def driver_start_write(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("driver_write_"))
    lang = await _ulang(callback.from_user.id)
    await state.update_data(msg_order_id=order_id)
    await state.set_state(DriverStates.writing_to_client)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("write_prompt_driver", lang),
        write_cancel_driver_kb(order_id, lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cancel_write_driver_"))
async def cancel_write_driver(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("cancel_write_driver_"))
    lang  = await _ulang(callback.from_user.id)
    order = await queries.get_order(order_id)
    await state.set_state(DriverStates.active_ride)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("active_order_driver", lang,
            order_id=order_id,
            client_name=t("role_passenger", lang),
            client_phone="—",
            point_a=order["point_a"] if order else "—",
            point_b=order["point_b"] if order else "—",
            payment=get_payment_label(order["payment_method"], lang) if order else "—",
        ),
        active_order_kb(
            order_id,
            point_b=order["point_b"] if order else "",
            payment_method=order["payment_method"] if order else "",
            status=order["status"] if order else "accepted",
            point_b_lat=order["point_b_lat"] if order else None,
            point_b_lon=order["point_b_lon"] if order else None,
            lang=lang,
        ),
    )
    await callback.answer()


@router.message(StateFilter(DriverStates.writing_to_client))
async def driver_send_message(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    text = (message.text or "").strip()
    if not text:
        return

    data = await state.get_data()
    order_id: int = data.get("msg_order_id", 0)
    order = await queries.get_order(order_id)
    if not order:
        return

    await queries.log_message(order_id, message.from_user.id, order["client_tg_id"], text)

    # Restore driver's active-order view
    drv_lang = await _ulang(message.from_user.id)
    await state.set_state(DriverStates.active_ride)
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("message_delivered", drv_lang),
        active_order_kb(
            order_id,
            point_b=order["point_b"],
            payment_method=order["payment_method"],
            status=order["status"],
            point_b_lat=order["point_b_lat"],
            point_b_lon=order["point_b_lon"],
            lang=drv_lang,
        ),
    )

    # Notify the client (separate notification message)
    try:
        client_user = await queries.get_user(order["client_tg_id"])
        client_lang = (client_user["language"] if client_user and client_user["language"] else None) or "en"
        await message.bot.send_message(
            chat_id=order["client_tg_id"],
            text=t("message_from_driver", client_lang, text=html.escape(text)),
            reply_markup=_reply_kb(order_id, "client", lang=client_lang),
            parse_mode="HTML",
        )
    except Exception as exc:
        logger.warning("Failed to send message to client: %s", exc)


# ═══════════════════════════════════════════════════════════════════════════════
# Client writes to driver
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("client_write_"))
async def client_start_write(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("client_write_"))
    lang = await _ulang(callback.from_user.id)
    await state.update_data(msg_order_id=order_id)
    await state.set_state(ClientStates.writing_to_driver)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("write_prompt_client", lang),
        write_cancel_kb(order_id, "client", lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cancel_write_client_"))
async def cancel_write_client(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("cancel_write_client_"))
    lang  = await _ulang(callback.from_user.id)
    order = await queries.get_order(order_id)
    await state.set_state(ClientStates.ride_in_progress)
    driver_wallet = ""
    if order and order["driver_id"]:
        driver_rec = await queries.get_active_order_for_client(callback.from_user.id)
        if driver_rec:
            driver_wallet = driver_rec["crypto_wallet"] or ""
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("client_menu", lang),
        active_ride_client_kb(
            order_id,
            payment_method=order["payment_method"] if order else "",
            wallet=driver_wallet,
            lang=lang,
        ),
    )
    await callback.answer()


@router.message(StateFilter(ClientStates.writing_to_driver))
async def client_send_message(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    text = (message.text or "").strip()
    if not text:
        return

    data = await state.get_data()
    order_id: int = data.get("msg_order_id", 0)
    order = await queries.get_order(order_id)
    if not order or not order["driver_id"]:
        return

    await queries.log_message(order_id, message.from_user.id, 0, text)  # receiver resolved below

    # Get driver tg_id
    from bot.db.queries import get_driver_by_user_id as _get_drv
    # We need the driver's tg_id; join via driver record
    active = await queries.get_active_order_for_client(message.from_user.id)
    driver_tg_id = active["driver_tg_id"] if active else None

    # Restore client's active-ride view
    active_order = await queries.get_active_order_for_client(message.from_user.id)
    wallet = active_order["crypto_wallet"] or "" if active_order else ""
    payment = active_order["payment_method"] or "" if active_order else ""

    cli_lang = await _ulang(message.from_user.id)
    await state.set_state(ClientStates.ride_in_progress)
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("message_delivered", cli_lang),
        active_ride_client_kb(order_id, payment_method=payment, wallet=wallet, lang=cli_lang),
    )

    if driver_tg_id:
        try:
            driver_user = await queries.get_user(driver_tg_id)
            driver_lang = (driver_user["language"] if driver_user and driver_user["language"] else None) or "en"
            await message.bot.send_message(
                chat_id=driver_tg_id,
                text=t("message_from_client", driver_lang, text=html.escape(text)),
                reply_markup=_reply_kb(order_id, "driver", lang=driver_lang),
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("Failed to send message to driver: %s", exc)


# ═══════════════════════════════════════════════════════════════════════════════
# Reply buttons on notification messages
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("client_reply_"))
async def client_reply(callback: CallbackQuery, state: FSMContext) -> None:
    """Client taps 'Reply' on a notification from driver."""
    order_id = int(callback.data.removeprefix("client_reply_"))
    lang = await _ulang(callback.from_user.id)
    await state.update_data(msg_order_id=order_id)
    await state.set_state(ClientStates.writing_to_driver)

    order = await queries.get_order(order_id)
    active = await queries.get_active_order_for_client(callback.from_user.id)
    wallet = active["crypto_wallet"] or "" if active else ""
    payment = order["payment_method"] if order else ""

    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("write_prompt_client", lang),
        write_cancel_kb(order_id, "client", lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("driver_reply_"))
async def driver_reply(callback: CallbackQuery, state: FSMContext) -> None:
    """Driver taps 'Reply' on a notification from client."""
    order_id = int(callback.data.removeprefix("driver_reply_"))
    lang = await _ulang(callback.from_user.id)
    await state.update_data(msg_order_id=order_id)
    await state.set_state(DriverStates.writing_to_client)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("write_prompt_driver", lang),
        write_cancel_driver_kb(order_id, lang=lang),
    )
    await callback.answer()
