from urllib.parse import quote

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.config import WEBAPP_URL
from bot.i18n import t


def driver_main_menu_kb(is_online: bool = False, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    # "Go online" is now handled exclusively through the WebApp (requires geolocation)
    builder.row(InlineKeyboardButton(text=t("open_app_driver", lang), web_app=WebAppInfo(url=WEBAPP_URL)))
    if is_online:
        builder.row(InlineKeyboardButton(text="🔴 " + t("go_offline", lang), callback_data="go_offline"))
    builder.row(InlineKeyboardButton(text=t("my_trips", lang),           callback_data="driver_history"))
    builder.row(InlineKeyboardButton(text=t("btn_crypto_wallet", lang),  callback_data="driver_wallet"))
    builder.row(InlineKeyboardButton(text="🏙️ " + t("change_city", lang), callback_data="change_city_driver"))
    builder.row(InlineKeyboardButton(text=t("btn_switch_client", lang),  callback_data="switch_to_client"))
    return builder.as_markup()


def order_notification_kb(order_id: int, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=t("btn_take_order", lang), callback_data=f"take_order_{order_id}"),
        InlineKeyboardButton(text=t("btn_skip", lang),       callback_data=f"skip_order_{order_id}"),
    )
    return builder.as_markup()


def active_order_kb(
    order_id: int,
    point_b: str = "",
    payment_method: str = "",
    status: str = "accepted",
    point_b_lat: float | None = None,
    point_b_lon: float | None = None,
    lang: str = "en",
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if status == "accepted":
        builder.row(InlineKeyboardButton(
            text=t("btn_start_trip", lang), callback_data=f"start_trip_{order_id}",
        ))
    builder.row(InlineKeyboardButton(
        text=t("btn_complete_trip", lang), callback_data=f"complete_order_{order_id}",
    ))
    if payment_method == "crypto":
        builder.row(InlineKeyboardButton(
            text=t("btn_crypto_received", lang), callback_data=f"crypto_received_{order_id}",
        ))
    builder.row(InlineKeyboardButton(
        text=t("btn_write_client", lang), callback_data=f"driver_write_{order_id}",
    ))
    # Map deeplinks — prefer coordinates, fall back to text
    if point_b_lat and point_b_lon:
        builder.row(
            InlineKeyboardButton(
                text="🗺️ 2ГИС",
                url=f"https://2gis.ru/routeSearch/rsType/car/to/{point_b_lon},{point_b_lat}",
            ),
            InlineKeyboardButton(
                text="🗺️ Яндекс",
                url=f"https://yandex.ru/maps/?rtext=~{point_b_lat},{point_b_lon}&rtt=auto",
            ),
        )
    elif point_b:
        enc = quote(point_b)
        builder.row(
            InlineKeyboardButton(
                text="🗺️ 2ГИС",
                url=f"https://2gis.ru/routeSearch/rsType/car/to/{enc}",
            ),
            InlineKeyboardButton(
                text="🗺️ Яндекс",
                url=f"https://yandex.ru/maps/?rtext=~{enc}&rtt=auto",
            ),
        )
    builder.row(InlineKeyboardButton(
        text=t("btn_order_problems", lang), callback_data=f"driver_problem_{order_id}",
    ))
    builder.row(InlineKeyboardButton(
        text=t("btn_cancel_order", lang), callback_data=f"driver_cancel_{order_id}",
    ))
    return builder.as_markup()


def driver_problem_kb(order_id: int, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=t("btn_nopay", lang), callback_data=f"dp_nopay_{order_id}",
    ))
    builder.row(InlineKeyboardButton(
        text=t("btn_sos", lang), callback_data=f"dp_sos_{order_id}",
    ))
    builder.row(InlineKeyboardButton(
        text=t("support", lang), callback_data=f"dp_support_{order_id}",
    ))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data=f"dp_back_{order_id}"))
    return builder.as_markup()


def nopay_kb(order_id: int, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=t("btn_block_client", lang), callback_data=f"dp_block_client_{order_id}",
    ))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data=f"dp_back_{order_id}"))
    return builder.as_markup()


def sos_active_kb(order_id: int, lang: str = "en") -> InlineKeyboardMarkup:
    """Keyboard shown after SOS is triggered."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=t("btn_sos_ok", lang), callback_data=f"dp_sos_ok_{order_id}",
    ))
    return builder.as_markup()


def sos_location_kb(lang: str = "en") -> "ReplyKeyboardMarkup":
    from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t("btn_send_location", lang), request_location=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def driver_history_kb(orders: list, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for order in orders:
        emoji = "✔️" if order["status"] == "done" else "❌"
        builder.row(InlineKeyboardButton(
            text=f"{emoji} {order['point_a']} → {order['point_b']}",
            callback_data=f"driver_order_{order['id']}",
        ))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="back_to_driver_menu"))
    return builder.as_markup()


def driver_order_detail_kb(lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="driver_history"))
    return builder.as_markup()


def driver_wallet_kb(has_wallet: bool = False, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    text = t("btn_wallet_edit", lang) if has_wallet else t("btn_wallet_add", lang)
    builder.row(InlineKeyboardButton(text=text, callback_data="driver_wallet_edit"))
    builder.row(InlineKeyboardButton(text=t("btn_back", lang), callback_data="back_to_driver_menu"))
    return builder.as_markup()


def write_cancel_driver_kb(order_id: int, lang: str = "en") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=t("btn_cancel", lang), callback_data=f"cancel_write_driver_{order_id}",
    ))
    return builder.as_markup()


def car_brand_kb(lang: str = "en") -> InlineKeyboardMarkup:
    from bot.car_data import CAR_BRANDS
    builder = InlineKeyboardBuilder()
    row: list[InlineKeyboardButton] = []
    for i, brand in enumerate(CAR_BRANDS):
        row.append(InlineKeyboardButton(text=brand, callback_data=f"car_brand_{brand}"))
        if len(row) == 3:
            builder.row(*row)
            row = []
    if row:
        builder.row(*row)
    builder.row(InlineKeyboardButton(
        text=t("btn_car_brand_manual", lang),
        callback_data="car_brand_manual",
    ))
    return builder.as_markup()


def car_model_kb(brand: str, lang: str = "en") -> InlineKeyboardMarkup:
    from bot.car_data import CAR_MODELS
    models = CAR_MODELS.get(brand, [])
    builder = InlineKeyboardBuilder()
    row: list[InlineKeyboardButton] = []
    for model in models:
        row.append(InlineKeyboardButton(text=model, callback_data=f"car_model_{model}"))
        if len(row) == 3:
            builder.row(*row)
            row = []
    if row:
        builder.row(*row)
    builder.row(InlineKeyboardButton(
        text=t("btn_car_model_manual", lang),
        callback_data="car_model_manual",
    ))
    builder.row(InlineKeyboardButton(
        text="◀️ " + t("btn_back", lang),
        callback_data="car_back_to_brands",
    ))
    return builder.as_markup()


def car_suggestion_kb(suggestion: str, kind: str, lang: str = "en") -> InlineKeyboardMarkup:
    """kind = 'b' (brand) or 'm' (model)."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text=t("car_suggestion", lang, suggestion=suggestion),
        callback_data=f"car_ok_{kind}_{suggestion}",
    ))
    builder.row(InlineKeyboardButton(
        text=t("car_use_entered", lang),
        callback_data=f"car_use_{kind}",
    ))
    return builder.as_markup()
