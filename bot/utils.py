import logging
import re
from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

logger = logging.getLogger(__name__)

# ── In-memory trackers ────────────────────────────────────────────────────────
# order_id -> {driver_tg_id -> notification_message_id}
order_notifications: dict[int, dict[int, int]] = {}

# driver_id -> consecutive skips without accepting
driver_skip_counters: dict[int, int] = {}

# ── Phone UI ──────────────────────────────────────────────────────────────────
# Keep legacy constants for any code that still imports them directly.
PHONE_BTN_SHARE  = "📱 Поделиться номером из Telegram"
PHONE_BTN_MANUAL = "✏️ Ввести вручную"
_PHONE_RE = re.compile(r"^\+?[\d\s\-()+]{7,20}$")

# Pre-compute the full set of all "manual entry" button translations so that the
# aiogram filter can match the button regardless of the user's language.
def _build_manual_texts() -> frozenset[str]:
    from bot.i18n import t, LANGUAGES
    return frozenset(t("phone_manual_btn", lang) for lang in LANGUAGES)

ALL_PHONE_MANUAL_BTNS: frozenset[str] = _build_manual_texts()


def validate_phone(text: str) -> tuple[bool, str]:
    """Returns (is_valid, cleaned). Accepts +7..., 8..., +38... etc."""
    cleaned = text.strip()
    digits = re.sub(r"\D", "", cleaned)
    if 7 <= len(digits) <= 15 and _PHONE_RE.match(cleaned):
        return True, cleaned
    return False, ""


def phone_reply_kb(lang: str = "en") -> ReplyKeyboardMarkup:
    """Build phone-collection ReplyKeyboard with button text in the user's language."""
    from bot.i18n import t
    return ReplyKeyboardMarkup(
        keyboard=[[
            KeyboardButton(text=t("phone_share_btn", lang), request_contact=True),
            KeyboardButton(text=t("phone_manual_btn", lang)),
        ]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


# ── Labels (i18n-aware) ────────────────────────────────────────────────────────

def get_payment_label(method: str, lang: str = "ru") -> str:
    """Return localised payment method label."""
    from bot.i18n import t
    key = f"payment_label_{method}"
    result = t(key, lang)
    # If key not found, t() returns the key itself — fall back to raw method
    return result if result != key else method


def get_status_label(status: str, lang: str = "ru") -> str:
    """Return localised order status label."""
    from bot.i18n import t
    key = f"status_{status}"
    result = t(key, lang)
    return result if result != key else status


def get_status_active_label(status: str, lang: str = "ru") -> str:
    """Return localised active-order status label (shown to client while waiting)."""
    from bot.i18n import t
    key = f"status_active_{status}"
    result = t(key, lang)
    return result if result != key else get_status_label(status, lang)


# Legacy dicts kept for backward-compatibility with any code not yet migrated.
PAYMENT_LABELS: dict[str, str] = {
    "cash":   "Наличные 💵",
    "bank":   "Банковский перевод 🏦",
    "crypto": "USDT 💵",
    "stars":  "Telegram Stars ⭐",
    "card":   "Карта 💳",
}

STATUS_LABELS: dict[str, str] = {
    "pending":    "⏳ Ожидает водителя",
    "accepted":   "✅ Водитель назначен",
    "in_progress":"🚕 Водитель везёт тебя",
    "done":       "✔️ Завершена",
    "cancelled":  "❌ Отменена",
    "incident":   "🆘 Инцидент",
}

STATUS_ACTIVE_LABELS: dict[str, str] = {
    "pending":     "🔍 Ищем водителя...",
    "accepted":    "🚗 Водитель едет к тебе",
    "in_progress": "🚕 Водитель везёт тебя",
}

# ── All UI texts (DEPRECATED — use t(key, lang) from bot.i18n) ────────────────
# Kept for backward compatibility during migration. New code must use t().
TEXTS: dict[str, str] = {
    # Onboarding
    "welcome_new": (
        "👋 Добро пожаловать в <b>TaxiBot</b>!\n\n"
        "Локальный сервис такси — без комиссий и агрегаторов."
    ),
    "welcome_back": "С возвращением! Выберите действие:",

    # Phone collection
    "phone_prompt": (
        "📱 <b>Укажи номер телефона для связи</b>\n\n"
        "Можешь поделиться номером из Telegram или ввести другой вручную."
    ),
    "phone_manual_prompt": (
        "✏️ Введи номер телефона:\n\n"
        "<i>Примеры: +79001234567, 89001234567, +380991234567</i>"
    ),
    "phone_invalid": (
        "❌ Неверный формат. Попробуй ещё раз.\n\n"
        "<i>Примеры: +79001234567, 89001234567, +380991234567</i>"
    ),
    "phone_saved": "✅ Номер телефона сохранён!",
    "no_username_warning": (
        "⚠️ У тебя не установлен username в Telegram.\n"
        "Это может затруднить связь с другими участниками."
    ),

    # City selection
    "enter_city": (
        "🏙️ <b>Выбор города</b>\n\n"
        "В каком городе ты находишься?\n\n"
        "Введи название города:"
    ),
    "city_results": "🏙️ Выбери город из списка:",
    "city_not_found": (
        "🔍 Город не найден. Попробуй ввести иначе:\n\n"
        "<i>Например: Усолье-Сибирское, Иркутск, Ангарск</i>"
    ),
    "city_geocoder_error": (
        "⚠️ Сервис поиска временно недоступен.\n\nВведи название города снова:"
    ),
    "city_changed": "✅ Город изменён на <b>{city_name}</b>",

    # Address geocoding
    "address_results_a": "📍 Выбери адрес подачи или введи другой:",
    "address_results_b": "🏁 Выбери адрес назначения или введи другой:",
    "address_not_found": (
        "🔍 Адрес не найден. Попробуй ввести иначе\n"
        "или нажми «Ввести вручную»:"
    ),
    "geocoder_unavailable": (
        "⚠️ Сервис поиска временно недоступен.\n"
        "Введи адрес вручную:"
    ),

    # Client menu
    "client_menu": "🚖 <b>Режим клиента</b>\n\nЧто хотите сделать?",

    # Order flow
    "enter_point_a": (
        "📍 Введите <b>адрес подачи</b> (точка А):\n\n"
        "<i>Например: ул. Ленина, 5</i>"
    ),
    "enter_point_b": (
        "🏁 Введите <b>адрес назначения</b> (точка Б):\n\n"
        "<i>Например: Железнодорожный вокзал</i>"
    ),
    "choose_payment": "💳 Выберите <b>способ оплаты</b>:",
    "choose_payment_no_price": (
        "💳 Выберите <b>способ оплаты</b>:\n\n"
        "<i>💰 Цена будет уточнена у водителя</i>"
    ),
    "route_price_header": (
        "🗺 <b>Маршрут</b>\n\n"
        "📍 Откуда: <b>{point_a}</b>\n"
        "🏁 Куда: <b>{point_b}</b>\n\n"
        "📏 Расстояние: <b>{distance_km} км</b>\n"
        "⏱ Время в пути: <b>~{duration_min} мин</b>\n"
        "💰 Стоимость: <b>{price} ₽</b>{surge_note}\n\n"
        "💳 Выберите <b>способ оплаты</b>:"
    ),
    "confirm_order": (
        "📋 <b>Подтверждение заказа</b>\n\n"
        "📍 Откуда: <b>{point_a}</b>\n"
        "🏁 Куда: <b>{point_b}</b>\n"
        "💳 Оплата: <b>{payment}</b>\n"
        "{price_line}\n"
        "Всё верно?"
    ),
    "order_placed": (
        "⏳ <b>Заказ размещён!</b>\n\n"
        "Ищем свободного водителя...\n\n"
        "📍 {point_a}\n🏁 {point_b}\n💳 {payment}"
    ),
    "no_drivers_available": (
        "😔 <b>Нет доступных водителей</b>\n\n"
        "В данный момент все водители офлайн.\nЗаказ отменён — попробуйте позже."
    ),
    "order_cancelled_by_client": "❌ Заказ отменён.",
    "order_cancelled_by_driver": "❌ <b>Водитель отменил поездку.</b>\n\nПопробуйте заказать снова.",
    "order_driver_cancelled_searching": (
        "🔄 <b>Водитель отменил поездку.</b>\n\n"
        "Ищем другого водителя...\n\n"
        "📍 {point_a}\n🏁 {point_b}\n💳 {payment}"
    ),
    "order_no_drivers_after_cancel": (
        "😔 <b>Свободных водителей больше нет.</b>\n\n"
        "Заказ отменён — попробуйте позже."
    ),
    "ride_done_client": "✅ <b>Поездка завершена!</b>\n\nСпасибо, что воспользовались TaxiBot!",

    # Active ride — client view
    "active_ride_client": (
        "🚕 <b>Поездка в процессе</b>\n\n"
        "👤 Водитель: <b>{driver_name}</b>\n"
        "📞 Телефон: <b>{driver_phone}</b>\n"
        "🚗 {car_brand} · <code>{car_number}</code>\n\n"
        "📍 {point_a} → 🏁 {point_b}\n"
        "💳 Оплата: {payment}"
    ),

    # Stars payment
    "stars_invoice_title":       "Оплата поездки",
    "stars_invoice_description": "От: {point_a}\nДо: {point_b}",
    "stars_waiting_payment": (
        "⭐ <b>Оплата через Telegram Stars</b>\n\n"
        "Счёт на <b>{stars} Stars</b> отправлен.\n"
        "Нажмите кнопку оплаты выше, чтобы завершить оплату.\n\n"
        "📍 {point_a} → 🏁 {point_b}"
    ),
    "stars_payment_received": (
        "⭐ <b>Оплата Stars получена!</b>\n\n"
        "Ищем свободного водителя...\n\n"
        "📍 {point_a}\n🏁 {point_b}"
    ),
    "stars_driver_notify": (
        "⭐ Оплата Stars подтверждена Telegram."
    ),

    # Crypto payment
    "crypto_info": (
        "₿ <b>Оплата криптовалютой</b>\n\n"
        "Оплата совершается только внутри экосистемы Telegram.\n"
        "Сторонние сервисы не используются.\n\n"
        "Кошелёк водителя:\n<code>{wallet}</code>"
    ),
    "crypto_no_wallet": (
        "₿ <b>Оплата криптовалютой</b>\n\n"
        "⚠️ Водитель не указал адрес кошелька.\n"
        "Свяжитесь с водителем для уточнения деталей."
    ),
    "crypto_paid_client": "✅ Подтверждение оплаты отправлено водителю.",
    "crypto_paid_driver": (
        "💰 <b>Клиент подтвердил оплату криптой!</b>\n\nПроверь свой кошелёк."
    ),

    # History
    "no_history_client":    "📋 У вас пока нет поездок.",
    "history_list_client":  "📋 <b>История поездок</b>\n\nВыберите поездку:",
    "order_detail": (
        "📋 <b>Поездка #{order_id}</b>\n\n"
        "📍 Откуда: <b>{point_a}</b>\n"
        "🏁 Куда: <b>{point_b}</b>\n"
        "💳 Оплата: <b>{payment}</b>\n"
        "📅 Дата: <b>{created_at}</b>\n"
        "🔖 Статус: <b>{status}</b>"
    ),

    # Profile
    "profile": (
        "👤 <b>Профиль</b>\n\n"
        "Имя: <b>{full_name}</b>\n"
        "Username: @{username}\n"
        "Телефон: <b>{phone}</b>\n"
        "Город: <b>{city}</b>\n"
        "Оплата по умолчанию: <b>{default_payment}</b>"
    ),
    "set_default_payment": "💳 Выберите новый <b>способ оплаты по умолчанию</b>:",
    "blocklist_empty": (
        "🚫 <b>Блок-лист пуст</b>\n\n"
        "Вы можете заблокировать водителя через историю поездок."
    ),
    "blocklist_list": (
        "🚫 <b>Блок-лист</b>\n\nНажмите на водителя, чтобы разблокировать его:"
    ),
    "driver_blocked":   "🚫 Водитель добавлен в блок-лист.",
    "driver_unblocked": "✅ Водитель удалён из блок-листа.",

    # Driver registration
    "driver_registration_start": (
        "🚗 <b>Регистрация водителя</b>\n\n"
        "Введите <b>марку автомобиля</b>:\n<i>Например: Toyota, Hyundai, Lada</i>"
    ),
    "enter_car_number": (
        "🚗 Марка: <b>{car_brand}</b>\n\n"
        "Введите <b>государственный номер</b>:\n<i>Например: А123БВ78</i>"
    ),
    "driver_registered": "✅ <b>Регистрация завершена!</b>\n\n🚗 {car_brand} · <code>{car_number}</code>",

    # Driver menu
    "driver_menu_offline": (
        "🚗 <b>Режим водителя</b>\n\nСтатус: 🔴 <b>Офлайн</b>\n\n"
        "Выйдите на линию, чтобы принимать заказы."
    ),
    "driver_menu_online": (
        "🚗 <b>Режим водителя</b>\n\nСтатус: 🟢 <b>Онлайн</b>\n\nОжидаю заказы..."
    ),

    # Order notifications (driver receives)
    "order_notification": (
        "🚕 <b>Новый заказ #{order_id}</b>\n\n"
        "📍 Откуда: <b>{point_a}</b>\n"
        "🏁 Куда: <b>{point_b}</b>\n"
        "💳 Оплата: <b>{payment}</b>\n"
        "{price_line}"
    ),
    "order_already_taken": "❌ Этот заказ уже взят другим водителем.",
    "order_skipped":       "⏭ Заказ пропущен.",
    "order_taken_by_you":  "✅ Заказ принят! Детали в главном меню.",

    # Active order — driver view
    "active_order_driver": (
        "🚕 <b>Активный заказ #{order_id}</b>\n\n"
        "👤 Клиент: <b>{client_name}</b>\n"
        "📞 Телефон клиента: <b>{client_phone}</b>\n"
        "📍 Откуда: <b>{point_a}</b>\n"
        "🏁 Куда: <b>{point_b}</b>\n"
        "💳 Оплата: <b>{payment}</b>"
    ),
    "ride_done_driver": "✅ <b>Поездка завершена!</b> Вы снова онлайн.",

    # Driver history
    "no_history_driver":  "📋 У вас пока нет поездок.",
    "driver_history_list": (
        "📋 <b>Мои поездки</b>\n\n"
        "Сегодня: <b>{today_trips}</b> поездок\nЗа месяц: <b>{month_trips}</b> поездок"
    ),

    # Driver crypto wallet
    "driver_wallet_set": (
        "💰 <b>Криптовалютный кошелёк</b>\n\nТекущий адрес:\n<code>{wallet}</code>"
    ),
    "driver_wallet_none": (
        "💰 <b>Криптовалютный кошелёк</b>\n\n"
        "Адрес не установлен. Клиенты не смогут платить криптой."
    ),
    "driver_wallet_prompt": "💰 Введи адрес кошелька <b>Telegram Wallet</b>:",
    "driver_wallet_saved":  "✅ Адрес кошелька сохранён!",

    # Messaging
    "write_prompt_driver": "✉️ <b>Сообщение клиенту</b>\n\nВведи текст:",
    "write_prompt_client": "✉️ <b>Сообщение водителю</b>\n\nВведи текст:",
    "message_delivered":   "✅ Сообщение доставлено",
    "message_from_driver": "💬 <b>Сообщение от водителя:</b>\n\n{text}",
    "message_from_client": "💬 <b>Сообщение от клиента:</b>\n\n{text}",
    "write_cancel":        "✏️ Отправка отменена.",

    # Driver problems
    "driver_problem_menu": "⚠️ <b>Проблемы с заказом</b>\n\nВыбери тип:",
    "driver_problem_nopay_sent": (
        "❌ <b>Проблема с оплатой зафиксирована.</b>\n\nСообщение отправлено в поддержку."
    ),
    "driver_sos_prompt": (
        "🆘 <b>Экстренная ситуация</b>\n\n"
        "Нажми кнопку ниже, чтобы отправить геолокацию в поддержку.\n"
        "Нажми «Всё в порядке», если угрозы нет."
    ),
    "driver_sos_sent": (
        "🆘 <b>SOS отправлен!</b>\n\nПомощь уже в пути.\n"
        "Нажми «Всё в порядке», когда ситуация разрешится."
    ),
    "driver_sos_ok": "✅ Статус инцидента снят.",
    "driver_support_menu": (
        "📞 <b>Связь с поддержкой</b>\n\nТелефон: <b>{phone}</b>"
    ),

    # Client problems
    "client_problem_menu": "⚠️ <b>Проблемы с заказом</b>\n\nВыбери тип:",
    "client_problem_noshow": (
        "⏰ <b>Водитель не приехал.</b>\n\nЗаказ отменён, уведомление отправлено в поддержку."
    ),
    "client_problem_rude_done": (
        "⚠️ <b>Жалоба принята.</b>\n\nВодитель заблокирован и уведомлена поддержка."
    ),
    "client_problem_other_prompt": "📝 Опиши проблему подробнее:",
    "client_problem_other_sent":   "✅ Жалоба отправлена в поддержку.",
    "client_support_menu": (
        "📞 <b>Связь с поддержкой</b>\n\nТелефон: <b>{phone}</b>"
    ),

    # Support alerts (sent to SUPPORT_CHAT_ID)
    "support_sos": (
        "🆘 <b>SOS ОТ ВОДИТЕЛЯ!</b>\n\n"
        "👤 @{username} (ID: {tg_id})\n"
        "🚗 Заказ #{order_id}\n"
        "👥 Клиент: @{client_username}\n"
        "📞 {client_phone}\n"
        "🕐 {dt}"
    ),
    "support_payment_issue": (
        "❌ <b>ПРОБЛЕМА С ОПЛАТОЙ</b>\n\n"
        "🚗 Заказ #{order_id}\n"
        "👤 Водитель: @{driver_username} · {driver_phone}\n"
        "👥 Клиент: @{client_username} · {client_phone}"
    ),
    "support_report_driver": (
        "⚠️ <b>ЖАЛОБА НА ВОДИТЕЛЯ</b>\n\n"
        "🚗 Заказ #{order_id}\n"
        "👤 Водитель: @{driver_username}\n"
        "👥 Клиент: @{client_username}\n"
        "📝 {reason}"
    ),
    "support_custom_issue": (
        "📝 <b>ОБРАЩЕНИЕ КЛИЕНТА</b>\n\n"
        "🚗 Заказ #{order_id}\n"
        "👥 Клиент: @{client_username}\n"
        "📝 {text}"
    ),
    "support_driver_noshow": (
        "⏰ <b>ВОДИТЕЛЬ НЕ ПРИЕХАЛ</b>\n\n"
        "🚗 Заказ #{order_id}\n"
        "👤 Водитель: @{driver_username}\n"
        "👥 Клиент: @{client_username}"
    ),

    # Active order in main menu
    "main_menu_active_order": (
        "🚖 <b>Режим клиента</b>\n\n"
        "У вас активный заказ <b>#{order_id}</b>\n"
        "📍 {point_a} → 🏁 {point_b}\n"
        "🔖 Статус: {status}\n"
        "{price_line}"
    ),

    # Lifecycle notifications
    "auto_close_client": (
        "✅ <b>Поездка автоматически завершена</b>\n\n"
        "Время поездки превысило 3 часа. Заказ #{order_id} закрыт."
    ),
    "auto_close_driver": (
        "✅ <b>Поездка автоматически завершена</b>\n\n"
        "Заказ #{order_id} закрыт по истечении времени."
    ),
    "expired_client": (
        "⏰ <b>Время ожидания истекло</b>\n\n"
        "Заказ #{order_id} отменён — водитель не найден за 30 минут."
    ),
    "accepted_timeout_alert": (
        "⚠️ <b>Заказ принят более 30 минут назад</b>\n\n"
        "Заказ #{order_id} — пожалуйста, выйдите на связь."
    ),
    "client_done_inprogress": (
        "🏠 <b>Вы добрались домой!</b>\n\nПоездка завершена. Спасибо!"
    ),
    "client_done_pending": "❌ Заказ отменён.",
    "driver_client_confirmed": (
        "🏠 <b>Клиент подтвердил завершение поездки.</b>"
    ),

    # Anti-fraud
    "user_blocked": (
        "🚫 <b>Вы временно заблокированы.</b>\n\n"
        "Причина: превышен лимит отмен.\nБлокировка до: {until}"
    ),
    "order_cooldown": (
        "⏳ Подождите <b>{seconds} сек.</b> перед созданием нового заказа."
    ),
    "order_already_active": (
        "⚠️ У вас уже есть активный заказ.\nЗавершите или отмените его."
    ),
    "driver_already_has_order": (
        "⚠️ Вы не можете принять новый заказ, пока не завершён текущий."
    ),
    "driver_auto_offline": (
        "🔴 <b>Вы автоматически сняты с линии.</b>\n\n"
        "Причина: более 5 отклонённых заказов подряд."
    ),

    # ── Order type selection ───────────────────────────────────────────────────
    "choose_order_type": "🚕 <b>Выберите тип поездки:</b>",

    # ── Intercity flow ─────────────────────────────────────────────────────────
    "ic_enter_city_from": (
        "🛣 <b>Межгород</b>\n\n"
        "Введите город <b>отправления</b>:"
    ),
    "ic_pick_city_from": "📍 Выберите город отправления из списка:",
    "ic_enter_city_to": (
        "🛣 <b>Межгород</b>\n\n"
        "✅ Откуда: <b>{city_from}</b>\n\n"
        "Введите город <b>назначения</b>:"
    ),
    "ic_pick_city_to": "🏁 Выберите город назначения из списка:",
    "ic_enter_address_from": (
        "📍 Введите <b>адрес подачи</b> в городе <b>{city_from}</b>:\n\n"
        "<i>Например: ул. Ленина, 5</i>"
    ),
    "ic_enter_address_to": (
        "🏁 Введите <b>адрес назначения</b> в городе <b>{city_to}</b>:\n\n"
        "<i>Или нажмите «Пропустить»</i>"
    ),
    "ic_choose_date": (
        "📅 Выберите <b>дату поездки</b>:"
    ),
    "ic_enter_time": (
        "📅 Дата: <b>{date}</b>\n\n"
        "⏰ Введите <b>время отправления</b> (ЧЧ:ММ):\n"
        "<i>Например: 14:30</i>"
    ),
    "ic_enter_date_manual": (
        "📅 Введите <b>дату и время</b> в формате ДД.ММ ЧЧ:ММ:\n\n"
        "<i>Например: 25.06 14:30</i>"
    ),
    "ic_date_invalid_time": (
        "❌ Неверный формат. Введите время как ЧЧ:ММ:\n"
        "<i>Например: 14:30</i>"
    ),
    "ic_date_invalid_format": (
        "❌ Неверный формат. Введите ДД.ММ ЧЧ:ММ:\n"
        "<i>Например: 25.06 14:30</i>"
    ),
    "ic_date_in_past": (
        "❌ Указанное время уже прошло. Введите будущую дату:"
    ),
    "ic_route_price": (
        "🛣 <b>Межгород — маршрут</b>\n\n"
        "📍 Откуда: <b>{city_from}</b>, {address_from}{address_to}\n"
        "🏁 Куда: <b>{city_to}</b>\n"
        "📅 Дата: <b>{scheduled}</b>\n\n"
        "📏 Расстояние: <b>{distance_km} км</b>\n"
        "💰 Стоимость: <b>{price} ₽</b>{surge_note}\n\n"
        "💳 Выберите <b>способ оплаты</b>:"
    ),
    "ic_route_no_price": (
        "🛣 <b>Межгород — маршрут</b>\n\n"
        "📍 Откуда: <b>{city_from}</b>, {address_from}{address_to}\n"
        "🏁 Куда: <b>{city_to}</b>\n"
        "📅 Дата: <b>{scheduled}</b>\n\n"
        "💰 Цена уточняется у водителя\n\n"
        "💳 Выберите <b>способ оплаты</b>:"
    ),
    "ic_confirm": (
        "📋 <b>Подтверждение межгорода</b>\n\n"
        "📍 Откуда: <b>{city_from}</b>, {address_from}{address_to}\n"
        "🏁 Куда: <b>{city_to}</b>\n"
        "📅 Дата: <b>{scheduled}</b>\n"
        "💳 Оплата: <b>{payment}</b>\n"
        "{price_line}"
        "Всё верно?"
    ),
    "ic_order_placed": (
        "⏳ <b>Межгородской заказ размещён!</b>\n\n"
        "Ищем водителя в городе {city_from}...\n\n"
        "📍 {city_from}, {address_from}\n"
        "🏁 {city_to}\n"
        "📅 {scheduled}\n"
        "💳 {payment}"
    ),
    "ic_order_notification": (
        "🛣 <b>МЕЖГОРОД — Заказ #{order_id}</b>\n\n"
        "📍 Откуда: <b>{city_from}</b>, {address_from}\n"
        "🏁 Куда: <b>{city_to}</b>\n"
        "📅 Дата: <b>{scheduled}</b>\n"
        "{price_line}\n"
        "💳 Оплата: <b>{payment}</b>"
    ),
}


# ── Central navigation ─────────────────────────────────────────────────────────

async def send_or_edit(
    bot: Bot,
    chat_id: int,
    state: FSMContext,
    text: str,
    keyboard: Optional[InlineKeyboardMarkup] = None,
) -> int:
    """Edit the existing bot message in place, or send a new one if it's gone."""
    data = await state.get_data()
    bot_message_id: Optional[int] = data.get("bot_message_id")

    if bot_message_id:
        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=bot_message_id,
                text=text,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
            return bot_message_id
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc).lower():
                return bot_message_id
            logger.debug("edit failed (%s), sending new", exc)

    msg = await bot.send_message(chat_id=chat_id, text=text, reply_markup=keyboard, parse_mode="HTML")
    await state.update_data(bot_message_id=msg.message_id)
    return msg.message_id


async def safe_delete(bot: Bot, chat_id: int, message_id: int) -> None:
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except TelegramBadRequest:
        pass
    except Exception as exc:
        logger.debug("safe_delete failed: %s", exc)


async def show_phone_request(bot: Bot, chat_id: int, state: FSMContext, lang: str = "en") -> None:
    """
    Show phone collection screen in the user's language.
    Sends a ReplyKeyboard message (tracked as phone_kb_msg_id).
    Clears bot_message_id so send_or_edit will create a new main message after.
    """
    from bot.i18n import t
    # Delete old main message to avoid clutter
    data = await state.get_data()
    old = data.get("bot_message_id")
    if old:
        await safe_delete(bot, chat_id, old)
    await state.update_data(bot_message_id=None)

    msg = await bot.send_message(
        chat_id=chat_id,
        text=t("phone_request", lang),
        reply_markup=phone_reply_kb(lang=lang),
        parse_mode="HTML",
    )
    await state.update_data(phone_kb_msg_id=msg.message_id)


async def dismiss_phone_keyboard(bot: Bot, chat_id: int, state: FSMContext) -> None:
    """Remove the phone ReplyKeyboard and clean up tracking data."""
    data = await state.get_data()
    phone_kb_msg_id = data.get("phone_kb_msg_id")
    if phone_kb_msg_id:
        await safe_delete(bot, chat_id, phone_kb_msg_id)

    # Send ReplyKeyboardRemove so Telegram hides the keyboard
    rm = await bot.send_message(chat_id=chat_id, text="✅", reply_markup=ReplyKeyboardRemove())
    await safe_delete(bot, chat_id, rm.message_id)

    await state.update_data(phone_kb_msg_id=None)
