from datetime import datetime, timedelta

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.config import WEBAPP_URL
from bot.i18n import LANGUAGES, t
from bot.utils import PAYMENT_LABELS, STATUS_LABELS, get_payment_label
from bot.pricing import TOP_CURRENCIES, _CURRENCIES, LANG_TO_CURRENCY


def language_kb() -> InlineKeyboardMarkup:
    """30-language selector, 2 buttons per row."""
    builder = InlineKeyboardBuilder()
    items = list(LANGUAGES.items())
    for i in range(0, len(items), 2):
        row = []
        for code, (flag, name) in items[i:i + 2]:
            row.append(InlineKeyboardButton(
                text=f"{flag} {name}",
                callback_data=f"lang_pick_{code}",
            ))
        builder.row(*row)
    return builder.as_markup()


def currency_kb(lang: str = "en", show_all: bool = False) -> InlineKeyboardMarkup:
    """Currency selector keyboard.
    First page: top-15 currencies (2 per row) + 'Other currency' button.
    show_all=True: all currencies (2 per row).
    The language-suggested currency is shown first with a ✅ prefix.
    """
    suggested = LANG_TO_CURRENCY.get(lang, "USD")
    builder = InlineKeyboardBuilder()
    codes = list(_CURRENCIES.keys()) if show_all else TOP_CURRENCIES

    # Put suggested currency first (only on first page)
    if not show_all and suggested in codes:
        codes = [suggested] + [c for c in codes if c != suggested]

    for i in range(0, len(codes), 2):
        row = []
        for code in codes[i:i + 2]:
            symbol, _ = _CURRENCIES.get(code, ("", 0))
            label = f"✅ {symbol} {code}" if (not show_all and code == suggested) else f"{symbol} {code}"
            row.append(InlineKeyboardButton(
                text=label,
                callback_data=f"currency_pick_{code}",
            ))
        builder.row(*row)
    if not show_all:
        builder.row(InlineKeyboardButton(
            text=t("other_currency", lang),
            callback_data="currency_show_all",
        ))
    return builder.as_markup()


def order_type_kb(lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t("btn_city_ride", lang),  callback_data="order_type_city"))
    builder.row(InlineKeyboardButton(text=t("btn_intercity", lang),  callback_data="order_type_intercity"))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang),       callback_data="back_to_client_menu"))
    return builder.as_markup()


def intercity_city_results_kb(results: list, which: str, lang: str = "en") -> InlineKeyboardMarkup:
    """which = 'from' | 'to'"""
    builder = InlineKeyboardBuilder()
    for i, r in enumerate(results):
        builder.row(InlineKeyboardButton(
            text=r["name"][:64],
            callback_data=f"ic_city_{which}_{i}",
        ))
    builder.row(InlineKeyboardButton(text=t("btn_cancel", lang), callback_data="ic_cancel_flow"))
    return builder.as_markup()


def date_picker_kb(lang: str = "en") -> InlineKeyboardMarkup:
    now = datetime.now()
    labels = [
        (f"{t('btn_today', lang)} ({now.strftime('%d.%m')})",                              "ic_date_0"),
        (f"{t('btn_tomorrow', lang)} ({(now + timedelta(days=1)).strftime('%d.%m')})",     "ic_date_1"),
        (f"{t('btn_day_after', lang)} ({(now + timedelta(days=2)).strftime('%d.%m')})",    "ic_date_2"),
    ]
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=labels[0][0], callback_data=labels[0][1]),
        InlineKeyboardButton(text=labels[1][0], callback_data=labels[1][1]),
    )
    builder.row(InlineKeyboardButton(text=labels[2][0], callback_data=labels[2][1]))
    builder.row(InlineKeyboardButton(text=t("btn_manual_input", lang), callback_data="ic_date_manual"))
    builder.row(InlineKeyboardButton(text=t("btn_cancel", lang),       callback_data="ic_cancel_flow"))
    return builder.as_markup()


def skip_address_kb(lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t("btn_skip", lang),   callback_data="ic_skip_address_to"))
    builder.row(InlineKeyboardButton(text=t("btn_cancel", lang), callback_data="ic_cancel_flow"))
    return builder.as_markup()


def confirm_intercity_kb(lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=t("btn_confirm", lang), callback_data="ic_confirm"),
        InlineKeyboardButton(text=t("btn_cancel", lang),  callback_data="ic_cancel_flow"),
    )
    return builder.as_markup()


def city_results_kb(results: list) -> InlineKeyboardMarkup:
    """Inline keyboard with up to 5 city choices."""
    builder = InlineKeyboardBuilder()
    for i, r in enumerate(results):
        builder.row(InlineKeyboardButton(
            text=r["name"][:64],
            callback_data=f"city_pick_{i}",
        ))
    return builder.as_markup()


def address_results_kb(results: list, point: str, lang: str = "en") -> InlineKeyboardMarkup:
    """Inline keyboard with geocoded address choices + manual fallback.
    `point` is 'a' or 'b'.
    """
    builder = InlineKeyboardBuilder()
    for i, r in enumerate(results):
        builder.row(InlineKeyboardButton(
            text=r["name"][:64],
            callback_data=f"addr_{point}_{i}",
        ))
    builder.row(InlineKeyboardButton(
        text=t("btn_manual_address", lang),
        callback_data=f"addr_{point}_manual",
    ))
    builder.row(InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data="cancel_order_flow",
    ))
    return builder.as_markup()


def active_order_main_menu_kb(order_id: int, lang: str = "en") -> InlineKeyboardMarkup:
    """Main menu shown when client has an active order."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t("btn_my_order", lang),      callback_data=f"view_active_order_{order_id}"))
    builder.row(InlineKeyboardButton(text=t("btn_i_am_home", lang),     callback_data=f"client_done_{order_id}"))
    builder.row(InlineKeyboardButton(text=t("btn_cancel_order", lang),  callback_data=f"cancel_active_order_direct_{order_id}"))
    builder.row(InlineKeyboardButton(text=t("btn_order_problems", lang), callback_data=f"client_problem_{order_id}"))
    return builder.as_markup()


def client_main_menu_kb(lang: str = "en", is_driver: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t("btn_open_map", lang),    web_app=WebAppInfo(url=WEBAPP_URL)))
    builder.row(InlineKeyboardButton(text=t("order_new", lang),       callback_data="order_new"))
    builder.row(InlineKeyboardButton(text=t("history", lang),         callback_data="history_client"))
    builder.row(InlineKeyboardButton(text=t("profile", lang),         callback_data="profile"))
    return builder.as_markup()


def role_select_kb(lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t("role_passenger", lang), callback_data="role_select_client"))
    return builder.as_markup()


def payment_kb(default: str | None = None, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for key in PAYMENT_LABELS:
        prefix = "✅ " if key == default else ""
        builder.row(InlineKeyboardButton(text=f"{prefix}{get_payment_label(key, lang)}", callback_data=f"payment_{key}"))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="cancel_order_flow"))
    return builder.as_markup()


def confirm_order_kb(lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=t("btn_confirm", lang), callback_data="confirm_order"),
        InlineKeyboardButton(text=t("btn_cancel", lang),  callback_data="cancel_order_flow"),
    )
    return builder.as_markup()


def waiting_for_driver_kb(lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t("btn_cancel_order", lang), callback_data="cancel_active_order"))
    return builder.as_markup()


def active_ride_client_kb(
    order_id: int,
    payment_method: str = "",
    wallet: str = "",
    lang: str = "en",
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=t("btn_write_driver", lang),
        callback_data=f"client_write_{order_id}",
    ))
    if payment_method == "crypto":
        if wallet:
            builder.row(InlineKeyboardButton(
                text="💰 Telegram Wallet", url="https://t.me/wallet",
            ))
            builder.row(InlineKeyboardButton(
                text="📋 " + t("btn_my_order", lang),
                callback_data=f"show_wallet_{order_id}",
            ))
            builder.row(InlineKeyboardButton(
                text="✅ " + t("pay_crypto", lang),
                callback_data=f"crypto_paid_{order_id}",
            ))
        else:
            builder.row(InlineKeyboardButton(
                text="⚠️ " + t("btn_nopay", lang),
                callback_data="no_wallet_noop",
            ))
    builder.row(InlineKeyboardButton(
        text=t("btn_i_am_home", lang),
        callback_data=f"client_done_{order_id}",
    ))
    builder.row(InlineKeyboardButton(
        text=t("btn_order_problems", lang),
        callback_data=f"client_problem_{order_id}",
    ))
    return builder.as_markup()


def client_problem_kb(order_id: int, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=t("btn_driver_not_arrived", lang),
        callback_data=f"cp_noshow_{order_id}",
    ))
    builder.row(InlineKeyboardButton(
        text=t("btn_driver_rude", lang),
        callback_data=f"cp_rude_{order_id}",
    ))
    builder.row(InlineKeyboardButton(
        text=t("btn_other", lang),
        callback_data=f"cp_other_{order_id}",
    ))
    builder.row(InlineKeyboardButton(
        text=t("support", lang),
        callback_data=f"cp_support_{order_id}",
    ))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data=f"cp_back_{order_id}"))
    return builder.as_markup()


def history_kb(orders: list, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for order in orders:
        emoji = {"pending":"⏳","accepted":"✅","in_progress":"🚕","done":"✔️","cancelled":"❌"}.get(
            order["status"], "❓"
        )
        builder.row(InlineKeyboardButton(
            text=f"{emoji} {order['point_a']} → {order['point_b']}",
            callback_data=f"history_order_{order['id']}",
        ))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="back_to_client_menu"))
    return builder.as_markup()


def order_detail_kb(
    order_id: int, can_repeat: bool = False, driver_id: int | None = None, lang: str = "en"
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if can_repeat:
        builder.row(InlineKeyboardButton(
            text=t("btn_repeat_trip", lang), callback_data=f"repeat_order_{order_id}",
        ))
    if driver_id:
        builder.row(InlineKeyboardButton(
            text=t("btn_block_driver", lang), callback_data=f"block_driver_{driver_id}",
        ))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="history_client"))
    return builder.as_markup()


def profile_kb(has_blocklist: bool = False, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🏙️ " + t("change_city", lang), callback_data="change_city_client"))
    builder.row(InlineKeyboardButton(text=t("btn_default_payment", lang), callback_data="set_default_payment"))
    builder.row(InlineKeyboardButton(text=t("change_language", lang),     callback_data="change_language"))
    builder.row(InlineKeyboardButton(text=t("choose_currency", lang),     callback_data="change_currency"))
    if has_blocklist:
        builder.row(InlineKeyboardButton(text=t("btn_blocklist", lang), callback_data="view_blocklist"))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="back_to_client_menu"))
    return builder.as_markup()


def blocklist_kb(blocked_drivers: list, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for drv in blocked_drivers:
        name = drv["full_name"] or drv["username"] or t("role_driver", lang)
        builder.row(InlineKeyboardButton(
            text=f"🔓 {name} ({drv['car_brand']} · {drv['car_number']})",
            callback_data=f"unblock_{drv['blocked_driver_id']}",
        ))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="profile"))
    return builder.as_markup()


def default_payment_kb(current: str | None = None, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for key in PAYMENT_LABELS:
        prefix = "✅ " if key == current else ""
        builder.row(InlineKeyboardButton(
            text=f"{prefix}{get_payment_label(key, lang)}", callback_data=f"set_payment_{key}",
        ))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="profile"))
    return builder.as_markup()


def write_cancel_kb(order_id: int, role: str, lang: str = "en") -> InlineKeyboardMarkup:
    """Cancel button shown while composing a message."""
    builder = InlineKeyboardBuilder()
    cb = f"cancel_write_driver_{order_id}" if role == "driver" else f"cancel_write_client_{order_id}"
    builder.row(InlineKeyboardButton(text=t("btn_cancel", lang), callback_data=cb))
    return builder.as_markup()
