"""
Admin commands — only executable from SUPPORT_CHAT_ID.
/verify_{tg_id}  — mark a driver as verified and notify them.
"""
import logging
import re

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.config import SUPPORT_CHAT_ID
from bot.db import queries
from bot.i18n import t

router = Router()
logger = logging.getLogger(__name__)


@router.message(Command(re.compile(r"verify_(\d+)")))
async def cmd_verify_driver(message: Message) -> None:
    """Verify a driver by their Telegram ID. Only works from SUPPORT_CHAT_ID."""
    if not SUPPORT_CHAT_ID or message.chat.id != SUPPORT_CHAT_ID:
        return

    match = re.search(r"verify_(\d+)", message.text or "")
    if not match:
        return
    tg_id = int(match.group(1))

    driver = await queries.get_driver_by_tg_id(tg_id)
    if not driver:
        await message.answer(f"❌ Driver with tg_id={tg_id} not found.")
        return

    if driver.get("is_verified"):
        await message.answer(f"ℹ️ Driver {tg_id} is already verified.")
        return

    await queries.verify_driver(driver["id"])

    # Notify driver
    try:
        user = await queries.get_user(tg_id)
        lang = user["language"] if user else "en"
        await message.bot.send_message(
            chat_id=tg_id,
            text=t("driver_verified", lang),
            parse_mode="HTML",
        )
    except Exception as exc:
        logger.warning("Failed to notify driver %s about verification: %s", tg_id, exc)

    await message.answer(f"✅ Driver {tg_id} verified successfully.")
