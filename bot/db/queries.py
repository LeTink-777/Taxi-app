"""
All database queries.
No SQL should appear outside this module.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional
import aiosqlite

from bot.db.database import get_db


# ═══════════════════════════════════════════════════════════════════════════════
# Users
# ═══════════════════════════════════════════════════════════════════════════════

async def get_user(tg_id: int) -> Optional[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,)) as cur:
            return await cur.fetchone()


async def get_user_by_id(user_id: int) -> Optional[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute("SELECT * FROM users WHERE id = ?", (user_id,)) as cur:
            return await cur.fetchone()


async def create_user(tg_id: int, username: str, full_name: str) -> aiosqlite.Row:
    async with get_db() as db:
        await db.execute(
            "INSERT INTO users (tg_id, username, full_name) VALUES (?, ?, ?)",
            (tg_id, username, full_name),
        )
        await db.commit()
    return await get_user(tg_id)


async def get_or_create_user(
    tg_id: int, username: str, full_name: str
) -> tuple[aiosqlite.Row, bool]:
    user = await get_user(tg_id)
    if user:
        return user, False
    return await create_user(tg_id, username, full_name), True


async def set_user_driver_mode(tg_id: int, is_driver: bool) -> None:
    async with get_db() as db:
        await db.execute("UPDATE users SET is_driver = ? WHERE tg_id = ?", (is_driver, tg_id))
        await db.commit()


async def update_default_payment(tg_id: int, payment: str) -> None:
    async with get_db() as db:
        await db.execute("UPDATE users SET default_payment = ? WHERE tg_id = ?", (payment, tg_id))
        await db.commit()


async def update_user_language(tg_id: int, language: str) -> None:
    async with get_db() as db:
        await db.execute("UPDATE users SET language = ? WHERE tg_id = ?", (language, tg_id))
        await db.commit()


async def update_user_currency(tg_id: int, currency: str) -> None:
    async with get_db() as db:
        await db.execute("UPDATE users SET currency = ? WHERE tg_id = ?", (currency, tg_id))
        await db.commit()


async def update_user_city(tg_id: int, city_name: str, lat: float, lon: float) -> None:
    async with get_db() as db:
        await db.execute(
            "UPDATE users SET city_name = ?, city_lat = ?, city_lon = ? WHERE tg_id = ?",
            (city_name, lat, lon, tg_id),
        )
        await db.commit()


async def update_user_phone(tg_id: int, phone: str) -> None:
    async with get_db() as db:
        await db.execute("UPDATE users SET phone_number = ? WHERE tg_id = ?", (phone, tg_id))
        await db.commit()


async def set_user_blocked(tg_id: int, hours: int = 2) -> None:
    until = datetime.now(timezone.utc) + timedelta(hours=hours)
    async with get_db() as db:
        await db.execute(
            "UPDATE users SET blocked_until = ? WHERE tg_id = ?",
            (until.isoformat(), tg_id),
        )
        await db.commit()


async def is_user_blocked(tg_id: int) -> tuple[bool, str]:
    """Returns (blocked, until_str). until_str is empty when not blocked."""
    user = await get_user(tg_id)
    if not user or not user["blocked_until"]:
        return False, ""
    until = datetime.fromisoformat(user["blocked_until"])
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    if until > now:
        return True, until.strftime("%d.%m %H:%M UTC")
    return False, ""


# ═══════════════════════════════════════════════════════════════════════════════
# Drivers
# ═══════════════════════════════════════════════════════════════════════════════

async def get_driver_by_user_id(user_id: int) -> Optional[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute("SELECT * FROM drivers WHERE user_id = ?", (user_id,)) as cur:
            return await cur.fetchone()


async def get_driver_by_tg_id(tg_id: int) -> Optional[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute(
            """
            SELECT d.* FROM drivers d
            JOIN users u ON d.user_id = u.id
            WHERE u.tg_id = ?
            """,
            (tg_id,),
        ) as cur:
            return await cur.fetchone()


async def create_driver(user_id: int, car_brand: str, car_number: str) -> int:
    async with get_db() as db:
        cur = await db.execute(
            "INSERT INTO drivers (user_id, car_brand, car_number) VALUES (?, ?, ?)",
            (user_id, car_brand, car_number),
        )
        await db.commit()
        return cur.lastrowid


async def get_driver_by_id(driver_id: int) -> Optional[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute("SELECT * FROM drivers WHERE id = ?", (driver_id,)) as cur:
            return await cur.fetchone()


async def verify_driver(driver_id: int) -> None:
    async with get_db() as db:
        await db.execute("UPDATE drivers SET is_verified = 1 WHERE id = ?", (driver_id,))
        await db.commit()


async def set_driver_online(driver_id: int, is_online: bool) -> None:
    async with get_db() as db:
        await db.execute("UPDATE drivers SET is_online = ? WHERE id = ?", (is_online, driver_id))
        await db.commit()


async def update_driver_phone(driver_id: int, phone: str) -> None:
    async with get_db() as db:
        await db.execute("UPDATE drivers SET phone_number = ? WHERE id = ?", (phone, driver_id))
        await db.commit()


async def update_driver_wallet(driver_id: int, wallet: str) -> None:
    async with get_db() as db:
        await db.execute("UPDATE drivers SET crypto_wallet = ? WHERE id = ?", (wallet, driver_id))
        await db.commit()


# ═══════════════════════════════════════════════════════════════════════════════
# Orders
# ═══════════════════════════════════════════════════════════════════════════════

async def create_order(
    client_tg_id: int,
    point_a: str,
    point_b: str,
    payment_method: str,
    point_a_lat: float | None = None,
    point_a_lon: float | None = None,
    point_b_lat: float | None = None,
    point_b_lon: float | None = None,
    price: int | None = None,
    car_class: str = "economy",
    order_type: str = "city",
    scheduled_at: str | None = None,
    city_from: str | None = None,
    city_to: str | None = None,
) -> int:
    async with get_db() as db:
        cur = await db.execute(
            """
            INSERT INTO orders
                (client_tg_id, point_a, point_b, payment_method,
                 point_a_lat, point_a_lon, point_b_lat, point_b_lon,
                 price, car_class, order_type, scheduled_at, city_from, city_to)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (client_tg_id, point_a, point_b, payment_method,
             point_a_lat, point_a_lon, point_b_lat, point_b_lon,
             price, car_class, order_type, scheduled_at, city_from, city_to),
        )
        await db.commit()
        return cur.lastrowid


async def get_order(order_id: int) -> Optional[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)) as cur:
            return await cur.fetchone()


async def update_order_status(order_id: int, status: str) -> None:
    async with get_db() as db:
        await db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
        await db.commit()


async def set_order_payment_issue(order_id: int) -> None:
    async with get_db() as db:
        await db.execute("UPDATE orders SET payment_issue = TRUE WHERE id = ?", (order_id,))
        await db.commit()


async def set_payment_confirmed_by_client(order_id: int) -> None:
    async with get_db() as db:
        await db.execute(
            "UPDATE orders SET payment_confirmed_driver = TRUE WHERE id = ?", (order_id,)
        )
        await db.commit()


async def set_stars_payment_id(order_id: int, charge_id: str) -> None:
    """Store the Telegram payment charge ID for a Stars-paid order."""
    async with get_db() as db:
        await db.execute(
            "UPDATE orders SET stars_payment_id = ? WHERE id = ?", (charge_id, order_id)
        )
        await db.commit()


async def accept_order(order_id: int, driver_id: int) -> bool:
    async with get_db() as db:
        cur = await db.execute(
            """
            UPDATE orders SET status = 'accepted', driver_id = ?
            WHERE id = ? AND status = 'pending'
            """,
            (driver_id, order_id),
        )
        await db.commit()
        return cur.rowcount > 0


async def reset_order_to_pending(order_id: int) -> None:
    """Return an accepted/in_progress order to pending state, clearing the driver."""
    async with get_db() as db:
        await db.execute(
            "UPDATE orders SET status = 'pending', driver_id = NULL WHERE id = ?",
            (order_id,),
        )
        await db.commit()


async def add_order_rejection(order_id: int, driver_tg_id: int) -> None:
    """Record that a driver rejected/cancelled this order so they won't receive it again."""
    async with get_db() as db:
        await db.execute(
            "INSERT OR IGNORE INTO order_rejections (order_id, driver_tg_id) VALUES (?, ?)",
            (order_id, driver_tg_id),
        )
        await db.commit()


async def get_online_drivers_not_in_blocklist(
    client_tg_id: int, city_name: str | None = None
) -> list[aiosqlite.Row]:
    """
    Online drivers available for a city order.
    Filters by city_name (item 7) so drivers from other cities are excluded.
    city_name is the client's city.
    """
    async with get_db() as db:
        if city_name:
            async with db.execute(
                """
                SELECT d.id, d.user_id, d.car_brand, d.car_number, d.crypto_wallet,
                       u.tg_id, u.username, u.full_name, u.phone_number, u.language, u.currency
                FROM drivers d
                JOIN users u ON d.user_id = u.id
                WHERE d.is_online = TRUE
                  AND u.city_name = ?
                  AND d.id NOT IN (
                      SELECT blocked_driver_id FROM blocklist WHERE client_tg_id = ?
                  )
                """,
                (city_name, client_tg_id),
            ) as cur:
                return await cur.fetchall()
        else:
            async with db.execute(
                """
                SELECT d.id, d.user_id, d.car_brand, d.car_number, d.crypto_wallet,
                       u.tg_id, u.username, u.full_name, u.phone_number, u.language, u.currency
                FROM drivers d
                JOIN users u ON d.user_id = u.id
                WHERE d.is_online = TRUE
                  AND d.id NOT IN (
                      SELECT blocked_driver_id FROM blocklist WHERE client_tg_id = ?
                  )
                """,
                (client_tg_id,),
            ) as cur:
                return await cur.fetchall()


async def get_drivers_by_city(city_name: str, client_tg_id: int) -> list[aiosqlite.Row]:
    """
    All drivers whose home city matches city_name, excluding client's blocklist.
    Used for intercity broadcast — online status is ignored.
    """
    async with get_db() as db:
        async with db.execute(
            """
            SELECT d.id, d.user_id, d.car_brand, d.car_number, d.crypto_wallet,
                   u.tg_id, u.username, u.full_name, u.phone_number
            FROM drivers d
            JOIN users u ON d.user_id = u.id
            WHERE u.city_name = ?
              AND d.id NOT IN (
                  SELECT blocked_driver_id FROM blocklist WHERE client_tg_id = ?
              )
            """,
            (city_name, client_tg_id),
        ) as cur:
            return await cur.fetchall()


async def get_online_drivers_for_retry(
    client_tg_id: int, order_id: int
) -> list[aiosqlite.Row]:
    """
    Online drivers eligible to receive a re-broadcast:
    excludes drivers in the client's blocklist AND drivers who already
    rejected/cancelled this order (tracked in order_rejections).
    """
    async with get_db() as db:
        async with db.execute(
            """
            SELECT d.id, d.user_id, d.car_brand, d.car_number, d.crypto_wallet,
                   u.tg_id, u.username, u.full_name, u.phone_number, u.language
            FROM drivers d
            JOIN users u ON d.user_id = u.id
            WHERE d.is_online = TRUE
              AND d.id NOT IN (
                  SELECT blocked_driver_id FROM blocklist WHERE client_tg_id = ?
              )
              AND u.tg_id NOT IN (
                  SELECT driver_tg_id FROM order_rejections WHERE order_id = ?
              )
            """,
            (client_tg_id, order_id),
        ) as cur:
            return await cur.fetchall()


async def get_client_orders(client_tg_id: int, limit: int = 20) -> list[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute(
            """
            SELECT o.*, u.full_name AS driver_name, d.car_brand, d.car_number
            FROM orders o
            LEFT JOIN drivers d ON o.driver_id = d.id
            LEFT JOIN users u ON d.user_id = u.id
            WHERE o.client_tg_id = ?
            ORDER BY o.created_at DESC LIMIT ?
            """,
            (client_tg_id, limit),
        ) as cur:
            return await cur.fetchall()


async def get_driver_orders(driver_id: int, limit: int = 20) -> list[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute(
            """
            SELECT * FROM orders
            WHERE driver_id = ? AND status IN ('accepted','in_progress','done','cancelled')
            ORDER BY created_at DESC LIMIT ?
            """,
            (driver_id, limit),
        ) as cur:
            return await cur.fetchall()


async def get_active_order_for_client(client_tg_id: int) -> Optional[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute(
            """
            SELECT o.*, u.full_name AS driver_name, u.tg_id AS driver_tg_id,
                   u.phone_number AS driver_phone,
                   d.car_brand, d.car_number, d.crypto_wallet
            FROM orders o
            LEFT JOIN drivers d ON o.driver_id = d.id
            LEFT JOIN users u ON d.user_id = u.id
            WHERE o.client_tg_id = ? AND o.status IN ('pending','accepted','in_progress')
            ORDER BY o.created_at DESC LIMIT 1
            """,
            (client_tg_id,),
        ) as cur:
            return await cur.fetchone()


async def get_stale_orders(status: str, minutes: int) -> list[aiosqlite.Row]:
    """Return orders with given status older than `minutes` minutes, joined with driver tg_id."""
    async with get_db() as db:
        async with db.execute(
            """
            SELECT o.*, u.tg_id AS driver_tg_id
            FROM orders o
            LEFT JOIN drivers d ON o.driver_id = d.id
            LEFT JOIN users u ON d.user_id = u.id
            WHERE o.status = ?
              AND o.created_at < datetime('now', ? || ' minutes')
            """,
            (status, f"-{minutes}"),
        ) as cur:
            return await cur.fetchall()


async def get_active_order_for_driver(driver_id: int) -> Optional[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute(
            """
            SELECT * FROM orders WHERE driver_id = ? AND status IN ('accepted','in_progress')
            LIMIT 1
            """,
            (driver_id,),
        ) as cur:
            return await cur.fetchone()


# ═══════════════════════════════════════════════════════════════════════════════
# Stats
# ═══════════════════════════════════════════════════════════════════════════════

async def get_driver_trips_today(driver_id: int) -> int:
    async with get_db() as db:
        async with db.execute(
            "SELECT COUNT(*) AS cnt FROM orders WHERE driver_id=? AND status='done' AND DATE(created_at)=DATE('now')",
            (driver_id,),
        ) as cur:
            return (await cur.fetchone())["cnt"]


async def get_driver_trips_month(driver_id: int) -> int:
    async with get_db() as db:
        async with db.execute(
            """
            SELECT COUNT(*) AS cnt FROM orders WHERE driver_id=? AND status='done'
            AND strftime('%Y-%m',created_at)=strftime('%Y-%m','now')
            """,
            (driver_id,),
        ) as cur:
            return (await cur.fetchone())["cnt"]


# ═══════════════════════════════════════════════════════════════════════════════
# Anti-fraud
# ═══════════════════════════════════════════════════════════════════════════════

async def log_abuse(user_tg_id: int, action: str, details: str = "") -> None:
    async with get_db() as db:
        await db.execute(
            "INSERT INTO abuse_log (user_tg_id, action, details) VALUES (?, ?, ?)",
            (user_tg_id, action, details),
        )
        await db.commit()


async def count_cancellations_last_hour(tg_id: int) -> int:
    async with get_db() as db:
        async with db.execute(
            """
            SELECT COUNT(*) AS cnt FROM abuse_log
            WHERE user_tg_id=? AND action='cancel_order'
            AND timestamp > datetime('now','-1 hour')
            """,
            (tg_id,),
        ) as cur:
            return (await cur.fetchone())["cnt"]


async def seconds_since_last_order(tg_id: int) -> int:
    """Returns seconds elapsed since the last order was created. 9999 if none."""
    async with get_db() as db:
        async with db.execute(
            "SELECT created_at FROM orders WHERE client_tg_id=? ORDER BY created_at DESC LIMIT 1",
            (tg_id,),
        ) as cur:
            row = await cur.fetchone()
            if not row:
                return 9999
            last = datetime.fromisoformat(str(row["created_at"]))
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            diff = (datetime.now(timezone.utc) - last).total_seconds()
            return max(0, int(diff))


# ═══════════════════════════════════════════════════════════════════════════════
# Blocklist
# ═══════════════════════════════════════════════════════════════════════════════

async def get_blocklist(client_tg_id: int) -> list[aiosqlite.Row]:
    async with get_db() as db:
        async with db.execute(
            """
            SELECT b.blocked_driver_id, d.car_brand, d.car_number, u.full_name, u.username
            FROM blocklist b
            JOIN drivers d ON b.blocked_driver_id = d.id
            JOIN users u ON d.user_id = u.id
            WHERE b.client_tg_id = ?
            """,
            (client_tg_id,),
        ) as cur:
            return await cur.fetchall()


async def add_to_blocklist(client_tg_id: int, driver_id: int) -> None:
    async with get_db() as db:
        await db.execute(
            "INSERT OR IGNORE INTO blocklist (client_tg_id, blocked_driver_id) VALUES (?, ?)",
            (client_tg_id, driver_id),
        )
        await db.commit()


async def remove_from_blocklist(client_tg_id: int, driver_id: int) -> None:
    async with get_db() as db:
        await db.execute(
            "DELETE FROM blocklist WHERE client_tg_id=? AND blocked_driver_id=?",
            (client_tg_id, driver_id),
        )
        await db.commit()


# ═══════════════════════════════════════════════════════════════════════════════
# Messages
# ═══════════════════════════════════════════════════════════════════════════════

async def log_message(
    order_id: int, sender_tg_id: int, receiver_tg_id: int, text: str
) -> None:
    async with get_db() as db:
        await db.execute(
            "INSERT INTO messages (order_id, sender_tg_id, receiver_tg_id, text) VALUES (?,?,?,?)",
            (order_id, sender_tg_id, receiver_tg_id, text),
        )
        await db.commit()
