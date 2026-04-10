"""
Driver-side handlers: registration, phone, online/offline, order acceptance,
active-ride management, problem reporting (SOS, no-payment), wallet, history.
"""
import logging
import re
from datetime import datetime, timezone

from aiogram import Router, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import Message, CallbackQuery

from bot import bot_instance

# ── Plate number helpers ──────────────────────────────────────────────────────

PLATE_EXAMPLES: dict[str, str] = {
    'RU': 'А123БВ77',
    'UA': 'АА1234ВВ',
    'KZ': '777ABC01',
    'BY': '1234АА-7',
    'DE': 'B-AB1234',
    'FR': 'AB-123-CD',
    'GB': 'AB12 CDE',
    'TR': '34 ABC 123',
    'IN': 'MH02AB1234',
    'ID': 'B 1234 ABC',
    'TH': 'กข 1234',
    'VN': '51A-12345',
    'PH': 'ABC 1234',
    'CN': '京A12345',
    'JP': '品川 500 あ 1234',
    'KR': '123가4567',
    'SA': 'ABC 1234',
    'AE': 'A 12345',
    'NG': 'ABC 123 XY',
    'BR': 'ABC1D23',
    'MX': 'ABC-123-D',
}

# Language code → default country when no region tag is present
_LANG_TO_COUNTRY: dict[str, str] = {
    'ru': 'RU', 'uk': 'UA', 'kk': 'KZ', 'be': 'BY',
    'de': 'DE', 'fr': 'FR', 'en': 'GB', 'tr': 'TR',
    'hi': 'IN', 'id': 'ID', 'th': 'TH', 'vi': 'VN',
    'tl': 'PH', 'zh': 'CN', 'ja': 'JP', 'ko': 'KR',
    'ar': 'SA', 'pt': 'BR', 'az': 'AE', 'fa': 'AE',
}

_PLATE_RE = re.compile(r'^[\w\- ]{2,15}$', re.UNICODE)


def _plate_example(tg_lang_code: str | None) -> str:
    """Return a plate example string for the user's Telegram language_code."""
    if not tg_lang_code:
        return 'ABC-1234'
    parts = tg_lang_code.upper().split('-')
    # Try region tag first (e.g. "en-GB" → "GB")
    if len(parts) >= 2 and parts[1] in PLATE_EXAMPLES:
        return PLATE_EXAMPLES[parts[1]]
    # Fall back to language → country mapping
    country = _LANG_TO_COUNTRY.get(parts[0].lower())
    return PLATE_EXAMPLES.get(country, 'ABC-1234')
from bot.config import SUPPORT_CHAT_ID, SUPPORT_PHONE
from bot.db import queries
from bot.keyboards.client_kb import active_ride_client_kb, client_main_menu_kb
from bot.car_data import find_brand_suggestion, find_model_suggestion
from bot.keyboards.driver_kb import (
    active_order_kb,
    car_brand_kb,
    car_model_kb,
    car_suggestion_kb,
    driver_history_kb,
    driver_main_menu_kb,
    driver_order_detail_kb,
    driver_problem_kb,
    driver_wallet_kb,
    nopay_kb,
    sos_active_kb,
    sos_location_kb,
)
from bot.i18n import t
from bot.states import ClientStates, DriverStates
from bot.utils import (
    get_payment_label,
    get_status_label,
    dismiss_phone_keyboard,
    driver_skip_counters,
    order_notifications,
    safe_delete,
    send_or_edit,
    show_phone_request,
    validate_phone,
    PHONE_BTN_MANUAL,
)
from aiogram.types import ReplyKeyboardRemove

router = Router(name="driver")
logger = logging.getLogger(__name__)

DRIVER_MAX_SKIPS = 5


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _ulang(tg_id: int) -> str:
    user = await queries.get_user(tg_id)
    return (user["language"] if user and user["language"] else None) or "en"

async def _get_client_state(client_tg_id: int) -> FSMContext:
    key = StorageKey(
        bot_id=bot_instance.bot_id, chat_id=client_tg_id, user_id=client_tg_id,
    )
    return FSMContext(storage=bot_instance.storage, key=key)


async def _notify_order_taken_by_others(bot, order_id: int, skip_tg_id: int) -> None:
    if order_id not in order_notifications:
        return
    for tg_id, msg_id in list(order_notifications[order_id].items()):
        if tg_id == skip_tg_id:
            continue
        try:
            drv_user = await queries.get_user(tg_id)
            drv_lang = (drv_user["language"] if drv_user and drv_user["language"] else None) or "en"
            await bot.edit_message_text(
                chat_id=tg_id, message_id=msg_id,
                text=t("order_already_taken", drv_lang), parse_mode="HTML",
            )
        except Exception:
            pass
    del order_notifications[order_id]


async def _restore_active_order_view(
    bot, chat_id: int, state: FSMContext, order_id: int, driver_tg_id: int = 0
) -> None:
    order = await queries.get_order(order_id)
    if not order:
        return
    lang = await _ulang(driver_tg_id) if driver_tg_id else "en"
    await state.set_state(DriverStates.active_ride)
    client_user = await queries.get_user(order["client_tg_id"])
    client_name  = client_user["full_name"] if client_user else t("role_passenger", lang)
    client_phone = client_user["phone_number"] if client_user else "—"
    await send_or_edit(
        bot, chat_id, state,
        t("active_order_driver", lang,
            order_id=order["id"],
            client_name=client_name,
            client_phone=client_phone or "—",
            point_a=order["point_a"],
            point_b=order["point_b"],
            payment=get_payment_label(order["payment_method"], lang),
        ),
        active_order_kb(
            order_id,
            point_b=order["point_b"],
            payment_method=order["payment_method"],
            status=order["status"],
            point_b_lat=order["point_b_lat"],
            point_b_lon=order["point_b_lon"],
            lang=lang,
        ),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Registration — structured brand/model selection
# ═══════════════════════════════════════════════════════════════════════════════

# ── Step 1: brand keyboard ─────────────────────────────────────────────────────

@router.callback_query(
    F.data.func(lambda d: d.startswith("car_brand_") and d != "car_brand_manual"),
    StateFilter(DriverStates.choosing_car_brand),
)
async def car_brand_selected(callback: CallbackQuery, state: FSMContext) -> None:
    brand = callback.data.removeprefix("car_brand_")
    lang = await _ulang(callback.from_user.id)
    await state.update_data(car_brand=brand)
    await state.set_state(DriverStates.choosing_car_model)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_car_model", lang, brand=brand),
        car_model_kb(brand, lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data == "car_brand_manual", StateFilter(DriverStates.choosing_car_brand))
async def car_brand_manual(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    await state.set_state(DriverStates.registering_car_brand)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("driver_registration_start", lang), None,
    )
    await callback.answer()


@router.callback_query(F.data == "car_back_to_brands", StateFilter(DriverStates.choosing_car_model))
async def car_back_to_brands(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    await state.set_state(DriverStates.choosing_car_brand)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_car_brand", lang),
        car_brand_kb(lang=lang),
    )
    await callback.answer()


# ── Step 1b: manual brand text input ──────────────────────────────────────────

@router.message(StateFilter(DriverStates.registering_car_brand))
async def receive_car_brand(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    text = (message.text or "").strip()
    if not text:
        return
    lang = await _ulang(message.from_user.id)
    suggestion = find_brand_suggestion(text)
    if suggestion and suggestion.lower() != text.lower():
        await state.update_data(car_brand_entered=text, car_brand_suggestion=suggestion)
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("choose_car_brand", lang),
            car_suggestion_kb(suggestion, "b", lang=lang),
        )
    else:
        brand = suggestion or text
        await state.update_data(car_brand=brand)
        await state.set_state(DriverStates.choosing_car_model)
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("choose_car_model", lang, brand=brand),
            car_model_kb(brand, lang=lang),
        )


@router.callback_query(
    F.data.func(lambda d: d.startswith("car_ok_b_")),
    StateFilter(DriverStates.registering_car_brand),
)
async def car_confirm_brand_suggestion(callback: CallbackQuery, state: FSMContext) -> None:
    brand = callback.data.removeprefix("car_ok_b_")
    lang = await _ulang(callback.from_user.id)
    await state.update_data(car_brand=brand)
    await state.set_state(DriverStates.choosing_car_model)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_car_model", lang, brand=brand),
        car_model_kb(brand, lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data == "car_use_b", StateFilter(DriverStates.registering_car_brand))
async def car_use_entered_brand(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    brand = data.get("car_brand_entered", "")
    lang = await _ulang(callback.from_user.id)
    await state.update_data(car_brand=brand)
    await state.set_state(DriverStates.choosing_car_model)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_car_model", lang, brand=brand),
        car_model_kb(brand, lang=lang),
    )
    await callback.answer()


# ── Step 2: model keyboard ─────────────────────────────────────────────────────

@router.callback_query(
    F.data.func(lambda d: d.startswith("car_model_") and d != "car_model_manual"),
    StateFilter(DriverStates.choosing_car_model),
)
async def car_model_selected(callback: CallbackQuery, state: FSMContext) -> None:
    model = callback.data.removeprefix("car_model_")
    data = await state.get_data()
    brand = data.get("car_brand", "")
    car_brand = f"{brand} {model}".strip()
    await state.update_data(car_brand=car_brand)
    lang = await _ulang(callback.from_user.id)
    example = _plate_example(callback.from_user.language_code)
    await state.set_state(DriverStates.registering_car_number)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("enter_car_number", lang, car_brand=car_brand, example=example), None,
    )
    await callback.answer()


@router.callback_query(F.data == "car_model_manual", StateFilter(DriverStates.choosing_car_model))
async def car_model_manual(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    brand = data.get("car_brand", "")
    lang = await _ulang(callback.from_user.id)
    await state.set_state(DriverStates.registering_car_model)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("car_model_custom_prompt", lang, brand=brand), None,
    )
    await callback.answer()


# ── Step 2b: manual model text input ──────────────────────────────────────────

@router.message(StateFilter(DriverStates.registering_car_model))
async def receive_car_model(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    text = (message.text or "").strip()
    if not text:
        return
    data = await state.get_data()
    brand = data.get("car_brand", "")
    lang = await _ulang(message.from_user.id)
    suggestion = find_model_suggestion(brand, text)
    if suggestion and suggestion.lower() != text.lower():
        await state.update_data(car_model_entered=text, car_model_suggestion=suggestion)
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("car_model_custom_prompt", lang, brand=brand),
            car_suggestion_kb(suggestion, "m", lang=lang),
        )
    else:
        model = suggestion or text
        car_brand = f"{brand} {model}".strip()
        await state.update_data(car_brand=car_brand)
        example = _plate_example(message.from_user.language_code)
        await state.set_state(DriverStates.registering_car_number)
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("enter_car_number", lang, car_brand=car_brand, example=example), None,
        )


@router.callback_query(
    F.data.func(lambda d: d.startswith("car_ok_m_")),
    StateFilter(DriverStates.registering_car_model),
)
async def car_confirm_model_suggestion(callback: CallbackQuery, state: FSMContext) -> None:
    model = callback.data.removeprefix("car_ok_m_")
    data = await state.get_data()
    brand = data.get("car_brand", "")
    car_brand = f"{brand} {model}".strip()
    await state.update_data(car_brand=car_brand)
    lang = await _ulang(callback.from_user.id)
    example = _plate_example(callback.from_user.language_code)
    await state.set_state(DriverStates.registering_car_number)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("enter_car_number", lang, car_brand=car_brand, example=example), None,
    )
    await callback.answer()


@router.callback_query(F.data == "car_use_m", StateFilter(DriverStates.registering_car_model))
async def car_use_entered_model(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    brand = data.get("car_brand", "")
    model = data.get("car_model_entered", "")
    car_brand = f"{brand} {model}".strip()
    await state.update_data(car_brand=car_brand)
    lang = await _ulang(callback.from_user.id)
    example = _plate_example(callback.from_user.language_code)
    await state.set_state(DriverStates.registering_car_number)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("enter_car_number", lang, car_brand=car_brand, example=example), None,
    )
    await callback.answer()


@router.message(StateFilter(DriverStates.registering_car_number))
async def receive_car_number(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    car_number = message.text.strip() if message.text else ""
    data = await state.get_data()
    car_brand = data["car_brand"]
    lang = await _ulang(message.from_user.id)

    if not car_number or not _PLATE_RE.match(car_number):
        example = _plate_example(message.from_user.language_code)
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("invalid_plate_format", lang) + "\n\n" +
            t("enter_car_number", lang, car_brand=car_brand, example=example),
            None,
        )
        return

    user = await queries.get_user(message.from_user.id)
    if not user:
        await send_or_edit(message.bot, message.chat.id, state, "Введите /start", None)
        return

    driver_id = await queries.create_driver(user["id"], car_brand, car_number)
    await queries.set_user_driver_mode(message.from_user.id, True)

    reg_text = t("driver_registered", lang, car_brand=car_brand, car_number=car_number)

    # Notify support about new driver registration
    if SUPPORT_CHAT_ID:
        try:
            username = message.from_user.username or str(message.from_user.id)
            await message.bot.send_message(
                chat_id=SUPPORT_CHAT_ID,
                text=t("admin_new_driver", "en",
                       username=username,
                       tg_id=message.from_user.id,
                       car_brand=car_brand,
                       car_number=car_number),
                parse_mode="HTML",
            )
        except Exception as exc:
            logging.warning("Failed to notify support about new driver: %s", exc)

    # Check if phone collection needed
    if not user["phone_number"]:
        await send_or_edit(message.bot, message.chat.id, state, reg_text, None)
        await state.set_state(DriverStates.entering_phone)
        await show_phone_request(message.bot, message.chat.id, state)
    else:
        # Copy phone to driver record
        await queries.update_driver_phone(driver_id, user["phone_number"])
        await state.set_state(DriverStates.main_menu)
        await send_or_edit(
            message.bot, message.chat.id, state,
            reg_text + "\n\n" + t("driver_menu_offline", lang),
            driver_main_menu_kb(is_online=False, lang=lang),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# Online / Offline
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "go_online")
async def go_online(callback: CallbackQuery, state: FSMContext) -> None:
    # go_online button is removed from the bot; drivers must use the WebApp.
    # This handler remains for old cached messages that still have the button.
    lang = await _ulang(callback.from_user.id)
    await callback.answer(t("use_webapp_for_online", lang), show_alert=True)


@router.callback_query(F.data == "go_offline")
async def go_offline(callback: CallbackQuery, state: FSMContext) -> None:
    user   = await queries.get_user(callback.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    if not driver:
        await callback.answer("Ошибка")
        return
    lang = (user["language"] if user and user["language"] else None) or "en"
    await queries.set_driver_online(driver["id"], False)
    await state.set_state(DriverStates.main_menu)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("driver_menu_offline", lang), driver_main_menu_kb(is_online=False, lang=lang),
    )
    await callback.answer("🔴 Вы вышли с линии")


# ═══════════════════════════════════════════════════════════════════════════════
# Order acceptance
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("take_order_"))
async def take_order(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("take_order_"))

    user   = await queries.get_user(callback.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    if not driver:
        await callback.answer("Ошибка: водитель не найден", show_alert=True)
        return

    lang = (user["language"] if user and user["language"] else None) or "en"

    # Anti-fraud: driver already has active order
    existing = await queries.get_active_order_for_driver(driver["id"])
    if existing:
        await callback.answer(t("driver_already_has_order", lang), show_alert=True)
        return

    accepted = await queries.accept_order(order_id, driver["id"])
    if not accepted:
        try:
            await callback.message.edit_text(t("order_already_taken", lang), parse_mode="HTML")
        except TelegramBadRequest:
            pass
        await callback.answer(t("order_already_taken", lang), show_alert=True)
        return

    order = await queries.get_order(order_id)
    if not order:
        await callback.answer("Ошибка: заказ не найден", show_alert=True)
        return

    # Reset skip counter
    driver_skip_counters[driver["id"]] = 0

    # Edit notification message
    try:
        await callback.message.edit_text(t("order_taken_by_you", lang), parse_mode="HTML")
    except TelegramBadRequest:
        pass

    # Notify other drivers
    await _notify_order_taken_by_others(callback.bot, order_id, callback.from_user.id)

    # Get client info
    client_user  = await queries.get_user(order["client_tg_id"])
    client_name  = client_user["full_name"] if client_user else t("role_passenger", lang)
    client_phone = client_user["phone_number"] if client_user else "—"

    # Update driver's main UI
    await state.set_state(DriverStates.active_ride)
    await state.update_data(active_order_id=order_id)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("active_order_driver", lang,
            order_id=order["id"],
            client_name=client_name,
            client_phone=client_phone or "—",
            point_a=order["point_a"],
            point_b=order["point_b"],
            payment=get_payment_label(order["payment_method"], lang),
        ),
        active_order_kb(
            order_id,
            point_b=order["point_b"],
            payment_method=order["payment_method"],
            status=order["status"],
            point_b_lat=order["point_b_lat"],
            point_b_lon=order["point_b_lon"],
            lang=lang,
        ),
    )

    # Notify client — show active ride view with driver info and phone
    try:
        client_state = await _get_client_state(order["client_tg_id"])
        client_user_obj = await queries.get_user(order["client_tg_id"])
        client_lang = (client_user_obj["language"] if client_user_obj and client_user_obj["language"] else None) or "en"
        driver_phone = driver["phone_number"] or user["phone_number"] or "—"
        wallet = driver["crypto_wallet"] or ""
        active_text = t("active_ride_client", client_lang,
            driver_name=user["full_name"] or t("role_driver", client_lang),
            driver_phone=driver_phone,
            car_brand=driver["car_brand"],
            car_number=driver["car_number"],
            point_a=order["point_a"],
            point_b=order["point_b"],
            payment=get_payment_label(order["payment_method"], client_lang),
        )
        await send_or_edit(
            callback.bot, order["client_tg_id"], client_state,
            active_text,
            active_ride_client_kb(order_id, payment_method=order["payment_method"], wallet=wallet, lang=client_lang),
        )
        await client_state.set_state(ClientStates.ride_in_progress)
    except Exception as exc:
        logger.warning("Failed to notify client %s: %s", order["client_tg_id"], exc)

    await callback.answer("✅ Заказ принят!")


@router.callback_query(F.data.startswith("skip_order_"))
async def skip_order(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("skip_order_"))

    skip_drv_lang = await _ulang(callback.from_user.id)
    try:
        await callback.message.edit_text(t("order_skipped", skip_drv_lang), parse_mode="HTML")
    except TelegramBadRequest:
        pass

    if order_id in order_notifications:
        order_notifications[order_id].pop(callback.from_user.id, None)

    # Anti-fraud: track skip streak
    user   = await queries.get_user(callback.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    if driver:
        await queries.log_abuse(callback.from_user.id, "skip_order", f"order_id={order_id}")
        count = driver_skip_counters.get(driver["id"], 0) + 1
        driver_skip_counters[driver["id"]] = count
        if count >= DRIVER_MAX_SKIPS:
            skip_lang = (user["language"] if user and user["language"] else None) or "en"
            await queries.set_driver_online(driver["id"], False)
            driver_skip_counters[driver["id"]] = 0
            await state.set_state(DriverStates.main_menu)
            await send_or_edit(
                callback.bot, callback.message.chat.id, state,
                t("driver_auto_offline", skip_lang), driver_main_menu_kb(is_online=False, lang=skip_lang),
            )
            await callback.answer("🔴 Автоматически снят с линии", show_alert=True)
            return

    await callback.answer("⏭ Пропущено")


# ═══════════════════════════════════════════════════════════════════════════════
# Active ride — start, complete, cancel
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("start_trip_"))
async def start_trip(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("start_trip_"))
    await queries.update_order_status(order_id, "in_progress")

    order = await queries.get_order(order_id)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    # Update driver's UI (status changes, "Начать поездку" button disappears)
    user   = await queries.get_user(callback.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    lang   = (user["language"] if user and user["language"] else None) or "en"
    client_user  = await queries.get_user(order["client_tg_id"])
    client_name  = client_user["full_name"] if client_user else t("role_passenger", lang)
    client_phone = client_user["phone_number"] if client_user else "—"

    await state.set_state(DriverStates.active_ride)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("active_order_driver", lang,
            order_id=order["id"],
            client_name=client_name,
            client_phone=client_phone or "—",
            point_a=order["point_a"],
            point_b=order["point_b"],
            payment=get_payment_label(order["payment_method"], lang),
        ),
        active_order_kb(
            order_id,
            point_b=order["point_b"],
            payment_method=order["payment_method"],
            status="in_progress",
            point_b_lat=order["point_b_lat"],
            point_b_lon=order["point_b_lon"],
            lang=lang,
        ),
    )

    # Notify client that trip has started
    try:
        client_state = await _get_client_state(order["client_tg_id"])
        client_lang  = (client_user["language"] if client_user and client_user["language"] else None) or "en"
        driver_phone = driver["phone_number"] or (user["phone_number"] if user else "") or "—"
        wallet = driver["crypto_wallet"] or "" if driver else ""
        await send_or_edit(
            callback.bot, order["client_tg_id"], client_state,
            t("active_ride_client", client_lang,
                driver_name=(user["full_name"] if user else None) or t("role_driver", client_lang),
                driver_phone=driver_phone,
                car_brand=driver["car_brand"] if driver else "",
                car_number=driver["car_number"] if driver else "",
                point_a=order["point_a"],
                point_b=order["point_b"],
                payment=get_payment_label(order["payment_method"], client_lang),
            ),
            active_ride_client_kb(order_id, payment_method=order["payment_method"], wallet=wallet, lang=client_lang),
        )
        await client_state.set_state(ClientStates.ride_in_progress)
    except Exception as exc:
        logger.warning("Failed to notify client of trip start: %s", exc)

    await callback.answer("🚕 Поездка началась!")


async def _complete_order_flow(bot, chat_id: int, state: FSMContext, order_id: int) -> None:
    """Shared logic for both normal completion and crypto-confirmed completion."""
    await queries.update_order_status(order_id, "done")
    order = await queries.get_order(order_id)
    if order:
        try:
            client_state = await _get_client_state(order["client_tg_id"])
            c_user = await queries.get_user(order["client_tg_id"])
            c_lang = (c_user["language"] if c_user and c_user["language"] else None) or "en"
            await send_or_edit(bot, order["client_tg_id"], client_state, t("ride_done_client", c_lang), client_main_menu_kb(lang=c_lang))
            await client_state.set_state(ClientStates.main_menu)
        except Exception as exc:
            logger.warning("Failed to notify client on completion: %s", exc)

    # Keep driver online after completing — handled in calling handlers directly
    await state.set_state(DriverStates.online_waiting)


@router.callback_query(F.data.startswith("complete_order_"))
async def complete_order(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("complete_order_"))
    await queries.update_order_status(order_id, "done")

    order = await queries.get_order(order_id)
    if order:
        try:
            client_state = await _get_client_state(order["client_tg_id"])
            client_user_obj = await queries.get_user(order["client_tg_id"])
            client_lang = (client_user_obj["language"] if client_user_obj and client_user_obj["language"] else None) or "en"
            await send_or_edit(
                callback.bot, order["client_tg_id"], client_state,
                t("ride_done_client", client_lang), client_main_menu_kb(lang=client_lang),
            )
            await client_state.set_state(ClientStates.main_menu)
        except Exception as exc:
            logger.warning("Notify client on completion failed: %s", exc)

    user   = await queries.get_user(callback.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    lang   = (user["language"] if user and user["language"] else None) or "en"
    if driver:
        await queries.set_driver_online(driver["id"], True)

    await state.set_state(DriverStates.online_waiting)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("driver_menu_online", lang), driver_main_menu_kb(is_online=True, lang=lang),
    )
    await callback.answer("✅")


@router.callback_query(F.data.startswith("crypto_received_"))
async def crypto_received(callback: CallbackQuery, state: FSMContext) -> None:
    """Driver confirms they received the crypto payment → order done."""
    order_id = int(callback.data.removeprefix("crypto_received_"))
    await queries.update_order_status(order_id, "done")

    order = await queries.get_order(order_id)
    if order:
        try:
            client_state = await _get_client_state(order["client_tg_id"])
            client_user_obj = await queries.get_user(order["client_tg_id"])
            client_lang = (client_user_obj["language"] if client_user_obj and client_user_obj["language"] else None) or "en"
            await send_or_edit(
                callback.bot, order["client_tg_id"], client_state,
                t("ride_done_client", client_lang), client_main_menu_kb(lang=client_lang),
            )
            await client_state.set_state(ClientStates.main_menu)
        except Exception as exc:
            logger.warning("Notify client on crypto completion failed: %s", exc)

    user   = await queries.get_user(callback.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    lang   = (user["language"] if user and user["language"] else None) or "en"
    if driver:
        await queries.set_driver_online(driver["id"], True)

    await state.set_state(DriverStates.online_waiting)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("driver_menu_online", lang), driver_main_menu_kb(is_online=True, lang=lang),
    )
    await callback.answer("✅")


@router.callback_query(F.data.startswith("driver_cancel_"))
async def driver_cancel_order(callback: CallbackQuery, state: FSMContext) -> None:
    order_id  = int(callback.data.removeprefix("driver_cancel_"))
    driver_tg = callback.from_user.id

    order = await queries.get_order(order_id)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return

    # Mark this driver as having rejected the order so they won't receive it again
    await queries.add_order_rejection(order_id, driver_tg)

    # Put driver back online
    user   = await queries.get_user(driver_tg)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    lang   = (user["language"] if user and user["language"] else None) or "en"
    if driver:
        await queries.set_driver_online(driver["id"], True)

    await state.set_state(DriverStates.online_waiting)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("driver_menu_online", lang), driver_main_menu_kb(is_online=True, lang=lang),
    )
    await callback.answer("❌")

    # ── Notify client ──────────────────────────────────────────────────────
    try:
        client_user_obj = await queries.get_user(order["client_tg_id"])
        c_lang = (client_user_obj["language"] if client_user_obj and client_user_obj["language"] else None) or "en"
        await callback.bot.send_message(
            chat_id=order["client_tg_id"],
            text=t("driver_cancelled_searching", c_lang),
            parse_mode="HTML",
        )
    except Exception as exc:
        logger.warning("Failed to notify client of driver cancel: %s", exc)

    # ── Re-broadcast the order ─────────────────────────────────────────────
    # Reset order back to pending
    await queries.reset_order_to_pending(order_id)

    drivers = await queries.get_online_drivers_for_retry(order["client_tg_id"], order_id)

    try:
        client_state = await _get_client_state(order["client_tg_id"])

        client_user_obj = await queries.get_user(order["client_tg_id"])
        c_lang = (client_user_obj["language"] if client_user_obj and client_user_obj["language"] else None) or "en"

        if not drivers:
            # No one left — expire the order
            await queries.update_order_status(order_id, "expired")
            from bot.keyboards.client_kb import client_main_menu_kb as _cmk
            await send_or_edit(
                callback.bot, order["client_tg_id"], client_state,
                t("order_no_drivers_after_cancel", c_lang), _cmk(lang=c_lang),
            )
            await client_state.set_state(ClientStates.main_menu)
            return

        # Notify client that search is restarted
        from bot.keyboards.client_kb import waiting_for_driver_kb
        await send_or_edit(
            callback.bot, order["client_tg_id"], client_state,
            t("order_driver_cancelled_searching", c_lang,
                point_a=order["point_a"],
                point_b=order["point_b"],
                payment=get_payment_label(order["payment_method"], c_lang),
            ),
            waiting_for_driver_kb(lang=c_lang),
        )
        await client_state.set_state(ClientStates.waiting_for_driver)

        # Broadcast to remaining drivers
        price_line = f"💰 Стоимость: <b>{order['price']} ₽</b>" if order["price"] else t("price_negotiable", c_lang)
        from bot.keyboards.driver_kb import order_notification_kb
        if order_id not in order_notifications:
            order_notifications[order_id] = {}
        for drv in drivers:
            drv_lang = drv.get("language") or "en"
            notification_text = t("order_notification", drv_lang,
                order_id=order_id,
                point_a=order["point_a"],
                point_b=order["point_b"],
                payment=get_payment_label(order["payment_method"], drv_lang),
                price_line=price_line,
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
                logger.warning("Cannot re-notify driver %s: %s", drv["tg_id"], exc)

    except Exception as exc:
        logger.warning("Error during driver cancel re-broadcast: %s", exc)


# ═══════════════════════════════════════════════════════════════════════════════
# Problem reporting
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("driver_problem_"))
async def driver_problem_menu(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("driver_problem_"))
    lang = await _ulang(callback.from_user.id)
    await state.update_data(problem_order_id=order_id)
    await state.set_state(DriverStates.reporting_issue)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("driver_problem_menu", lang), driver_problem_kb(order_id, lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("dp_back_"))
async def dp_back(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("dp_back_"))
    await _restore_active_order_view(callback.bot, callback.message.chat.id, state, order_id, callback.from_user.id)
    await callback.answer()


@router.callback_query(F.data.startswith("dp_nopay_"))
async def dp_no_payment(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("dp_nopay_"))
    await queries.set_order_payment_issue(order_id)
    await queries.log_abuse(callback.from_user.id, "payment_issue", f"order_id={order_id}")

    order = await queries.get_order(order_id)
    if SUPPORT_CHAT_ID and order:
        driver_user  = await queries.get_user(callback.from_user.id)
        client_user  = await queries.get_user(order["client_tg_id"])
        try:
            await callback.bot.send_message(
                chat_id=SUPPORT_CHAT_ID,
                text=t("support_payment_issue", "en",
                    order_id=order_id,
                    driver_username=driver_user["username"] if driver_user else str(callback.from_user.id),
                    driver_phone=driver_user["phone_number"] or "—" if driver_user else "—",
                    client_username=client_user["username"] if client_user else str(order["client_tg_id"]),
                    client_phone=client_user["phone_number"] or "—" if client_user else "—",
                ),
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("Failed to notify support (payment issue): %s", exc)

    nopay_lang = await _ulang(callback.from_user.id)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("driver_problem_nopay_sent", nopay_lang), nopay_kb(order_id, lang=nopay_lang),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("dp_block_client_"))
async def dp_block_client(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("dp_block_client_"))
    order = await queries.get_order(order_id)
    if order:
        user = await queries.get_user(callback.from_user.id)
        driver = await queries.get_driver_by_user_id(user["id"]) if user else None
        if driver:
            # Block the client from this driver's perspective — record in abuse_log
            await queries.log_abuse(
                order["client_tg_id"], "blocked_by_driver",
                f"driver_tg_id={callback.from_user.id} order_id={order_id}",
            )
    await _restore_active_order_view(callback.bot, callback.message.chat.id, state, order_id, callback.from_user.id)
    await callback.answer("🚫 Клиент добавлен в список нарушителей")


@router.callback_query(F.data.startswith("dp_sos_"))
async def dp_sos(callback: CallbackQuery, state: FSMContext) -> None:
    if callback.data.startswith("dp_sos_ok_"):
        # "All OK" pressed
        order_id = int(callback.data.removeprefix("dp_sos_ok_"))
        await queries.update_order_status(order_id, "accepted")  # back to accepted from incident
        await _restore_active_order_view(callback.bot, callback.message.chat.id, state, order_id, callback.from_user.id)
        sos_ok_lang = await _ulang(callback.from_user.id)
        await callback.answer(t("driver_sos_ok", sos_ok_lang))
        return

    order_id = int(callback.data.removeprefix("dp_sos_"))
    await state.update_data(sos_order_id=order_id)
    await queries.update_order_status(order_id, "incident")
    await queries.log_abuse(callback.from_user.id, "sos", f"order_id={order_id}")

    # Send SOS to support NOW (without waiting for location)
    order = await queries.get_order(order_id)
    if SUPPORT_CHAT_ID and order:
        driver_user = await queries.get_user(callback.from_user.id)
        client_user = await queries.get_user(order["client_tg_id"])
        dt_str = datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")
        try:
            await callback.bot.send_message(
                chat_id=SUPPORT_CHAT_ID,
                text=t("support_sos", "en",
                    username=callback.from_user.username or str(callback.from_user.id),
                    tg_id=callback.from_user.id,
                    order_id=order_id,
                    client_username=client_user["username"] if client_user else str(order["client_tg_id"]),
                    client_phone=client_user["phone_number"] or "—" if client_user else "—",
                    dt=dt_str,
                ),
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.error("FAILED to send SOS to support: %s", exc)

    # Ask for location via ReplyKeyboard
    sos_lang = await _ulang(callback.from_user.id)
    data = await state.get_data()
    old = data.get("bot_message_id")
    if old:
        await safe_delete(callback.bot, callback.message.chat.id, old)
    await state.update_data(bot_message_id=None)

    msg = await callback.bot.send_message(
        chat_id=callback.message.chat.id,
        text=t("driver_sos_prompt", sos_lang),
        reply_markup=sos_location_kb(lang=sos_lang),
        parse_mode="HTML",
    )
    await state.update_data(sos_kb_msg_id=msg.message_id)
    await state.set_state(DriverStates.waiting_sos_location)
    await callback.answer()


@router.message(StateFilter(DriverStates.waiting_sos_location), F.location)
async def receive_sos_location(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)

    data = await state.get_data()
    order_id = data.get("sos_order_id", 0)

    # Forward location to support
    if SUPPORT_CHAT_ID:
        try:
            await message.bot.send_location(
                chat_id=SUPPORT_CHAT_ID,
                latitude=message.location.latitude,
                longitude=message.location.longitude,
            )
            await message.bot.send_message(
                chat_id=SUPPORT_CHAT_ID,
                text=f"📍 Геолокация SOS — заказ #{order_id} — @{message.from_user.username or message.from_user.id}",
            )
        except Exception as exc:
            logger.error("Failed to forward SOS location: %s", exc)

    # Remove location keyboard
    sos_kb_msg = data.get("sos_kb_msg_id")
    if sos_kb_msg:
        await safe_delete(message.bot, message.chat.id, sos_kb_msg)
    rm = await message.bot.send_message(
        chat_id=message.chat.id, text="✅", reply_markup=ReplyKeyboardRemove()
    )
    await safe_delete(message.bot, message.chat.id, rm.message_id)
    await state.update_data(sos_kb_msg_id=None, bot_message_id=None)

    # Show "SOS sent" with "All OK" button
    sos_lang = await _ulang(message.from_user.id)
    await state.set_state(DriverStates.active_ride)
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("driver_sos_sent", sos_lang), sos_active_kb(order_id, lang=sos_lang),
    )


@router.message(StateFilter(DriverStates.waiting_sos_location))
async def sos_location_ignore(message: Message, state: FSMContext) -> None:
    """User sent something other than location during SOS."""
    await safe_delete(message.bot, message.chat.id, message.message_id)


@router.callback_query(F.data.startswith("dp_support_"))
async def dp_support(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    data = await state.get_data()
    order_id = data.get("problem_order_id", 0)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("driver_support_menu", lang, phone=SUPPORT_PHONE or "—"),
        driver_problem_kb(order_id, lang=lang),
    )
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# Crypto wallet
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "driver_wallet")
async def driver_wallet_view(callback: CallbackQuery, state: FSMContext) -> None:
    user   = await queries.get_user(callback.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    if not driver:
        await callback.answer("Вы не зарегистрированы как водитель")
        return
    lang   = (user["language"] if user and user["language"] else None) or "en"
    wallet = driver["crypto_wallet"]
    text = t("driver_wallet_set", lang, wallet=wallet) if wallet else t("driver_wallet_none", lang)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state, text, driver_wallet_kb(has_wallet=bool(wallet), lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data == "driver_wallet_edit")
async def driver_wallet_edit(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _ulang(callback.from_user.id)
    await state.set_state(DriverStates.entering_wallet)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state, t("driver_wallet_prompt", lang), None,
    )
    await callback.answer()


@router.message(StateFilter(DriverStates.entering_wallet))
async def receive_wallet(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    wallet = (message.text or "").strip()

    user   = await queries.get_user(message.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    if driver:
        await queries.update_driver_wallet(driver["id"], wallet)

    wallet_lang = await _ulang(message.from_user.id)
    await state.set_state(DriverStates.main_menu)
    is_online = bool(driver["is_online"]) if driver else False
    menu_text = t("driver_menu_online", wallet_lang) if is_online else t("driver_menu_offline", wallet_lang)
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("driver_wallet_saved", wallet_lang) + "\n\n" + menu_text,
        driver_main_menu_kb(is_online, lang=wallet_lang),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# History
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "driver_history")
async def driver_history(callback: CallbackQuery, state: FSMContext) -> None:
    user   = await queries.get_user(callback.from_user.id)
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    if not driver:
        await callback.answer("Ошибка: водитель не найден")
        return

    orders = await queries.get_driver_orders(driver["id"])
    today  = await queries.get_driver_trips_today(driver["id"])
    month  = await queries.get_driver_trips_month(driver["id"])

    hist_lang = (user["language"] if user and user["language"] else None) or "en"
    text = t("driver_history_list", hist_lang, today_trips=today, month_trips=month)
    if not orders:
        text = t("no_history_driver", hist_lang) + "\n\n" + text

    await state.set_state(DriverStates.viewing_history)
    await send_or_edit(callback.bot, callback.message.chat.id, state, text, driver_history_kb(orders, lang=hist_lang))
    await callback.answer()


@router.callback_query(F.data.startswith("driver_order_"))
async def driver_order_detail(callback: CallbackQuery, state: FSMContext) -> None:
    order_id = int(callback.data.removeprefix("driver_order_"))
    order = await queries.get_order(order_id)
    if not order:
        await callback.answer("Заказ не найден", show_alert=True)
        return
    detail_lang = await _ulang(callback.from_user.id)
    text = t("order_detail", detail_lang,
        order_id=order["id"],
        point_a=order["point_a"],
        point_b=order["point_b"],
        payment=get_payment_label(order["payment_method"], detail_lang),
        created_at=str(order["created_at"])[:16],
        status=get_status_label(order["status"], detail_lang),
    )
    await send_or_edit(callback.bot, callback.message.chat.id, state, text, driver_order_detail_kb(lang=detail_lang))
    await callback.answer()
