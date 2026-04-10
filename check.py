"""
TaxiProject — pre-launch check.
Run with: python check.py
"""
import importlib
import os
import sqlite3
import sys
import urllib.request
import urllib.error

# ── Palette ───────────────────────────────────────────────────────────────────

GREEN  = "\033[32m"
RED    = "\033[31m"
YELLOW = "\033[33m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

def ok(msg: str) -> None:
    print(f"  {GREEN}[OK]  {RESET} {msg}")

def fail(msg: str, reason: str = "") -> None:
    sep = f" {RED}—{RESET} " if reason else ""
    print(f"  {RED}[FAIL]{RESET} {msg}{sep}{RED}{reason}{RESET}")
    FAILURES.append(f"{msg}" + (f" — {reason}" if reason else ""))

FAILURES: list[str] = []

# ── Helpers ───────────────────────────────────────────────────────────────────

def section(title: str) -> None:
    print(f"\n{BOLD}{title}{RESET}")
    print("─" * 50)


def http_get(url: str, timeout: int = 5) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "TaxiProject-check/1.0"})
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except Exception:
        return False


# ══════════════════════════════════════════════════════════════════════════════
# 0. Interpreter path
# ══════════════════════════════════════════════════════════════════════════════

print(f"\n{BOLD}TaxiProject — pre-launch check{RESET}")
print(f"Interpreter: {BOLD}{sys.executable}{RESET}")


# ══════════════════════════════════════════════════════════════════════════════
# 1. Python version
# ══════════════════════════════════════════════════════════════════════════════

section("1. Python version")

major, minor = sys.version_info.major, sys.version_info.minor
ver_str = f"{major}.{minor}.{sys.version_info.micro}"
if (major, minor) >= (3, 11):
    ok(f"Python {ver_str}")
else:
    fail(f"Python {ver_str}", "требуется 3.11 или новее")


# ══════════════════════════════════════════════════════════════════════════════
# 2. Installed packages
# ══════════════════════════════════════════════════════════════════════════════

section("2. Packages from requirements.txt")

# package-name → import-name (when they differ)
PACKAGES: list[tuple[str, str]] = [
    ("aiogram",        "aiogram"),
    ("aiosqlite",      "aiosqlite"),
    ("APScheduler",    "apscheduler"),
    ("python-dotenv",  "dotenv"),
    ("aiohttp",        "aiohttp"),
    ("certifi",        "certifi"),
    ("fastapi",        "fastapi"),
    ("uvicorn",        "uvicorn"),
]

for pkg_name, import_name in PACKAGES:
    try:
        mod = importlib.import_module(import_name)
        version = getattr(mod, "__version__", getattr(mod, "VERSION", "?"))
        ok(f"{pkg_name} ({version})")
    except ImportError as exc:
        fail(pkg_name, str(exc))


# ══════════════════════════════════════════════════════════════════════════════
# 3. .env file and required variables
# ══════════════════════════════════════════════════════════════════════════════

section("3. .env file")

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")

if not os.path.isfile(ENV_PATH):
    fail(".env", "файл не найден")
else:
    ok(".env существует")

    # Parse without importing dotenv so this check works independently
    env_vars: dict[str, str] = {}
    with open(ENV_PATH, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            env_vars[key.strip()] = value.strip().strip('"').strip("'")

    REQUIRED_VARS = ["BOT_TOKEN", "SUPPORT_CHAT_ID", "SUPPORT_PHONE", "WEBAPP_URL"]
    for var in REQUIRED_VARS:
        value = env_vars.get(var, "")
        if value:
            # Mask token, show only first 8 chars
            display = value[:8] + "…" if var == "BOT_TOKEN" else value
            ok(f"{var} = {display}")
        else:
            fail(var, "переменная отсутствует или пустая в .env")


# ══════════════════════════════════════════════════════════════════════════════
# 4. Database
# ══════════════════════════════════════════════════════════════════════════════

section("4. Database (taxi.db)")

DB_PATH = os.path.join(os.path.dirname(__file__), "taxi.db")
REQUIRED_TABLES = [
    "users", "drivers", "orders", "messages",
    "abuse_log", "order_rejections", "blocklist",
]

if not os.path.isfile(DB_PATH):
    fail("taxi.db", "файл не найден — запусти main.py или migrate.py")
else:
    ok("taxi.db существует")
    try:
        con = sqlite3.connect(DB_PATH)
        cur = con.execute("SELECT name FROM sqlite_master WHERE type='table'")
        existing = {row[0] for row in cur.fetchall()}
        con.close()
        for table in REQUIRED_TABLES:
            if table in existing:
                ok(f"таблица {table}")
            else:
                fail(f"таблица {table}", "не найдена — запусти migrate.py")
    except sqlite3.Error as exc:
        fail("taxi.db", f"ошибка чтения: {exc}")


# ══════════════════════════════════════════════════════════════════════════════
# 5. Project files
# ══════════════════════════════════════════════════════════════════════════════

section("5. Project files")

ROOT = os.path.dirname(__file__)
REQUIRED_FILES = [
    "main.py",
    "bot/config.py",
    "bot/states.py",
    "bot/utils.py",
    "bot/pricing.py",
    "bot/geocoder.py",
    "bot/scheduler.py",
    "bot/webapp_api.py",
    "bot/db/database.py",
    "bot/db/queries.py",
    "bot/handlers/common.py",
    "bot/handlers/client.py",
    "bot/handlers/driver.py",
    "bot/handlers/messages.py",
    "bot/handlers/intercity.py",
]

for rel in REQUIRED_FILES:
    path = os.path.join(ROOT, rel)
    if os.path.isfile(path):
        ok(rel)
    else:
        fail(rel, "файл не найден")


# ══════════════════════════════════════════════════════════════════════════════
# 6. Handler imports
# ══════════════════════════════════════════════════════════════════════════════

section("6. Handler imports")

# We need the project root on sys.path so bot.* packages resolve.
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Set a dummy BOT_TOKEN so config.py doesn't raise on import
os.environ.setdefault("BOT_TOKEN", "0:dummy")

HANDLER_MODULES = [
    "bot.db.database",
    "bot.db.queries",
    "bot.config",
    "bot.states",
    "bot.utils",
    "bot.pricing",
    "bot.geocoder",
    "bot.nav",
    "bot.keyboards.client_kb",
    "bot.keyboards.driver_kb",
    "bot.handlers.common",
    "bot.handlers.client",
    "bot.handlers.driver",
    "bot.handlers.messages",
    "bot.handlers.intercity",
    "bot.webapp_api",
]

for mod_name in HANDLER_MODULES:
    try:
        importlib.import_module(mod_name)
        ok(mod_name)
    except Exception as exc:
        fail(mod_name, str(exc))


# ══════════════════════════════════════════════════════════════════════════════
# 7. External services
# ══════════════════════════════════════════════════════════════════════════════

section("7. External services (timeout 5 s)")

SERVICES = [
    ("Telegram API",  "https://api.telegram.org"),
    ("Nominatim",     "https://nominatim.openstreetmap.org"),
    ("OSRM",          "https://router.project-osrm.org"),
]

for name, url in SERVICES:
    if http_get(url):
        ok(f"{name} ({url})")
    else:
        fail(f"{name} ({url})", "недоступен — проверь интернет-соединение")


# ══════════════════════════════════════════════════════════════════════════════
# Summary
# ══════════════════════════════════════════════════════════════════════════════

print(f"\n{'─' * 50}")
if not FAILURES:
    print(f"{GREEN}{BOLD}  Всё готово к запуску{RESET}")
else:
    print(f"{RED}{BOLD}  Найдено проблем: {len(FAILURES)}{RESET}")
    for i, msg in enumerate(FAILURES, 1):
        print(f"  {RED}{i}.{RESET} {msg}")
print()
