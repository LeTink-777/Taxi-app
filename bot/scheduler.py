"""
APScheduler setup and background jobs.
"""
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


def setup_scheduler() -> AsyncIOScheduler:
    global _scheduler
    _scheduler = AsyncIOScheduler(timezone="UTC")
    logger.info("APScheduler initialised")
    return _scheduler


def get_scheduler() -> AsyncIOScheduler | None:
    return _scheduler


def register_jobs(scheduler: AsyncIOScheduler) -> None:
    scheduler.add_job(auto_close_task, "interval", minutes=10, id="auto_close")
    logger.info("APScheduler jobs registered")


async def auto_close_task() -> None:
    """
    Runs every 10 minutes:
      - in_progress > 180 min  → done      (notify client + driver)
      - pending     > 30  min  → expired   (notify client)
      - accepted    > 30  min  → alert both (status unchanged)
    """
    from bot import bot_instance
    from bot.db import queries
    from bot.i18n import t

    bot = bot_instance.bot
    if not bot:
        return

    async def _ulang(tg_id: int) -> str:
        user = await queries.get_user(tg_id)
        return (user["language"] if user and user["language"] else None) or "en"

    # ── Auto-close in_progress orders older than 3 hours ────────────────────
    for order in await queries.get_stale_orders("in_progress", 180):
        await queries.update_order_status(order["id"], "done")
        try:
            c_lang = await _ulang(order["client_tg_id"])
            await bot.send_message(
                order["client_tg_id"],
                t("auto_close_client", c_lang, order_id=order["id"]),
                parse_mode="HTML",
            )
        except Exception:
            pass
        if order["driver_tg_id"]:
            try:
                d_lang = await _ulang(order["driver_tg_id"])
                await bot.send_message(
                    order["driver_tg_id"],
                    t("auto_close_driver", d_lang, order_id=order["id"]),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        logger.info("Auto-closed in_progress order #%s", order["id"])

    # ── Expire pending orders older than 30 minutes ──────────────────────────
    for order in await queries.get_stale_orders("pending", 30):
        await queries.update_order_status(order["id"], "expired")
        try:
            c_lang = await _ulang(order["client_tg_id"])
            await bot.send_message(
                order["client_tg_id"],
                t("expired_client", c_lang, order_id=order["id"]),
                parse_mode="HTML",
            )
        except Exception:
            pass
        logger.info("Expired pending order #%s", order["id"])

    # ── Alert on accepted orders older than 30 minutes ──────────────────────
    for order in await queries.get_stale_orders("accepted", 30):
        try:
            c_lang = await _ulang(order["client_tg_id"])
            await bot.send_message(
                order["client_tg_id"],
                t("accepted_timeout_alert", c_lang, order_id=order["id"]),
                parse_mode="HTML",
            )
        except Exception:
            pass
        if order["driver_tg_id"]:
            try:
                d_lang = await _ulang(order["driver_tg_id"])
                await bot.send_message(
                    order["driver_tg_id"],
                    t("accepted_timeout_alert", d_lang, order_id=order["id"]),
                    parse_mode="HTML",
                )
            except Exception:
                pass
        logger.warning("Accepted order #%s is overdue (>30 min)", order["id"])
