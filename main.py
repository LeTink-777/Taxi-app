import asyncio
import logging

import bot.bot_instance as bi
from bot.config import BOT_TOKEN
from bot.db.database import create_tables, migrate
from bot.handlers import common, client, driver, messages, intercity, admin
from bot.scheduler import setup_scheduler, register_jobs
from bot.webapp_api import run_api
from bot.anti_flood import AntiFloodMiddleware

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
# TODO: In production replace MemoryStorage with Redis:
# from aiogram.fsm.storage.redis import RedisStorage
# storage = RedisStorage.from_url("redis://localhost:6379")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def on_startup(bot: Bot) -> None:
    await create_tables()
    await migrate()
    logger.info("Database tables ensured")

    bot_info = await bot.get_me()
    bi.bot     = bot
    bi.storage = dp.storage   # dp defined below — closure is fine
    bi.bot_id  = bot_info.id

    scheduler = setup_scheduler()
    register_jobs(scheduler)
    scheduler.start()

    logger.info("Bot @%s (id=%s) started", bot_info.username, bot_info.id)


async def on_shutdown(bot: Bot) -> None:
    logger.info("Bot shutting down — closing resources")


storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Router order matters: common first (back buttons, mode switch, phone),
# then messages (messaging callbacks + text states),
# then client and driver (specific flows).
dp.include_router(admin.router)
dp.include_router(common.router)
dp.include_router(messages.router)
dp.include_router(intercity.router)
dp.include_router(client.router)
dp.include_router(driver.router)

dp.update.outer_middleware(AntiFloodMiddleware())

dp.startup.register(on_startup)
dp.shutdown.register(on_shutdown)


async def main() -> None:
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    try:
        await asyncio.gather(
            dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types()),
            run_api(host="0.0.0.0", port=8080),
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
