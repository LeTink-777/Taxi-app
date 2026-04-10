"""
Clears all data from every table without dropping the schema.
Run: python reset_db.py
"""
import asyncio
import aiosqlite

DB_PATH = "taxi.db"

TABLES = ["messages", "abuse_log", "order_rejections", "blocklist", "orders", "drivers", "users"]


async def reset() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = OFF")
        for table in TABLES:
            await db.execute(f"DELETE FROM {table}")
            await db.execute(f"DELETE FROM sqlite_sequence WHERE name = '{table}'")
            print(f"  ✓ {table} — очищена")
        await db.execute("PRAGMA foreign_keys = ON")
        await db.commit()
    print("\nБаза данных полностью очищена.")


if __name__ == "__main__":
    asyncio.run(reset())
