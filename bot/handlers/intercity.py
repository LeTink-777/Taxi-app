"""
Intercity order flow (межгород).
Single-message UI, mirrors client.py conventions.
"""
import logging
from datetime import datetime, timedelta

from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from bot import geocoder
from bot.geocoder import GeocoderError
from bot.db import queries
from bot.keyboards.client_kb import (
    client_main_menu_kb,
    confirm_intercity_kb,
    date_picker_kb,
    intercity_city_results_kb,
    payment_kb,
    skip_address_kb,
    waiting_for_driver_kb,
)
from bot.keyboards.driver_kb import order_notification_kb
from bot.nav import show_client_main_menu
from bot.pricing import calculate_fare
from bot.i18n import t
from bot.states import ClientStates, InterCityStates
from bot.utils import (
    get_payment_label,
    order_notifications,
    safe_delete,
    send_or_edit,
)

router = Router(name="intercity")
logger = logging.getLogger(__name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _ulang(tg_id: int) -> str:
    user = await queries.get_user(tg_id)
    return (user["language"] if user and user["language"] else None) or "en"

def _fmt_dt(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M")
    except Exception:
        return iso


# ── Cancel (works from any intercity state) ───────────────────────────────────

@router.callback_query(F.data == "ic_cancel_flow")
async def ic_cancel_flow(callback: CallbackQuery, state: FSMContext) -> None:
    await show_client_main_menu(callback.bot, callback.message.chat.id, state, callback.from_user.id)
    await callback.answer()


# ── Step 1 — city from ────────────────────────────────────────────────────────

@router.message(StateFilter(InterCityStates.choosing_city_from))
async def ic_search_city_from(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    query = (message.text or "").strip()
    if not query:
        return
    lang = await _ulang(message.from_user.id)
    try:
        results = await geocoder.search_city(query)
    except GeocoderError:
        await send_or_edit(message.bot, message.chat.id, state,
                           t("city_geocoder_error", lang),
                           intercity_city_results_kb([], "from", lang=lang))
        return
    if not results:
        await send_or_edit(message.bot, message.chat.id, state,
                           t("city_not_found", lang),
                           intercity_city_results_kb([], "from", lang=lang))
        return
    await state.update_data(ic_city_from_results=results)
    await send_or_edit(message.bot, message.chat.id, state,
                       t("ic_pick_city_from", lang),
                       intercity_city_results_kb(results, "from", lang=lang))


@router.callback_query(
    F.data.startswith("ic_city_from_"),
    StateFilter(InterCityStates.choosing_city_from),
)
async def ic_pick_city_from(callback: CallbackQuery, state: FSMContext) -> None:
    idx = int(callback.data.removeprefix("ic_city_from_"))
    data = await state.get_data()
    results = data.get("ic_city_from_results", [])
    if idx >= len(results):
        await callback.answer("Ошибка", show_alert=True)
        return
    r = results[idx]
    lang = await _ulang(callback.from_user.id)
    await state.update_data(
        ic_city_from_name=r["name"],
        ic_city_from_lat=r["lat"],
        ic_city_from_lon=r["lon"],
    )
    await state.set_state(InterCityStates.choosing_city_to)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("ic_enter_city_to", lang, city_from=r["name"]),
        intercity_city_results_kb([], "to", lang=lang),
    )
    await callback.answer()


# ── Step 2 — city to ─────────────────────────────────────────────────────────

@router.message(StateFilter(InterCityStates.choosing_city_to))
async def ic_search_city_to(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    query = (message.text or "").strip()
    if not query:
        return
    lang = await _ulang(message.from_user.id)
    try:
        results = await geocoder.search_city(query)
    except GeocoderError:
        await send_or_edit(message.bot, message.chat.id, state,
                           t("city_geocoder_error", lang),
                           intercity_city_results_kb([], "to", lang=lang))
        return
    if not results:
        await send_or_edit(message.bot, message.chat.id, state,
                           t("city_not_found", lang),
                           intercity_city_results_kb([], "to", lang=lang))
        return
    await state.update_data(ic_city_to_results=results)
    await send_or_edit(message.bot, message.chat.id, state,
                       t("ic_pick_city_to", lang),
                       intercity_city_results_kb(results, "to", lang=lang))


@router.callback_query(
    F.data.startswith("ic_city_to_"),
    StateFilter(InterCityStates.choosing_city_to),
)
async def ic_pick_city_to(callback: CallbackQuery, state: FSMContext) -> None:
    idx = int(callback.data.removeprefix("ic_city_to_"))
    data = await state.get_data()
    results = data.get("ic_city_to_results", [])
    if idx >= len(results):
        await callback.answer("Ошибка", show_alert=True)
        return
    r = results[idx]
    await state.update_data(
        ic_city_to_name=r["name"],
        ic_city_to_lat=r["lat"],
        ic_city_to_lon=r["lon"],
    )
    data = await state.get_data()
    await state.set_state(InterCityStates.entering_address_from)
    lang = await _ulang(callback.from_user.id)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("ic_enter_address_from", lang, city_from=data["ic_city_from_name"]),
        None,
    )
    await callback.answer()


# ── Step 3 — address from ────────────────────────────────────────────────────

@router.message(StateFilter(InterCityStates.entering_address_from))
async def ic_enter_address_from(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    text = (message.text or "").strip()
    if not text:
        return
    await state.update_data(ic_address_from=text)
    data = await state.get_data()
    lang = await _ulang(message.from_user.id)
    await state.set_state(InterCityStates.entering_address_to)
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("ic_enter_address_to", lang, city_to=data["ic_city_to_name"]),
        skip_address_kb(lang=lang),
    )


# ── Step 4 — address to (optional) ───────────────────────────────────────────

@router.message(StateFilter(InterCityStates.entering_address_to))
async def ic_enter_address_to(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    text = (message.text or "").strip()
    if not text:
        return
    await state.update_data(ic_address_to=text)
    lang = await _ulang(message.from_user.id)
    await _go_to_date(message.bot, message.chat.id, state, lang=lang)


@router.callback_query(
    F.data == "ic_skip_address_to",
    StateFilter(InterCityStates.entering_address_to),
)
async def ic_skip_address_to(callback: CallbackQuery, state: FSMContext) -> None:
    await state.update_data(ic_address_to=None)
    lang = await _ulang(callback.from_user.id)
    await _go_to_date(callback.bot, callback.message.chat.id, state, lang=lang)
    await callback.answer()


async def _go_to_date(bot, chat_id: int, state: FSMContext, lang: str = "en") -> None:
    await state.set_state(InterCityStates.choosing_date)
    await state.update_data(ic_date_offset=None, ic_date_manual=False)
    await send_or_edit(bot, chat_id, state, t("ic_choose_date", lang), date_picker_kb(lang=lang))


# ── Step 5 — date / time ─────────────────────────────────────────────────────

@router.callback_query(
    F.data.startswith("ic_date_"),
    StateFilter(InterCityStates.choosing_date),
)
async def ic_date_button(callback: CallbackQuery, state: FSMContext) -> None:
    suffix = callback.data.removeprefix("ic_date_")
    if suffix == "manual":
        await state.update_data(ic_date_offset=None, ic_date_manual=True)
        ic_lang = await _ulang(callback.from_user.id)
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            t("ic_enter_date_manual", ic_lang), None,
        )
    else:
        ic_lang = await _ulang(callback.from_user.id)
        offset = int(suffix)
        await state.update_data(ic_date_offset=offset, ic_date_manual=False)
        date_label = (datetime.now() + timedelta(days=offset)).strftime("%d.%m.%Y")
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            t("ic_enter_time", ic_lang, date=date_label), None,
        )
    await callback.answer()


@router.message(StateFilter(InterCityStates.choosing_date))
async def ic_enter_datetime(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    text = (message.text or "").strip()
    data = await state.get_data()
    offset = data.get("ic_date_offset")
    is_manual = data.get("ic_date_manual", False)

    scheduled_at: datetime | None = None
    msg_lang = await _ulang(message.from_user.id)

    if offset is not None:
        try:
            base = datetime.now() + timedelta(days=int(offset))
            time_parsed = datetime.strptime(text, "%H:%M")
            scheduled_at = base.replace(hour=time_parsed.hour, minute=time_parsed.minute, second=0, microsecond=0)
        except ValueError:
            await send_or_edit(message.bot, message.chat.id, state,
                               t("ic_date_invalid_time", msg_lang), None)
            return
    elif is_manual:
        try:
            dt = datetime.strptime(text, "%d.%m %H:%M")
            now = datetime.now()
            scheduled_at = dt.replace(year=now.year)
            if scheduled_at < now:
                scheduled_at = scheduled_at.replace(year=now.year + 1)
        except ValueError:
            await send_or_edit(message.bot, message.chat.id, state,
                               t("ic_date_invalid_format", msg_lang), None)
            return
    else:
        # No button was pressed — prompt again
        await send_or_edit(message.bot, message.chat.id, state,
                           t("ic_choose_date", msg_lang), date_picker_kb(lang=msg_lang))
        return

    if scheduled_at < datetime.now():
        await send_or_edit(message.bot, message.chat.id, state,
                           t("ic_date_in_past", msg_lang), None)
        return

    await state.update_data(ic_scheduled_at=scheduled_at.isoformat())
    user = await queries.get_user(message.from_user.id)
    default = user["default_payment"] if user else "cash"
    lang = (user["language"] if user and user["language"] else None) or "en"
    await _show_payment(message.bot, message.chat.id, state, default, lang=lang)


# ── Step 6 — fare + payment ───────────────────────────────────────────────────

async def _show_payment(bot, chat_id: int, state: FSMContext, default_payment: str, lang: str = "en") -> None:
    data = await state.get_data()
    await state.set_state(InterCityStates.choosing_payment)

    lat_a = data.get("ic_city_from_lat")
    lon_a = data.get("ic_city_from_lon")
    lat_b = data.get("ic_city_to_lat")
    lon_b = data.get("ic_city_to_lon")
    city_from = data.get("ic_city_from_name", "")

    fare = None
    if lat_a and lon_a and lat_b and lon_b:
        try:
            fare = await calculate_fare(lat_a, lon_a, lat_b, lon_b, city_from)
            await state.update_data(ic_fare=fare)
        except Exception as exc:
            logger.warning("Intercity fare calc failed: %s", exc)

    city_to = data.get("ic_city_to_name", "")
    address_from = data.get("ic_address_from", "")
    address_to = data.get("ic_address_to") or ""
    scheduled = _fmt_dt(data.get("ic_scheduled_at", ""))
    addr_to_line = f"\n📍 Адрес: <b>{address_to}</b>" if address_to else ""

    if fare:
        surge_note = " ⚡ " + t("surge_demand", lang) if fare["is_surge"] else ""
        pay_text = t("ic_route_price", lang,
            city_from=city_from,
            address_from=address_from,
            address_to=addr_to_line,
            city_to=city_to,
            scheduled=scheduled,
            distance_km=fare["distance_km"],
            price=fare["price"],
            surge_note=surge_note,
        )
    else:
        pay_text = t("ic_route_no_price", lang,
            city_from=city_from,
            address_from=address_from,
            address_to=addr_to_line,
            city_to=city_to,
            scheduled=scheduled,
        )

    await send_or_edit(bot, chat_id, state, pay_text, payment_kb(default_payment, lang=lang))


# payment_ callbacks reuse the same prefix as city flow; StateFilter isolates them
@router.callback_query(
    F.data.startswith("payment_"),
    StateFilter(InterCityStates.choosing_payment),
)
async def ic_choose_payment(callback: CallbackQuery, state: FSMContext) -> None:
    payment = callback.data.removeprefix("payment_")
    await state.update_data(ic_payment=payment)
    await state.set_state(InterCityStates.confirming)

    data = await state.get_data()
    fare = data.get("ic_fare")
    ic_lang = await _ulang(callback.from_user.id)
    price_line = f"💰 Стоимость: <b>{fare['price']} ₽</b>\n" if fare else t("price_negotiable", ic_lang) + "\n"
    address_to = data.get("ic_address_to") or ""
    addr_to_line = f"\n📍 Адрес: <b>{address_to}</b>" if address_to else ""

    text = t("ic_confirm", ic_lang,
        city_from=data.get("ic_city_from_name", ""),
        address_from=data.get("ic_address_from", ""),
        address_to=addr_to_line,
        city_to=data.get("ic_city_to_name", ""),
        scheduled=_fmt_dt(data.get("ic_scheduled_at", "")),
        payment=get_payment_label(payment, ic_lang),
        price_line=price_line,
    )
    await send_or_edit(callback.bot, callback.message.chat.id, state, text, confirm_intercity_kb(lang=ic_lang))
    await callback.answer()


# ── Step 7 — confirm + create ────────────────────────────────────────────────

@router.callback_query(F.data == "ic_confirm", StateFilter(InterCityStates.confirming))
async def ic_confirm_order(callback: CallbackQuery, state: FSMContext) -> None:
    tg_id = callback.from_user.id
    lang  = await _ulang(tg_id)
    data  = await state.get_data()

    blocked, until = await queries.is_user_blocked(tg_id)
    if blocked:
        await callback.answer(t("user_blocked", lang, until=until), show_alert=True)
        return

    city_from    = data.get("ic_city_from_name", "")
    city_to      = data.get("ic_city_to_name", "")
    address_from = data.get("ic_address_from", "")
    address_to   = data.get("ic_address_to") or ""
    payment      = data.get("ic_payment", "cash")
    scheduled_at = data.get("ic_scheduled_at")
    fare         = data.get("ic_fare")

    point_a = address_from
    point_b = f"{city_to}, {address_to}" if address_to else city_to

    order_id = await queries.create_order(
        client_tg_id=tg_id,
        point_a=point_a,
        point_b=point_b,
        payment_method=payment,
        point_a_lat=data.get("ic_city_from_lat"),
        point_a_lon=data.get("ic_city_from_lon"),
        point_b_lat=data.get("ic_city_to_lat"),
        point_b_lon=data.get("ic_city_to_lon"),
        price=fare["price"] if fare else None,
        order_type="intercity",
        scheduled_at=scheduled_at,
        city_from=city_from,
        city_to=city_to,
    )
    await state.update_data(current_order_id=order_id)
    await state.set_state(ClientStates.waiting_for_driver)

    payment_label = get_payment_label(payment, lang)
    scheduled_str = _fmt_dt(scheduled_at or "")

    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("ic_order_placed", lang,
            city_from=city_from,
            address_from=address_from,
            city_to=city_to,
            scheduled=scheduled_str,
            payment=payment_label,
        ),
        waiting_for_driver_kb(lang=lang),
    )

    # Broadcast to drivers whose home city matches city_from
    drivers = await queries.get_drivers_by_city(city_from, tg_id)
    if not drivers:
        await queries.update_order_status(order_id, "cancelled")
        await state.set_state(ClientStates.main_menu)
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            t("no_drivers_available", lang),
            client_main_menu_kb(lang=lang),
        )
        await callback.answer()
        return

    order_notifications[order_id] = {}
    for drv in drivers:
        drv_lang = drv.get("language") or "en"
        price_line = f"💰 {fare['price']} ₽" if fare else t("price_negotiable", drv_lang)
        notification_text = t("ic_order_notification", drv_lang,
            order_id=order_id,
            city_from=city_from,
            address_from=address_from,
            city_to=city_to,
            scheduled=scheduled_str,
            price_line=price_line,
            payment=get_payment_label(payment, drv_lang),
        )
        try:
            msg = await callback.bot.send_message(
                chat_id=drv["tg_id"],
                text=notification_text,
                reply_markup=order_notification_kb(order_id),
                parse_mode="HTML",
            )
            order_notifications[order_id][drv["tg_id"]] = msg.message_id
        except Exception as exc:
            logger.warning("Cannot notify driver %s: %s", drv["tg_id"], exc)

    await callback.answer()
