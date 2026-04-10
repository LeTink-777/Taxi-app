"""
Common handlers: /start, city selection, phone collection,
mode switching, universal back buttons, WebApp data.
"""
import json
import logging

from aiogram import Router, F
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery

from bot import geocoder
from bot.geocoder import GeocoderError
from bot.db import queries
from bot.keyboards.client_kb import city_results_kb, client_main_menu_kb, currency_kb, language_kb, profile_kb
from bot.i18n import LANGUAGES, t
from bot.keyboards.driver_kb import driver_main_menu_kb
from bot.pricing import LANG_TO_CURRENCY
from bot.nav import show_client_main_menu
from bot.states import ClientStates, DriverStates
from bot.utils import (
    ALL_PHONE_MANUAL_BTNS,
    dismiss_phone_keyboard,
    get_payment_label,
    safe_delete,
    send_or_edit,
    show_phone_request,
    validate_phone,
)

router = Router(name="common")
logger = logging.getLogger(__name__)



# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_lang(tg_id: int) -> str:
    """Return the user's stored language code, defaulting to 'en'."""
    user = await queries.get_user(tg_id)
    return (user["language"] if user and user["language"] else None) or "en"


async def _show_client_menu(bot, chat_id: int, state: FSMContext, text: str, tg_id: int) -> None:
    await show_client_main_menu(bot, chat_id, state, tg_id, default_text=text)


async def _show_driver_menu(
    bot, chat_id: int, state: FSMContext, is_online: bool, lang: str = "en"
) -> None:
    await state.set_state(DriverStates.online_waiting if is_online else DriverStates.main_menu)
    msg = t("driver_menu_online", lang) if is_online else t("driver_menu_offline", lang)
    await send_or_edit(bot, chat_id, state, msg, driver_main_menu_kb(is_online, lang=lang))


async def _finish_phone(
    bot, chat_id: int, state: FSMContext, tg_id: int, phone: str
) -> None:
    """Save phone, dismiss keyboard, then route to the correct menu."""
    await queries.update_user_phone(tg_id, phone)

    user = await queries.get_user(tg_id)
    if user and user["is_driver"]:
        driver = await queries.get_driver_by_user_id(user["id"])
        if driver:
            await queries.update_driver_phone(driver["id"], phone)

    await dismiss_phone_keyboard(bot, chat_id, state)

    user = await queries.get_user(tg_id)
    lang = (user["language"] if user and user["language"] else None) or "en"

    data = await state.get_data()
    phone_return = data.get("phone_return", "")

    # Onboarding new users: go directly to client menu (driver role hidden)
    if phone_return == "onboarding" and not (user and user["is_driver"]):
        await _show_client_menu(bot, chat_id, state, t("client_menu", lang), tg_id)
        return

    if user and user["is_driver"]:
        driver = await queries.get_driver_by_user_id(user["id"])
        is_online = bool(driver["is_online"]) if driver else False
        await _show_driver_menu(bot, chat_id, state, is_online, lang)
    else:
        await _show_client_menu(bot, chat_id, state, t("client_menu", lang), tg_id)


async def _after_city_saved(
    bot, chat_id: int, state: FSMContext, tg_id: int, city_name: str
) -> None:
    """Route after city is saved, depending on the context stored in FSM."""
    data = await state.get_data()
    city_return = data.get("city_return", "onboarding")

    user = await queries.get_user(tg_id)
    lang = (user["language"] if user and user["language"] else None) or "en"

    if city_return == "client_profile":
        blocklist = await queries.get_blocklist(tg_id)
        profile_text = t(
            "profile_text", lang,
            full_name=user["full_name"] or "—",
            username=user["username"] or "—",
            phone=user["phone_number"] or "—",
            city=user["city_name"] or "—",
            default_payment=get_payment_label(user["default_payment"] or "", lang),
        )
        await state.set_state(ClientStates.viewing_profile)
        await send_or_edit(
            bot, chat_id, state,
            t("city_changed", lang, city_name=city_name) + "\n\n" + profile_text,
            profile_kb(has_blocklist=bool(blocklist), lang=lang),
        )
        return

    if city_return == "driver_menu":
        driver = await queries.get_driver_by_user_id(user["id"]) if user else None
        is_online = bool(driver["is_online"]) if driver else False
        await send_or_edit(
            bot, chat_id, state,
            t("city_changed", lang, city_name=city_name), None,
        )
        await _show_driver_menu(bot, chat_id, state, is_online, lang)
        return

    # Onboarding: check phone, then route
    if user and not user["phone_number"]:
        if user["is_driver"]:
            await state.set_state(DriverStates.entering_phone)
        else:
            await state.set_state(ClientStates.entering_phone)
        await state.update_data(phone_return="onboarding")
        await show_phone_request(bot, chat_id, state, lang=lang)
        return

    if user and user["is_driver"]:
        driver = await queries.get_driver_by_user_id(user["id"])
        is_online = bool(driver["is_online"]) if driver else False
        await _show_driver_menu(bot, chat_id, state, is_online, lang)
    else:
        await _show_client_menu(bot, chat_id, state, t("client_menu", lang), tg_id)


# ═══════════════════════════════════════════════════════════════════════════════
# /start
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)

    tg_id    = message.from_user.id
    username = message.from_user.username or ""
    fullname = message.from_user.full_name or ""

    user, is_new = await queries.get_or_create_user(tg_id, username, fullname)

    # Preserve bot_message_id across state clear
    data = await state.get_data()
    bot_msg_id  = data.get("bot_message_id")
    phone_kb_id = data.get("phone_kb_msg_id")
    await state.clear()
    if phone_kb_id:
        await safe_delete(message.bot, message.chat.id, phone_kb_id)
    if bot_msg_id:
        await state.update_data(bot_message_id=bot_msg_id)

    lang = (user["language"] if user and user["language"] else None) or "en"

    # ── Anti-fraud: check block ────────────────────────────────────────────
    blocked, until = await queries.is_user_blocked(tg_id)
    if blocked:
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("user_blocked", lang, until=until), None,
        )
        return

    # ── Language selection (new users only) ───────────────────────────────
    if is_new:
        tg_lang = (message.from_user.language_code or "en").split("-")[0].lower()
        suggested = tg_lang if tg_lang in LANGUAGES else "en"
        await state.set_state(ClientStates.choosing_language)
        await state.update_data(suggested_lang=suggested)
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("choose_language", suggested),
            language_kb(),
        )
        return

    # ── City required (onboarding step 1) ────────────────────────────────
    if not user["city_name"]:
        await state.update_data(city_return="onboarding")
        if user["is_driver"]:
            await state.set_state(DriverStates.entering_city)
        else:
            await state.set_state(ClientStates.entering_city)
        await send_or_edit(message.bot, message.chat.id, state, t("enter_city", lang), None)
        return

    # ── Phone required (onboarding step 2) ────────────────────────────────
    if not user["phone_number"]:
        if user["is_driver"]:
            await state.set_state(DriverStates.entering_phone)
        else:
            await state.set_state(ClientStates.entering_phone)
        await state.update_data(phone_return="onboarding")
        await show_phone_request(message.bot, message.chat.id, state, lang=lang)
        return

    # ── Route to correct menu ─────────────────────────────────────────────
    if user["is_driver"]:
        driver = await queries.get_driver_by_user_id(user["id"])
        is_online = bool(driver["is_online"]) if driver else False
        await _show_driver_menu(message.bot, message.chat.id, state, is_online, lang)
    else:
        txt = t("welcome_new", lang) if is_new else t("client_menu", lang)
        await _show_client_menu(message.bot, message.chat.id, state, txt, tg_id)


# ═══════════════════════════════════════════════════════════════════════════════
# Language selection
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("lang_pick_"))
async def lang_pick(callback: CallbackQuery, state: FSMContext) -> None:
    """Handles language selection from both onboarding and profile flows."""
    lang_code = callback.data.removeprefix("lang_pick_")
    if lang_code not in LANGUAGES:
        await callback.answer("Unknown language", show_alert=True)
        return

    tg_id = callback.from_user.id
    # Save language FIRST so all subsequent messages use the new language
    await queries.update_user_language(tg_id, lang_code)
    await callback.answer(t("language_saved", lang_code))

    data = await state.get_data()
    lang_return = data.get("lang_return", "onboarding")

    if lang_return == "profile":
        user = await queries.get_user(tg_id)
        blocklist = await queries.get_blocklist(tg_id)
        profile_text = t(
            "profile_text", lang_code,
            full_name=user["full_name"] or "—",
            username=user["username"] or "—",
            phone=user["phone_number"] or "—",
            city=user["city_name"] or "—",
            default_payment=get_payment_label(user["default_payment"] or "", lang_code),
        )
        await state.set_state(ClientStates.viewing_profile)
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            t("language_saved_confirm", lang_code) + "\n\n" + profile_text,
            profile_kb(has_blocklist=bool(blocklist), lang=lang_code),
        )
        return

    # Onboarding: always show currency selection after language
    await state.set_state(ClientStates.choosing_currency)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_currency", lang_code),
        currency_kb(lang=lang_code),
    )


@router.callback_query(F.data == "change_language")
async def change_language(callback: CallbackQuery, state: FSMContext) -> None:
    """Language change from profile — shows the language picker."""
    lang = await _get_lang(callback.from_user.id)
    await state.update_data(lang_return="profile")
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_language", lang),
        language_kb(),
    )
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# Currency selection
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "change_currency")
async def change_currency(callback: CallbackQuery, state: FSMContext) -> None:
    """Currency change from profile."""
    lang = await _get_lang(callback.from_user.id)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_currency", lang),
        currency_kb(lang=lang),
    )
    await callback.answer()


@router.callback_query(F.data == "currency_show_all")
async def currency_show_all(callback: CallbackQuery, state: FSMContext) -> None:
    """Show full currency list."""
    lang = await _get_lang(callback.from_user.id)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("choose_currency", lang),
        currency_kb(lang=lang, show_all=True),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("currency_pick_"))
async def currency_pick(callback: CallbackQuery, state: FSMContext) -> None:
    """Handles currency selection from both onboarding and profile flows."""
    currency_code = callback.data.removeprefix("currency_pick_")
    tg_id = callback.from_user.id
    lang  = await _get_lang(tg_id)

    await queries.update_user_currency(tg_id, currency_code)
    await callback.answer(t("currency_selected", lang, currency=currency_code))

    data = await state.get_data()
    current = await state.get_state()

    # Onboarding flow: proceed to city selection
    if current == ClientStates.choosing_currency.state:
        user = await queries.get_user(tg_id)
        if not user or not user["city_name"]:
            await state.update_data(city_return="onboarding")
            await state.set_state(ClientStates.entering_city)
            await send_or_edit(
                callback.bot, callback.message.chat.id, state,
                t("enter_city", lang), None,
            )
        elif not user["phone_number"]:
            await state.set_state(ClientStates.entering_phone)
            await show_phone_request(callback.bot, callback.message.chat.id, state, lang=lang)
        else:
            await _show_client_menu(
                callback.bot, callback.message.chat.id, state,
                t("client_menu", lang), tg_id,
            )
        return

    # Profile flow: show updated profile
    user = await queries.get_user(tg_id)
    if user:
        blocklist = await queries.get_blocklist(tg_id)
        profile_text = t(
            "profile_text", lang,
            full_name=user["full_name"] or "—",
            username=user["username"] or "—",
            phone=user["phone_number"] or "—",
            city=user["city_name"] or "—",
            default_payment=get_payment_label(user["default_payment"] or "", lang),
        )
        await state.set_state(ClientStates.viewing_profile)
        await send_or_edit(
            callback.bot, callback.message.chat.id, state,
            profile_text,
            profile_kb(has_blocklist=bool(blocklist), lang=lang),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# City selection — shared for ClientStates and DriverStates
# ═══════════════════════════════════════════════════════════════════════════════

_CITY_ENTRY_STATES  = (ClientStates.entering_city,  DriverStates.entering_city)
_CITY_CHOOSE_STATES = (ClientStates.choosing_city,  DriverStates.choosing_city)


@router.message(StateFilter(*_CITY_ENTRY_STATES, *_CITY_CHOOSE_STATES))
async def receive_city_query(message: Message, state: FSMContext) -> None:
    """User typed a city name — search Nominatim and show results."""
    await safe_delete(message.bot, message.chat.id, message.message_id)
    query_text = (message.text or "").strip()
    if not query_text:
        return

    tg_id = message.from_user.id
    lang  = await _get_lang(tg_id)

    current = await state.get_state()
    data    = await state.get_data()
    city_return = data.get("city_return", "onboarding")

    _client_entry_states = {ClientStates.entering_city.state, ClientStates.choosing_city.state}
    if current in _client_entry_states:
        await state.set_state(ClientStates.choosing_city)
    else:
        await state.set_state(DriverStates.choosing_city)
    await state.update_data(city_return=city_return)

    try:
        results = await geocoder.search_city(query_text)
    except GeocoderError:
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("city_geocoder_error", lang), None,
        )
        if current in _client_entry_states:
            await state.set_state(ClientStates.entering_city)
        else:
            await state.set_state(DriverStates.entering_city)
        return

    if not results:
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("city_not_found", lang), None,
        )
        return

    await state.update_data(city_results=results)
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("city_results", lang),
        city_results_kb(results),
    )


@router.callback_query(
    F.data.startswith("city_pick_"),
    StateFilter(*_CITY_CHOOSE_STATES),
)
async def city_pick(callback: CallbackQuery, state: FSMContext) -> None:
    """User selected a city from the results."""
    idx = int(callback.data.removeprefix("city_pick_"))
    data = await state.get_data()
    results: list = data.get("city_results", [])

    if idx >= len(results):
        _u = await queries.get_user(callback.from_user.id)
        _lang = (_u["language"] if _u and _u["language"] else None) or "en"
        await callback.answer(t("city_not_found", _lang), show_alert=True)
        return

    r = results[idx]
    await queries.update_user_city(callback.from_user.id, r["name"], r["lat"], r["lon"])
    await callback.answer()
    await _after_city_saved(
        callback.bot, callback.message.chat.id, state,
        callback.from_user.id, r["name"],
    )


# ── Change city from profile / driver menu ────────────────────────────────────

@router.callback_query(F.data == "change_city_client")
async def change_city_client(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _get_lang(callback.from_user.id)
    await state.update_data(city_return="client_profile")
    await state.set_state(ClientStates.entering_city)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("enter_city", lang), None,
    )
    await callback.answer()


@router.callback_query(F.data == "change_city_driver")
async def change_city_driver(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _get_lang(callback.from_user.id)
    await state.update_data(city_return="driver_menu")
    await state.set_state(DriverStates.entering_city)
    await send_or_edit(
        callback.bot, callback.message.chat.id, state,
        t("enter_city", lang), None,
    )
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# Phone collection — shared for ClientStates and DriverStates
# ═══════════════════════════════════════════════════════════════════════════════

_PHONE_STATES = (ClientStates.entering_phone, DriverStates.entering_phone)
_PHONE_MANUAL_STATES = (ClientStates.entering_phone_manual, DriverStates.entering_phone_manual)


@router.message(StateFilter(*_PHONE_STATES), F.contact)
async def receive_contact(message: Message, state: FSMContext) -> None:
    """User shared contact from Telegram."""
    await safe_delete(message.bot, message.chat.id, message.message_id)
    phone = message.contact.phone_number
    if not phone.startswith("+"):
        phone = "+" + phone
    await _finish_phone(message.bot, message.chat.id, state, message.from_user.id, phone)


@router.message(StateFilter(*_PHONE_STATES), F.text.in_(ALL_PHONE_MANUAL_BTNS))
async def switch_to_manual_phone(message: Message, state: FSMContext) -> None:
    """User tapped 'Enter manually' button."""
    await safe_delete(message.bot, message.chat.id, message.message_id)
    await dismiss_phone_keyboard(message.bot, message.chat.id, state)

    current = await state.get_state()
    if current == str(DriverStates.entering_phone):
        await state.set_state(DriverStates.entering_phone_manual)
    else:
        await state.set_state(ClientStates.entering_phone_manual)

    lang = await _get_lang(message.from_user.id)
    await send_or_edit(
        message.bot, message.chat.id, state,
        t("phone_manual_prompt", lang), None,
    )


@router.message(StateFilter(*_PHONE_STATES))
async def phone_prompt_ignore(message: Message, state: FSMContext) -> None:
    """Catch-all for unexpected input while waiting for phone."""
    await safe_delete(message.bot, message.chat.id, message.message_id)


@router.message(StateFilter(*_PHONE_MANUAL_STATES))
async def receive_manual_phone(message: Message, state: FSMContext) -> None:
    await safe_delete(message.bot, message.chat.id, message.message_id)
    ok, phone = validate_phone(message.text or "")
    if not ok:
        lang = await _get_lang(message.from_user.id)
        await send_or_edit(
            message.bot, message.chat.id, state,
            t("phone_invalid", lang), None,
        )
        return
    await _finish_phone(message.bot, message.chat.id, state, message.from_user.id, phone)


# ═══════════════════════════════════════════════════════════════════════════════
# Universal back buttons
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data == "back_to_client_menu")
async def back_to_client_menu(callback: CallbackQuery, state: FSMContext) -> None:
    lang = await _get_lang(callback.from_user.id)
    await _show_client_menu(
        callback.bot, callback.message.chat.id, state,
        t("client_menu", lang), callback.from_user.id,
    )
    await callback.answer()


@router.callback_query(F.data == "back_to_driver_menu")
async def back_to_driver_menu(callback: CallbackQuery, state: FSMContext) -> None:
    user   = await queries.get_user(callback.from_user.id)
    lang   = (user["language"] if user and user["language"] else None) or "en"
    driver = await queries.get_driver_by_user_id(user["id"]) if user else None
    is_online = bool(driver["is_online"]) if driver else False
    await _show_driver_menu(callback.bot, callback.message.chat.id, state, is_online, lang)
    await callback.answer()


# ═══════════════════════════════════════════════════════════════════════════════
# WebApp data
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.web_app_data)
async def handle_webapp_data(message: Message, state: FSMContext) -> None:
    """
    Receives JSON sent by the WebApp via Telegram.sendData().
    Expected payload shapes:

        { "type": "order_placed", "order_id": 123 }
        { "type": "order_cancelled", "order_id": 123 }
        { "type": "driver_online", "is_online": true }
    """
    tg_id = message.from_user.id
    await message.delete()

    try:
        data = json.loads(message.web_app_data.data)
    except (ValueError, TypeError):
        logger.warning("WebApp sent invalid JSON from tg_id=%s", tg_id)
        return

    event_type = data.get("type")
    logger.info("WebApp event %r from tg_id=%s: %s", event_type, tg_id, data)

    user = await queries.get_user(tg_id)
    if not user:
        return

    if event_type == "order_placed":
        await show_client_main_menu(message.bot, message.chat.id, state, tg_id)

    elif event_type == "order_cancelled":
        await show_client_main_menu(message.bot, message.chat.id, state, tg_id)

    elif event_type == "driver_online":
        driver = await queries.get_driver_by_user_id(user["id"])
        if driver:
            lang = (user["language"] if user and user["language"] else None) or "en"
            is_online = bool(data.get("is_online", driver["is_online"]))
            await _show_driver_menu(message.bot, message.chat.id, state, is_online, lang)

    else:
        if user["is_driver"]:
            lang   = (user["language"] if user and user["language"] else None) or "en"
            driver = await queries.get_driver_by_user_id(user["id"])
            is_online = bool(driver["is_online"]) if driver else False
            await _show_driver_menu(message.bot, message.chat.id, state, is_online, lang)
        else:
            await show_client_main_menu(message.bot, message.chat.id, state, tg_id)
