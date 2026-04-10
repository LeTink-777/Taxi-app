"""
Database migration — adds new columns and tables without touching existing data.
Run once: python migrate.py
"""
import asyncio
import logging
import aiosqlite

from bot.db.database import DB_PATH

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger(__name__)

ALTER_STATEMENTS = [
    # users
    "ALTER TABLE users ADD COLUMN phone_number TEXT",
    "ALTER TABLE users ADD COLUMN blocked_until TIMESTAMP",
    "ALTER TABLE users ADD COLUMN city_name TEXT",
    "ALTER TABLE users ADD COLUMN city_lat REAL",
    "ALTER TABLE users ADD COLUMN city_lon REAL",
    # drivers
    "ALTER TABLE drivers ADD COLUMN phone_number TEXT",
    "ALTER TABLE drivers ADD COLUMN crypto_wallet TEXT",
    "ALTER TABLE drivers ADD COLUMN last_lat REAL",
    "ALTER TABLE drivers ADD COLUMN last_lon REAL",
    "ALTER TABLE drivers ADD COLUMN last_seen TIMESTAMP",
    # orders
    "ALTER TABLE orders ADD COLUMN payment_issue BOOLEAN DEFAULT FALSE",
    "ALTER TABLE orders ADD COLUMN payment_confirmed_driver BOOLEAN DEFAULT FALSE",
    "ALTER TABLE orders ADD COLUMN point_a_lat REAL",
    "ALTER TABLE orders ADD COLUMN point_a_lon REAL",
    "ALTER TABLE orders ADD COLUMN point_b_lat REAL",
    "ALTER TABLE orders ADD COLUMN point_b_lon REAL",
    "ALTER TABLE orders ADD COLUMN price INTEGER",
    "ALTER TABLE orders ADD COLUMN order_type TEXT DEFAULT 'city'",
    "ALTER TABLE orders ADD COLUMN scheduled_at TIMESTAMP",
    "ALTER TABLE orders ADD COLUMN city_from TEXT",
    "ALTER TABLE orders ADD COLUMN city_to TEXT",
    "ALTER TABLE orders ADD COLUMN stars_payment_id TEXT",
    # i18n
    "ALTER TABLE users ADD COLUMN language TEXT DEFAULT 'ru'",
]

CREATE_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS order_rejections (
        order_id      INTEGER NOT NULL REFERENCES orders(id),
        driver_tg_id  INTEGER NOT NULL,
        PRIMARY KEY (order_id, driver_tg_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS messages (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id        INTEGER REFERENCES orders(id),
        sender_tg_id    INTEGER NOT NULL,
        receiver_tg_id  INTEGER NOT NULL,
        text            TEXT    NOT NULL,
        sent_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS abuse_log (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_tg_id  INTEGER NOT NULL,
        action      TEXT    NOT NULL,
        timestamp   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        details     TEXT
    )
    """,
]


async def migrate() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        for stmt in ALTER_STATEMENTS:
            try:
                await db.execute(stmt)
                await db.commit()
                log.info("OK  : %s", stmt.strip()[:60])
            except aiosqlite.OperationalError as exc:
                if "duplicate column" in str(exc).lower():
                    log.info("SKIP: column already exists — %s", stmt.strip()[:60])
                else:
                    log.error("ERR : %s | %s", exc, stmt.strip()[:60])

        for stmt in CREATE_STATEMENTS:
            await db.execute(stmt)
        await db.commit()
        log.info("New tables ensured (order_rejections, messages, abuse_log, existing)")
    log.info("Migration complete.")


if __name__ == "__main__":
    asyncio.run(migrate())
