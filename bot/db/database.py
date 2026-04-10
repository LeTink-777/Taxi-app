import os
import aiosqlite
from contextlib import asynccontextmanager

# Absolute path so the DB is always found regardless of CWD.
# database.py is at <project_root>/bot/db/database.py → two levels up = project root.
DB_PATH = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "taxi.db")
)


def _dict_factory(cursor, row):
    """Return query rows as plain dicts so code can use row.get(key, default)."""
    return dict(zip((col[0] for col in cursor.description), row))


@asynccontextmanager
async def get_db():
    """Async context manager yielding an aiosqlite connection with dict row factory."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = _dict_factory
        yield db


async def create_tables() -> None:
    """Create all tables for a fresh installation. Existing DBs use migrate.py."""
    async with get_db() as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                tg_id            INTEGER UNIQUE NOT NULL,
                username         TEXT    DEFAULT '',
                full_name        TEXT    DEFAULT '',
                is_driver        BOOLEAN DEFAULT FALSE,
                default_payment  TEXT    DEFAULT 'cash',
                phone_number     TEXT,
                blocked_until    TIMESTAMP,
                city_name        TEXT,
                city_lat         REAL,
                city_lon         REAL,
                language         TEXT    DEFAULT 'ru',
                currency         TEXT    DEFAULT 'USD',
                created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS drivers (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER NOT NULL REFERENCES users(id),
                car_brand     TEXT    NOT NULL,
                car_number    TEXT    NOT NULL,
                is_online     BOOLEAN DEFAULT FALSE,
                is_verified   BOOLEAN DEFAULT 0,
                phone_number  TEXT,
                crypto_wallet TEXT,
                last_lat      REAL      NULL,
                last_lon      REAL      NULL,
                last_seen     TIMESTAMP NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id                       INTEGER PRIMARY KEY AUTOINCREMENT,
                client_tg_id             INTEGER NOT NULL,
                point_a                  TEXT    NOT NULL,
                point_b                  TEXT    NOT NULL,
                payment_method           TEXT    NOT NULL,
                status                   TEXT    DEFAULT 'pending',
                driver_id                INTEGER REFERENCES drivers(id),
                payment_issue            BOOLEAN DEFAULT FALSE,
                payment_confirmed_driver BOOLEAN DEFAULT FALSE,
                point_a_lat              REAL,
                point_a_lon              REAL,
                point_b_lat              REAL,
                point_b_lon              REAL,
                price                    INTEGER,
                car_class                TEXT      DEFAULT 'economy',
                order_type               TEXT      DEFAULT 'city',
                scheduled_at             TIMESTAMP NULL,
                city_from                TEXT      NULL,
                city_to                  TEXT      NULL,
                stars_payment_id         TEXT      NULL,
                created_at               TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS blocklist (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                client_tg_id      INTEGER NOT NULL,
                blocked_driver_id INTEGER NOT NULL,
                UNIQUE(client_tg_id, blocked_driver_id)
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id        INTEGER REFERENCES orders(id),
                sender_tg_id    INTEGER NOT NULL,
                receiver_tg_id  INTEGER NOT NULL,
                text            TEXT    NOT NULL,
                sent_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS abuse_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_tg_id  INTEGER NOT NULL,
                action      TEXT    NOT NULL,
                timestamp   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                details     TEXT
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS order_rejections (
                order_id      INTEGER NOT NULL REFERENCES orders(id),
                driver_tg_id  INTEGER NOT NULL,
                PRIMARY KEY (order_id, driver_tg_id)
            )
        """)

        await db.commit()


async def migrate() -> None:
    """Apply incremental schema migrations to an existing database."""
    async with get_db() as db:
        # Add currency column if it doesn't exist
        try:
            await db.execute("ALTER TABLE users ADD COLUMN currency TEXT DEFAULT 'USD'")
            await db.commit()
        except Exception:
            pass  # column already exists

        try:
            await db.execute("ALTER TABLE drivers ADD COLUMN is_verified BOOLEAN DEFAULT 0")
            await db.commit()
        except Exception:
            pass  # column already exists

        try:
            await db.execute("ALTER TABLE orders ADD COLUMN car_class TEXT DEFAULT 'economy'")
            await db.commit()
        except Exception:
            pass  # column already exists
