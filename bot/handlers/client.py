"""
Client-side handlers: order flow, history, profile, blocklist,
crypto payment, issue reporting, anti-fraud checks.
"""
import html
import logging

from aiogram import Router, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, LabeledPrice, PreCheckoutQuery

from bot import geocoder
from bot.geocoder import GeocoderError
from bot.pricing import calculate_fare, format_price, rubles_to_stars
from bot.config import SUPPORT_CHAT_ID, SUPPORT_PHONE, PAYMENTS_TOKEN
from bot.db import queries
from bot.keyboards.client_kb import (
    active_order_main_menu_kb,
    active_ride_client_kb,
    address_results_kb,
    blocklist_kb,
    client_main_menu_kb,
    client_problem_kb,
    confirm_order_kb,
    default_payment_kb,
    history_kb,
    intercity_city_results_kb,
    order_detail_kb,
    order_type_kb,
    payment_kb,
    profile_kb,
    waiting_for_driver_kb,
    write_cancel_kb,
)
from bot.keyboards.driver_kb import order_notification_kb
from bot.i18n import t
from bot.nav import show_client_main_menu
from bot.states import ClientStates, InterCityStates
from bot.utils import (
    get_payment_label,
    get_status_label,
    get_status_active_label,
    order_notifications,
    safe_delete,
    send_or_edit,
)

router = Router(name="client")
logger = logging.getLogger(__name__)

ORDER_COOLDOWN_SECONDS = 60
MAX_CANCELS_PER_HOUR = 3


async def _ulang(tg_id: int) -> str:
    """Return user's stored language code, defaulting to 'en'."""
    user = await queries.get_user(tg_id)
    return (user["language"] if user and user["language"] else None) or "en"


async def _ucurrency(tg_id: int) -> str:
    """Return user's stored currency code, defaulting to 'USD'."""
    user = await queries.get_user(tg_id)
    return (user["currency"] if user and user.get("currency") else None) or "USD"


_CAR_CLASS_LABELS: dict[str, dict[str, str]] = {
    "ru": {"economy": "Эконом",  "comfort": "Комфорт",  "business": "Бизнес"},
    "uk": {"economy": "Економ",  "comfort": "Комфорт",  "business": "Бізнес"},
    "de": {"economy": "Economy", "comfort": "Komfort",  "business": "Business"},
    "fr": {"economy": "Économique", "comfort": "Confort", "business": "Affaires"},
    "es": {"economy": "Económico",  "comfort": "Confort", "business": "Negocios"},
    "tr": {"economy": "Ekonomi",    "comfort": "Konfor",  "business": "İş"},
}


def _format_car_class(car_class: str, lang: str) -> str:
    return _CAR_CLASS_LABELS.get(lang, {}).get(car_class, car_class.capitalize())


# ═══════════════════════════════════════════════════════════════════════════════
# Main menu
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "order_new", StateFilter(ClientStates.main_menu))
async def start_order(callback: CallbackQuery, state: FSMContext) -> None:
    tg_id = callback.from_user.id
    lang  = await _ulang(tg_id)

    # Anti-fraud: check block
    blocked, until = await queries.is_user_blocked(tg_id)
    if blocked:
        await callback.answer(t("user_blocked", lang, until=until), show_alert=True)
        return

    # Anti-fraud: no active order — show it instead of blocking
    active = await queries.get_active_order_for_client(tg_id)
    if active:
        status_label = get_status_active_label(active["status"], lang)
        currency = await _ucurrency(tg_id)
        price_line = f"💰 {format_price(active['price'], currency)}" if active["price"] else t("price_negotiable", lang)
        text = t("main_menu_active_order", lang,
            order_id=active["id"],
            status=status_label,
            point_a=active["point_a"],
            point_b=active["point_b"],
            price_line=price_line,
        )
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            text, active_order_main_menu_kb(active["id"], lang=lang),
        )
        await callback.answer()
        return

    # Anti-fraud: cooldown
    secs = await queries.seconds_since_last_order(tg_id)
    if secs < ORDER_COOLDOWN_SECONDS:
        remaining = ORDER_COOLDOWN_SECONDS - secs
        await callback.answer(
            t("order_cooldown", lang, seconds=remaining), show_alert=True
        )
        return

    # Show order type selector
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_order_type", lang), order_type_kb(lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data == "order_type_city", StateFilter(ClientStates.main_menu))
async def order_type_city(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    await state.set_state(ClientStates.entering_point_a)
    await send_or_edit(callback.bot, callback.message.chat.id, state, t("enter_point_a", lang), None)
    await callback.answer()


@router.callback_query(F.data == "order_type_intercity", StateFilter(ClientStates.main_menu))
async def order_type_intercity(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    await state.set_state(InterCityStates.choosing_city_from)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("ic_enter_city_from", lang), intercity_city_results_kb([], "from", lang=lang),
    )
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# Order flow — text inputs
# ═══════════════════════════════════════════════════════════════════════════════

async def _do_geocode_address(
    bot, chat_id: int, state: FSMContext,
    text: str, point: str,
    user_city_name: str | None,
    user_city_lat: float | None,
    user_city_lon: float | None,
    lang: str = "en",
) -> bool:
    """
    Try to geocode `text`. Show results keyboard and set choosing_address_{point} state.
    Returns True if geocoding was attempted (regardless of result), False if no city set.
    """
    if not user_city_name or not user_city_lat:
        return False

    choose_state = ClientStates.choosing_address_a if point == "a" else ClientStates.choosing_address_b
    await state.set_state(choose_state)

    try:
        results = await geocoder.search_address(
            text, user_city_name, user_city_lat, user_city_lon, lang=lang
        )
    except GeocoderError:
        await send_or_edit(
            bot, chat_id, state,
            t("geocoder_unavailable", lang),
            address_results_kb([], point, lang=lang),
        )
        return True

    results_key = f"addr_{point}_results"
    await state.update_data(**{results_key: results})

    if not results:
        await send_or_edit(
            bot, chat_id, state,
            t("address_not_found", lang),
            address_results_kb([], point, lang=lang),
        )
        return True

    prompt = t("address_results_a", lang) if point == "a" else t("address_results_b", lang)
    await send_or_edit(
        bot, chat_id, state,
        prompt,
        address_results_kb(results, point, lang=lang),
    )
    return True


@router.message(StateFilter(ClientStates.entering_point_a, ClientStates.choosing_address_a))
async def receive_point_a(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    point_a = (message.text or "").strip()
    if not point_a:
        return

    # Store raw text (may be overwritten when user picks a result)
    await state.update_data(point_a=point_a, point_a_lat=None, point_a_lon=None)

    user = await queries.get_user(message.from_user.id)
    user_lang = (user["language"] if user and user["language"] else None) or "en"
    geocoded = await _do_geocode_address(
        message.bot, message.chat.id, state,
        point_a, "a",
        user["city_name"] if user else None,
        user["city_lat"]  if user else None,
        user["city_lon"]  if user else None,
        lang=user_lang,
    )
    if geocoded:
        return  # waiting for user to pick from results

    # No city — proceed directly
    await state.set_state(ClientStates.entering_point_b)
    await send_or_edit(
        message.bot, message.chat.id, state,
        f"📍 Откуда: <b>{html.escape(point_a)}</b>\n\n{t('enter_point_b', user_lang)}", None,
    )


@router.callback_query(
    F.data.startswith("addr_a_"),
    StateFilter(ClientStates.choosing_address_a),
)
async def pick_address_a(callback: CallbackQuery, state: FSMContext) -> None:
    suffix = callback.data.removeprefix("addr_a_")
    data = await state.get_data()

    if suffix == "manual":
        point_a = data.get("point_a", "")
        await state.update_data(point_a_lat=None, point_a_lon=None)
    else:
        idx = int(suffix)
        results = data.get("addr_a_results", [])
        if idx >= len(results):
            await callback.answer("Ошибка", show_alert=True)
            return
        r = results[idx]
        point_a = r["name"]
        await state.update_data(point_a=point_a, point_a_lat=r["lat"], point_a_lon=r["lon"])

    lang = await _ulang(callback.from_user.id)
    await state.set_state(ClientStates.entering_point_b)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        f"📍 Откуда: <b>{html.escape(point_a)}</b>\n\n{t('enter_point_b', lang)}", None,
    )
    await callback.answer()


@router.message(StateFilter(ClientStates.entering_point_b, ClientStates.choosing_address_b))
async def receive_point_b(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    point_b = (message.text or "").strip()
    if not point_b:
        return

    await state.update_data(point_b=point_b, point_b_lat=None, point_b_lon=None)

    user = await queries.get_user(message.from_user.id)
    user_lang = (user["language"] if user and user["language"] else None) or "en"
    geocoded = await _do_geocode_address(
        message.bot, message.chat.id, state,
        point_b, "b",
        user["city_name"] if user else None,
        user["city_lat"]  if user else None,
        user["city_lon"]  if user else None,
        lang=user_lang,
    )
    if geocoded:
        return

    # No city — proceed to payment (price TBD)
    await state.set_state(ClientStates.choosing_payment)
    default = (user["default_payment"] if user else None) or "cash"
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("choose_payment_no_price", user_lang), payment_kb(default, lang=user_lang),
    )


@router.callback_query(
    F.data.startswith("addr_b_"),
    StateFilter(ClientStates.choosing_address_b),
)
async def pick_address_b(callback: CallbackQuery, state: FSMContext) -> None:
    suffix = callback.data.removeprefix("addr_b_")
    data = await state.get_data()

    if suffix == "manual":
        point_b = data.get("point_b", "")
        await state.update_data(point_b_lat=None, point_b_lon=None)
    else:
        idx = int(suffix)
        results = data.get("addr_b_results", [])
        if idx >= len(results):
            await callback.answer("Ошибка", show_alert=True)
            return
        r = results[idx]
        point_b = r["name"]
        await state.update_data(point_b=point_b, point_b_lat=r["lat"], point_b_lon=r["lon"])

    await state.set_state(ClientStates.choosing_payment)
    user = await queries.get_user(callback.from_user.id)
    default = user["default_payment"] if user else "cash"
    lang = (user["language"] if user and user["language"] else None) or "en"
    data = await state.get_data()

    # Try to calculate fare if all 4 coords are available
    lat_a = data.get("point_a_lat")
    lon_a = data.get("point_a_lon")
    lat_b = data.get("point_b_lat")
    lon_b = data.get("point_b_lon")
    city_name = user["city_name"] if user else None

    if lat_a and lon_a and lat_b and lon_b and city_name:
        try:
            fare = await calculate_fare(lat_a, lon_a, lat_b, lon_b, city_name)
            await state.update_data(fare=fare)
            surge_note = " ⚡ " + t("surge_demand", lang) if fare["is_surge"] else ""
            pay_text = t("route_price_header", lang,
                point_a=data.get("point_a", ""),
                point_b=data.get("point_b", ""),
                distance_km=fare["distance_km"],
                duration_min=int(fare["duration_min"]),
                price=fare["price"],
                surge_note=surge_note,
            )
        except Exception as exc:
            logger.warning("Fare calculation failed: %s", exc)
            pay_text = t("choose_payment_no_price", lang)
    else:
        pay_text = t("choose_payment_no_price", lang)

    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        pay_text, payment_kb(default, lang=lang),
    )
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# Payment & confirmation
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("payment_"), StateFilter(ClientStates.choosing_payment))
async def choose_payment(callback: CallbackQuery, state: FSMContext) -> None:
    payment = callback.data.removeprefix("payment_")
    await state.update_data(payment=payment)
    await state.set_state(ClientStates.confirming_order)

    data = await state.get_data()
    lang = await _ulang(callback.from_user.id)
    fare = data.get("fare")
    currency = await _ucurrency(callback.from_user.id)
    price_line = f"💰 {format_price(fare['price'], currency)}\n" if fare else t("price_negotiable", lang) + "\n"
    text = t("confirm_order", lang,
        point_a=data["point_a"],
        point_b=data["point_b"],
        payment=get_payment_label(payment, lang),
        price_line=price_line,
    )
    await send_or_edit(callback.bot, callback.message.chat.id, state, text, confirm_order_kb(lang=lang))
    await callback.answer()


@router.callback_query(F.data == "cancel_order_flow")
async def cancel_order_flow(callback: CallbackQuery, state: FSMContext) -> None:
    await show_client_main_menu(callback.bot, callback.message.chat.id, state, callback.from_user.id)
    await callback.answer()


@router.callback_query(F.data == "confirm_order", StateFilter(ClientStates.confirming_order))
async def confirm_order(callback: CallbackQuery, state: FSMContext) -> None:
    tg_id = callback.from_user.id
    lang  = await _ulang(tg_id)
    data  = await state.get_data()

    # Anti-fraud: re-check before creating
    blocked, until = await queries.is_user_blocked(tg_id)
    if blocked:
        await callback.answer(t("user_blocked", lang, until=until), show_alert=True)
        return

    active = await queries.get_active_order_for_client(tg_id)
    if active:
        status_label = get_status_active_label(active["status"], lang)
        currency = await _ucurrency(tg_id)
        price_line = f"💰 {format_price(active['price'], currency)}" if active["price"] else t("price_negotiable", lang)
        text = t("main_menu_active_order", lang,
            order_id=active["id"],
            status=status_label,
            point_a=active["point_a"],
            point_b=active["point_b"],
            price_line=price_line,
        )
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            text, active_order_main_menu_kb(active["id"], lang=lang),
        )
        await callback.answer()
        return

    fare = data.get("fare")
    payment = data["payment"]
    car_class = data.get("car_class", "economy")
    order_id = await queries.create_order(
        client_tg_id=tg_id,
        point_a=data["point_a"],
        point_b=data["point_b"],
        payment_method=payment,
        point_a_lat=data.get("point_a_lat"),
        point_a_lon=data.get("point_a_lon"),
        point_b_lat=data.get("point_b_lat"),
        point_b_lon=data.get("point_b_lon"),
        price=fare["price"] if fare else None,
        car_class=car_class,
    )
    await state.update_data(current_order_id=order_id)
    payment_label = get_payment_label(payment, lang)

    # ── Stars: send invoice; drivers notified after successful_payment ──────
    if payment == "stars":
        price_rub = fare["price"] if fare else 0
        stars_amount = rubles_to_stars(price_rub) if price_rub else 1
        await state.set_state(ClientStates.waiting_for_driver)
        # Delete the confirmation message so the invoice appears cleanly
        data2 = await state.get_data()
        if data2.get("bot_message_id"):
            await safe_delete(callback.bot, callback.message.chat.id, data2["bot_message_id"])
            await state.update_data(bot_message_id=None)
        await callback.bot.send_invoice(
            chat_id=callback.message.chat.id,
            title=t("stars_invoice_title", lang),
            description=t("stars_invoice_description", lang,
                point_a=data["point_a"], point_b=data["point_b"],
            ),
            payload=f"order_{order_id}",
            currency="XTR",
            prices=[LabeledPrice(label=t("ride", lang), amount=stars_amount)],
            provider_token=PAYMENTS_TOKEN,
        )
        await callback.answer()
        return

    # ── All other payment methods: broadcast to drivers immediately ─────────
    user = await queries.get_user(tg_id)
    client_city = user["city_name"] if user else None

    await state.set_state(ClientStates.waiting_for_driver)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("order_placed_msg", lang,
            point_a=data["point_a"], point_b=data["point_b"], payment=payment_label,
        ),
        waiting_for_driver_kb(lang=lang),
    )

    drivers = await queries.get_online_drivers_not_in_blocklist(tg_id, city_name=client_city)
    if not drivers:
        await queries.update_order_status(order_id, "cancelled")
        await state.set_state(ClientStates.main_menu)
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            t("no_drivers_available", lang), client_main_menu_kb(lang=lang),
        )
        await callback.answer()
        return

    order_notifications[order_id] = {}
    for drv in drivers:
        drv_lang = drv.get("language") or "en"
        drv_currency = drv.get("currency") or "USD"
        drv_price_line = f"💰 {format_price(fare['price'], drv_currency)}" if fare else t("price_negotiable", drv_lang)
        notification_text = t("order_notification", drv_lang,
            order_id=order_id,
            point_a=data["point_a"],
            point_b=data["point_b"],
            car_class=_format_car_class(car_class, drv_lang),
            payment=get_payment_label(payment, drv_lang),
            price_line=drv_price_line,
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


# ═══════════════════════════════════════════════════════════════════════════════
# Waiting for driver — client cancel
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "cancel_active_order", StateFilter(ClientStates.waiting_for_driver))
async def cancel_active_order(callback: CallbackQuery, state: FSMContext) -> None:
    tg_id = callback.from_user.id
    data  = await state.get_data()
    order_id: int | None = data.get("current_order_id")

    if order_id:
        await queries.update_order_status(order_id, "cancelled")
        await queries.log_abuse(tg_id, "cancel_order", f"order_id={order_id}")

        # Check if need to block
        cancels = await queries.count_cancellations_last_hour(tg_id)
        if cancels >= MAX_CANCELS_PER_HOUR:
            await queries.set_user_blocked(tg_id, hours=2)
            logger.warning("User %s blocked for 2h after %d cancels", tg_id, cancels)

        # Notify drivers
        if order_id in order_notifications:
            for driver_tg_id, msg_id in order_notifications[order_id].items():
                try:
                    await callback.bot.edit_message_text(
                        chat_id=driver_tg_id, message_id=msg_id,
                        text=t("order_cancelled_by_client", "en"), parse_mode="HTML",
                    )
                except Exception:
                    pass
            del order_notifications[order_id]

    await show_client_main_menu(callback.bot, callback.message.chat.id, state, tg_id)
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# Crypto payment (in active ride)
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("show_wallet_"))
async def show_wallet(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("show_wallet_"))
    active = await queries.get_active_order_for_client(callback.from_user.id)
    wallet = active["crypto_wallet"] if active else None
    if wallet:
        # show_alert=True lets the user long-press to copy on mobile
        await callback.answer(f"Кошелёк: {wallet}", show_alert=True)
    else:
        await callback.answer("Кошелёк не указан", show_alert=True)


@router.callback_query(F.data.startswith("crypto_paid_"))
async def crypto_paid(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("crypto_paid_"))
    await queries.set_payment_confirmed_by_client(order_id)

    order = await queries.get_order(order_id)
    # Notify driver
    if order and order["driver_id"]:
        from aiogram.fsm.storage.base import StorageKey
        from bot import bot_instance
        driver_user_row = None
        try:
            active = await queries.get_active_order_for_client(callback.from_user.id)
            if active and active["driver_tg_id"]:
                # Notify driver in driver's language
                driver_user = await queries.get_user(active["driver_tg_id"])
                drv_lang = (driver_user["language"] if driver_user and driver_user["language"] else None) or "en"
                await callback.bot.send_message(
                    chat_id=active["driver_tg_id"],
                    text=t("crypto_paid_driver", drv_lang),
                    parse_mode="HTML",
                )
        except Exception as exc:
            logger.warning("Failed to notify driver of crypto payment: %s", exc)

    lang = await _ulang(callback.from_user.id)
    await callback.answer(t("crypto_paid_client", lang), show_alert=True)


@router.callback_query(F.data == "no_wallet_noop")
async def no_wallet_noop(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    await callback.answer(t("crypto_no_wallet", lang), show_alert=True)


# ═══════════════════════════════════════════════════════════════════════════════
# Telegram Stars payments
# ═══════════════════════════════════════════════════════════════════════════════

@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery) -> None:
    """Must always answer ok=True for valid Stars invoices."""
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def payment_received(message: Message, state: FSMContext) -> None:
    """Triggered after Telegram confirms Stars payment."""
    sp = message.successful_payment
    payload = sp.invoice_payload  # "order_{order_id}"

    try:
        order_id = int(payload.removeprefix("order_"))
    except (ValueError, AttributeError):
        logger.error("Stars payment: unrecognised payload %r", payload)
        return

    # Persist the Telegram charge ID
    charge_id = sp.telegram_payment_charge_id
    await queries.set_stars_payment_id(order_id, charge_id)

    order = await queries.get_order(order_id)
    if not order:
        logger.error("Stars payment: order %s not found", order_id)
        return

    point_a = order["point_a"]
    point_b = order["point_b"]
    tg_id   = message.from_user.id

    client_lang = await _ulang(tg_id)
    client_user = await queries.get_user(tg_id)
    client_city = client_user["city_name"] if client_user else None

    # Confirm payment to the client
    await message.answer(
        t("stars_payment_received", client_lang, point_a=point_a, point_b=point_b),
        parse_mode="HTML",
    )

    # Broadcast to online drivers (same logic as non-Stars confirm_order)
    drivers = await queries.get_online_drivers_not_in_blocklist(tg_id, city_name=client_city)
    if not drivers:
        await queries.update_order_status(order_id, "cancelled")
        await message.answer(t("no_drivers_available", client_lang), parse_mode="HTML")
        await state.set_state(ClientStates.main_menu)
        return

    order_car_class = order.get("car_class") or "economy"
    order_notifications[order_id] = {}
    for drv in drivers:
        drv_lang = drv.get("language") or "en"
        drv_currency = drv.get("currency") or "USD"
        drv_price_line = f"💰 {format_price(order['price'], drv_currency)}" if order["price"] else t("price_negotiable", drv_lang)
        payment_label = get_payment_label("stars", drv_lang)
        notification_text = t("order_notification", drv_lang,
            order_id=order_id,
            point_a=point_a,
            point_b=point_b,
            car_class=_format_car_class(order_car_class, drv_lang),
            payment=f"{payment_label}\n{t('stars_driver_notify', drv_lang)}",
            price_line=drv_price_line,
        )
        try:
            msg = await message.bot.send_message(
                chat_id=drv["tg_id"],
                text=notification_text,
                reply_markup=order_notification_kb(order_id),
                parse_mode="HTML",
            )
            order_notifications[order_id][drv["tg_id"]] = msg.message_id
        except Exception as exc:
            logger.warning("Cannot notify driver %s: %s", drv["tg_id"], exc)

    await state.update_data(current_order_id=order_id)
    await state.set_state(ClientStates.waiting_for_driver)


# ═══════════════════════════════════════════════════════════════════════════════
# Client problem reporting
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("client_problem_"))
async def client_problem_menu(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("client_problem_"))
    lang = await _ulang(callback.from_user.id)
    await state.update_data(problem_order_id=order_id)
    await state.set_state(ClientStates.reporting_issue)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("client_problem_menu", lang), client_problem_kb(order_id, lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cp_back_"))
async def cp_back(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("cp_back_"))
    lang  = await _ulang(callback.from_user.id)
    order = await queries.get_order(order_id)
    await state.set_state(ClientStates.ride_in_progress)
    active = await queries.get_active_order_for_client(callback.from_user.id)
    wallet = active["crypto_wallet"] or "" if active else ""
    payment = order["payment_method"] if order else ""
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("client_menu", lang), active_ride_client_kb(order_id, payment_method=payment, wallet=wallet, lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cp_noshow_"))
async def cp_noshow(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("cp_noshow_"))
    order = await queries.get_order(order_id)
    await queries.update_order_status(order_id, "cancelled")
    await queries.log_abuse(callback.from_user.id, "client_report_noshow", f"order_id={order_id}")

    if SUPPORT_CHAT_ID:
        driver_username = "неизвестно"
        if order and order["driver_id"]:
            drv = await queries.get_driver_by_user_id(order["driver_id"])
            if drv:
                drv_user = await queries.get_user_by_id(drv["user_id"])
                if drv_user:
                    driver_username = drv_user.get("username") or drv_user.get("full_name") or str(drv_user.get("tg_id", "неизвестно"))
        try:
            await callback.bot.send_message(
                chat_id=SUPPORT_CHAT_ID,
                text=t("support_driver_noshow", "en",
                    order_id=order_id,
                    driver_username=driver_username,
                    client_username=callback.from_user.username or str(callback.from_user.id),
                ),
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("Failed to notify support: %s", exc)

    lang = await _ulang(callback.from_user.id)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("client_problem_noshow", lang), None,
    )
    await show_client_main_menu(callback.bot, callback.message.chat.id, state, callback.from_user.id)
    await callback.answer()


@router.callback_query(F.data.startswith("cp_rude_"))
async def cp_rude(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("cp_rude_"))
    order = await queries.get_order(order_id)
    await queries.log_abuse(callback.from_user.id, "client_report_rude", f"order_id={order_id}")

    # Block the driver
    if order and order["driver_id"]:
        await queries.add_to_blocklist(callback.from_user.id, order["driver_id"])

    if SUPPORT_CHAT_ID:
        try:
            await callback.bot.send_message(
                chat_id=SUPPORT_CHAT_ID,
                text=t("support_report_driver", "en",
                    order_id=order_id,
                    driver_username="unknown",
                    client_username=callback.from_user.username or str(callback.from_user.id),
                    reason="Driver rude / violation",
                ),
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("Failed to notify support: %s", exc)

    lang = await _ulang(callback.from_user.id)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("client_problem_rude_done", lang), None,
    )
    await show_client_main_menu(callback.bot, callback.message.chat.id, state, callback.from_user.id)
    await callback.answer()


@router.callback_query(F.data.startswith("cp_other_"))
async def cp_other(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("cp_other_"))
    lang = await _ulang(callback.from_user.id)
    await state.update_data(problem_order_id=order_id)
    await state.set_state(ClientStates.entering_issue_text)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("client_problem_other_prompt", lang), None,
    )
    await callback.answer()


@router.message(StateFilter(ClientStates.entering_issue_text))
async def receive_issue_text(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    text = (message.text or "").strip()
    data = await state.get_data()
    order_id = data.get("problem_order_id", 0)

    await queries.log_abuse(message.from_user.id, "client_report_other", f"order_id={order_id} | {text[:200]}")

    if SUPPORT_CHAT_ID:
        try:
            await message.bot.send_message(
                chat_id=SUPPORT_CHAT_ID,
                text=t("support_custom_issue", "en",
                    order_id=order_id,
                    client_username=message.from_user.username or str(message.from_user.id),
                    text=text,
                ),
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("Failed to send issue to support: %s", exc)

    lang = await _ulang(message.from_user.id)
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("client_problem_other_sent", lang), None,
    )
    await show_client_main_menu(message.bot, message.chat.id, state, message.from_user.id)


@router.callback_query(F.data.startswith("cp_support_"))
async def cp_support(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("client_support_menu", lang, phone=SUPPORT_PHONE or "—"),
        None,
    )
    await show_client_main_menu(callback.bot, callback.message.chat.id, state, callback.from_user.id)
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# History
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "history_client")
async def view_history(callback: CallbackQuery, state: FSMContext) -> None:
    lang   = await _ulang(callback.from_user.id)
    orders = await queries.get_client_orders(callback.from_user.id)
    await state.set_state(ClientStates.viewing_history)
    if not orders:
        await send_or_edit(
            callback.bot, callback.message.chat.id, state, t("no_history_client", lang), history_kb([], lang=lang),
        )
    else:
        await send_or_edit(
            callback.bot, callback.message.chat.id, state, t("history_list_client", lang), history_kb(orders, lang=lang),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("history_order_"))
async def view_order_detail(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("history_order_"))
    order = await queries.get_order(order_id)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    lang = await _ulang(callback.from_user.id)
    text = t("order_detail", lang,
        order_id=order["id"],
        point_a=order["point_a"],
        point_b=order["point_b"],
        payment=get_payment_label(order["payment_method"], lang),
        created_at=str(order["created_at"])[:16],
        status=get_status_label(order["status"], lang),
    )
    can_repeat = order["status"] in ("done", "cancelled")
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        text, order_detail_kb(order_id, can_repeat=can_repeat, driver_id=order["driver_id"], lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("repeat_order_"))
async def repeat_order(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("repeat_order_"))
    order = await queries.get_order(order_id)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    lang = await _ulang(callback.from_user.id)
    await state.update_data(
        point_a=order["point_a"], point_b=order["point_b"], payment=order["payment_method"],
    )
    await state.set_state(ClientStates.confirming_order)
    text = t("confirm_order", lang,
        point_a=order["point_a"],
        point_b=order["point_b"],
        payment=get_payment_label(order["payment_method"], lang),
        price_line="",
    )
    await send_or_edit(callback.bot, callback.message.chat.id, state, text, confirm_order_kb(lang=lang))
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# Profile
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "profile")
async def view_profile(callback: CallbackQuery, state: FSMContext) -> None:
    user = await queries.get_user(callback.from_user.id)
    if not user:
        await callback.answer("Ошибка")
        return
    lang = (user["language"] if user and user["language"] else None) or "en"
    blocklist = await queries.get_blocklist(callback.from_user.id)
    text = t("profile_text", lang,
        full_name=user["full_name"] or "—",
        username=user["username"] or "—",
        phone=user["phone_number"] or "—",
        city=user["city_name"] or "—",
        default_payment=get_payment_label(user["default_payment"] or "", lang),
    )
    await state.set_state(ClientStates.viewing_profile)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        text, profile_kb(has_blocklist=bool(blocklist), lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data == "set_default_payment", StateFilter(ClientStates.viewing_profile))
async def show_default_payment(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    user = await queries.get_user(callback.from_user.id)
    current = user["default_payment"] if user else "cash"
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("set_default_payment", lang), default_payment_kb(current, lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("set_payment_"))
async def update_default_payment(callback: CallbackQuery, state: FSMContext) -> None:
    payment = callback.data.removeprefix("set_payment_")
    await queries.update_default_payment(callback.from_user.id, payment)
    user = await queries.get_user(callback.from_user.id)
    lang = (user["language"] if user and user["language"] else None) or "en"
    await callback.answer(f"✅ {get_payment_label(payment, lang)}")
    # Refresh profile
    blocklist = await queries.get_blocklist(callback.from_user.id)
    text = t("profile_text", lang,
        full_name=user["full_name"] or "—",
        username=user["username"] or "—",
        phone=user["phone_number"] or "—",
        city=user["city_name"] or "—",
        default_payment=get_payment_label(user["default_payment"] or "", lang),
    )
    await state.set_state(ClientStates.viewing_profile)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        text, profile_kb(has_blocklist=bool(blocklist), lang=lang),
    )


@router.callback_query(F.data == "view_blocklist")
async def view_blocklist(callback: CallbackQuery, state: FSMContext) -> None:
    lang    = await _ulang(callback.from_user.id)
    blocked = await queries.get_blocklist(callback.from_user.id)
    if not blocked:
        await send_or_edit(
            callback.bot, callback.message.chat.id, state, t("blocklist_empty", lang), blocklist_kb([], lang=lang),
        )
    else:
        await send_or_edit(
            callback.bot, callback.message.chat.id, state, t("blocklist_list", lang), blocklist_kb(blocked, lang=lang),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("unblock_"))
async def unblock_driver(callback: CallbackQuery, state: FSMContext) -> None:
    driver_id = int(callback.data.removeprefix("unblock_"))
    lang = await _ulang(callback.from_user.id)
    await queries.remove_from_blocklist(callback.from_user.id, driver_id)
    await callback.answer(t("driver_unblocked", lang))
    blocked = await queries.get_blocklist(callback.from_user.id)
    txt = t("blocklist_empty", lang) if not blocked else t("blocklist_list", lang)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state, txt, blocklist_kb(blocked, lang=lang),
    )


@router.callback_query(F.data.startswith("block_driver_"))
async def block_driver(callback: CallbackQuery, state: FSMContext) -> None:
    driver_id = int(callback.data.removeprefix("block_driver_"))
    lang = await _ulang(callback.from_user.id)
    await queries.add_to_blocklist(callback.from_user.id, driver_id)
    await callback.answer(t("driver_blocked", lang), show_alert=True)
    # Return to history
    orders = await queries.get_client_orders(callback.from_user.id)
    await state.set_state(ClientStates.viewing_history)
    txt = t("no_history_client", lang) if not orders else t("history_list_client", lang)
    await send_or_edit(callback.bot, callback.message.chat.id, state, txt, history_kb(orders, lang=lang))


# ═══════════════════════════════════════════════════════════════════════════════
# Active order — view, "I'm home", direct cancel
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("view_active_order_"))
async def view_active_order(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("view_active_order_"))
    tg_id = callback.from_user.id
    lang  = await _ulang(tg_id)
    order = await queries.get_order(order_id)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    if order["status"] == "pending":
        await state.set_state(ClientStates.waiting_for_driver)
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            t("order_placed_msg", lang,
                point_a=order["point_a"],
                point_b=order["point_b"],
                payment=get_payment_label(order["payment_method"], lang),
            ),
            waiting_for_driver_kb(lang=lang),
        )
    elif order["status"] in ("accepted", "in_progress"):
        active = await queries.get_active_order_for_client(tg_id)
        wallet = active["crypto_wallet"] or "" if active else ""
        driver_name  = active["driver_name"]  or t("role_driver", lang)  if active else t("role_driver", lang)
        driver_phone = active["driver_phone"] or "—"                      if active else "—"
        car_brand    = active["car_brand"]    or ""                       if active else ""
        car_number   = active["car_number"]   or ""                       if active else ""
        await state.set_state(ClientStates.ride_in_progress)
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            t("active_ride_client", lang,
                driver_name=driver_name,
                driver_phone=driver_phone,
                car_brand=car_brand,
                car_number=car_number,
                point_a=order["point_a"],
                point_b=order["point_b"],
                payment=get_payment_label(order["payment_method"], lang),
            ),
            active_ride_client_kb(order_id, payment_method=order["payment_method"], wallet=wallet, lang=lang),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("client_done_"))
async def client_done(callback: CallbackQuery, state: FSMContext) -> None:
    """'Я уже дома' — completes in_progress ride, or cancels pending/accepted order."""
    order_id = int(callback.data.removeprefix("client_done_"))
    tg_id = callback.from_user.id

    # Fetch before changing status (we need driver_tg_id)
    active = await queries.get_active_order_for_client(tg_id)
    if not active or active["id"] != order_id:
        # Order might already be gone; just go to main menu
        await show_client_main_menu(callback.bot, callback.message.chat.id, state, tg_id)
        await callback.answer()
        return

    status = active["status"]
    driver_tg_id = active["driver_tg_id"]

    lang = await _ulang(tg_id)
    if status == "in_progress":
        await queries.update_order_status(order_id, "done")
        if driver_tg_id:
            try:
                driver_user = await queries.get_user(driver_tg_id)
                drv_lang = (driver_user["language"] if driver_user and driver_user["language"] else None) or "en"
                await callback.bot.send_message(
                    chat_id=driver_tg_id,
                    text=t("driver_client_confirmed", drv_lang),
                    parse_mode="HTML",
                )
            except Exception as exc:
                logger.warning("Failed to notify driver of client done: %s", exc)
        await show_client_main_menu(
            callback.bot, callback.message.chat.id, state, tg_id,
            default_text=t("client_done_inprogress", lang),
        )

    else:  # pending or accepted — cancel
        await queries.update_order_status(order_id, "cancelled")
        await queries.log_abuse(tg_id, "cancel_order", f"order_id={order_id}")
        cancels = await queries.count_cancellations_last_hour(tg_id)
        if cancels >= MAX_CANCELS_PER_HOUR:
            await queries.set_user_blocked(tg_id, hours=2)

        if status == "pending" and order_id in order_notifications:
            for drv_tg_id, msg_id in order_notifications[order_id].items():
                try:
                    await callback.bot.edit_message_text(
                        chat_id=drv_tg_id, message_id=msg_id,
                        text=t("order_cancelled_by_client", "en"), parse_mode="HTML",
                    )
                except Exception:
                    pass
            del order_notifications[order_id]

        await show_client_main_menu(
            callback.bot, callback.message.chat.id, state, tg_id,
            default_text=t("client_done_pending", lang),
        )

    await callback.answer()


@router.callback_query(F.data.startswith("cancel_active_order_direct_"))
async def cancel_active_order_direct(callback: CallbackQuery, state: FSMContext) -> None:
    """Cancel active order from the main-menu active-order view."""
    order_id = int(callback.data.removeprefix("cancel_active_order_direct_"))
    tg_id = callback.from_user.id

    order = await queries.get_order(order_id)
    if order and order["status"] in ("pending", "accepted", "in_progress"):
        await queries.update_order_status(order_id, "cancelled")
        await queries.log_abuse(tg_id, "cancel_order", f"order_id={order_id}")
        cancels = await queries.count_cancellations_last_hour(tg_id)
        if cancels >= MAX_CANCELS_PER_HOUR:
            await queries.set_user_blocked(tg_id, hours=2)

        if order["status"] == "pending" and order_id in order_notifications:
            for drv_tg_id, msg_id in order_notifications[order_id].items():
                try:
                    await callback.bot.edit_message_text(
                        chat_id=drv_tg_id, message_id=msg_id,
                        text=t("order_cancelled_by_client", "en"), parse_mode="HTML",
                    )
                except Exception:
                    pass
            del order_notifications[order_id]

    await show_client_main_menu(callback.bot, callback.message.chat.id, state, tg_id)
    await callback.answer()
