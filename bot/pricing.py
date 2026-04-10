"""
Fare calculation via OSRM (open-source routing).
Falls back to Haversine distance when OSRM is unavailable.
"""
import logging
import math
import re
import ssl
from datetime import datetime, timezone

import aiohttp

logger = logging.getLogger(__name__)

_OSRM_BASE = "https://router.project-osrm.org/route/v1/driving"
_TIMEOUT   = aiohttp.ClientTimeout(total=5)
_HEADERS   = {"User-Agent": "TaxiBot/1.0"}

# Reuse same SSL workaround as geocoder (macOS CA bundle issue)
_ssl_ctx = ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode    = ssl.CERT_NONE

# ── Tariff grid ───────────────────────────────────────────────────────────────

CITY_TIERS: dict = {
    "tier1": {
        "cities": [
            "Москва", "Санкт-Петербург", "Новосибирск",
            "Екатеринбург", "Казань", "Нижний Новгород",
            "Челябинск", "Самара", "Уфа", "Ростов-на-Дону",
            "Краснодар", "Омск", "Красноярск", "Воронеж",
            "Пермь", "Волгоград",
        ],
        "base_fare":        135,
        "per_km":           41,
        "per_min":          7,
        "min_fare":         225,
        "night_multiplier": 1.3,
        "surge_hours": {
            "morning": (7, 10),
            "evening": (17, 20),
        },
        "surge_multiplier": 1.4,
    },
    "tier2": {
        "cities": [
            "Саратов", "Тюмень", "Тольятти", "Махачкала",
            "Барнаул", "Ижевск", "Хабаровск", "Ульяновск",
            "Иркутск", "Владивосток", "Ярославль", "Томск",
            "Оренбург", "Кемерово", "Новокузнецк", "Рязань",
            "Астрахань", "Набережные Челны", "Пенза", "Киров",
        ],
        "base_fare":        90,
        "per_km":           32,
        "per_min":          5,
        "min_fare":         162,
        "night_multiplier": 1.2,
        "surge_hours":      None,
        "surge_multiplier": 1.0,
    },
    "tier3": {
        "cities": [],           # default catch-all
        "base_fare":        80,
        "per_km":           25,
        "per_min":          5,
        "min_fare":         150,
        "night_multiplier": 1.2,
        "surge_hours":      None,
        "surge_multiplier": 1.0,
    },
}


# ── Tier lookup ───────────────────────────────────────────────────────────────

def get_city_tier(city_name: str) -> dict:
    """
    Return the tier dict for the given city name.
    Uses whole-word matching so "Иркутск" does not match "Иркутская область".
    Falls back to tier3 if no match.
    """
    name_lower = city_name.lower()
    for tier_key in ("tier1", "tier2"):
        tier = CITY_TIERS[tier_key]
        for city in tier["cities"]:
            pattern = r"\b" + re.escape(city.lower()) + r"\b"
            if re.search(pattern, name_lower):
                return tier
    return CITY_TIERS["tier3"]


# ── Time multiplier ───────────────────────────────────────────────────────────

def get_current_multiplier(tier: dict) -> float:
    """
    Return the fare multiplier based on current UTC hour.
    Night 22-06 → night_multiplier.
    Surge rush hours (tier1 only) → surge_multiplier.
    Higher of the two applies; 1.0 when neither.
    """
    hour = datetime.now(timezone.utc).hour
    mult = 1.0

    # Night tariff
    if hour >= 22 or hour < 6:
        mult = max(mult, tier["night_multiplier"])

    # Rush-hour surge
    surge_hours = tier.get("surge_hours")
    surge_mult  = tier.get("surge_multiplier", 1.0)
    if surge_hours and surge_mult > 1.0:
        for _, (start, end) in surge_hours.items():
            if start <= hour < end:
                mult = max(mult, surge_mult)
                break

    return mult


# ── Distance helpers ──────────────────────────────────────────────────────────

def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometres."""
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi       = math.radians(lat2 - lat1)
    dlambda    = math.radians(lon2 - lon1)
    a = (math.sin(dphi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2)
    return R * 2 * math.asin(math.sqrt(a))


async def _osrm_route(
    lat_a: float, lon_a: float,
    lat_b: float, lon_b: float,
) -> tuple[float, float] | None:
    """
    Query OSRM for driving distance and duration.
    Returns (distance_km, duration_min) or None on any error.
    """
    url = f"{_OSRM_BASE}/{lon_a},{lat_a};{lon_b},{lat_b}"
    connector = aiohttp.TCPConnector(ssl=_ssl_ctx)
    try:
        async with aiohttp.ClientSession(
            headers=_HEADERS, timeout=_TIMEOUT, connector=connector
        ) as session:
            async with session.get(url, params={"overview": "false"}) as resp:
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        route = data["routes"][0]
        return route["distance"] / 1000, route["duration"] / 60
    except Exception as exc:
        logger.warning("OSRM request failed: %s", exc)
        return None


# ── Main entry point ──────────────────────────────────────────────────────────

async def calculate_fare(
    lat_a: float,
    lon_a: float,
    lat_b: float,
    lon_b: float,
    city_name: str,
) -> dict:
    """
    Calculate fare for a trip.

    Returns::

        {
            "distance_km":  float,
            "duration_min": float,
            "price":        int,        # rounded to 10 ₽, ≥ min_fare
            "multiplier":   float,
            "is_surge":     bool,
        }
    """
    tier = get_city_tier(city_name)
    multiplier = get_current_multiplier(tier)
    is_surge   = multiplier > 1.0

    # Try OSRM first
    osrm = await _osrm_route(lat_a, lon_a, lat_b, lon_b)

    if osrm:
        distance_km, duration_min = osrm
    else:
        # Fallback: Haversine + 30 % detour factor, speed 24 km/h
        distance_km  = haversine(lat_a, lon_a, lat_b, lon_b) * 1.3
        duration_min = (distance_km / 24) * 60

    raw_price = (
        tier["base_fare"]
        + distance_km  * tier["per_km"]
        + duration_min * tier["per_min"]
    ) * multiplier

    price = max(int(round(raw_price / 10) * 10), tier["min_fare"])

    return {
        "distance_km":  round(distance_km,  1),
        "duration_min": round(duration_min, 1),
        "price":        price,
        "multiplier":   multiplier,
        "is_surge":     is_surge,
    }


# ── Stars conversion ──────────────────────────────────────────────────────────

_STARS_RATE = 1.75  # рублей за 1 Star (апрель 2026)


def rubles_to_stars(amount_rub: int) -> int:
    """Convert a ruble fare to Telegram Stars (minimum 1)."""
    return max(1, round(amount_rub / _STARS_RATE))


# Keyed by ISO currency code
_CURRENCIES: dict[str, tuple[str, float]] = {
    "RUB": ("₽",    1.0),
    "USD": ("$",    0.0118),
    "EUR": ("€",    0.0108),
    "UAH": ("₴",    0.42),
    "KZT": ("₸",    5.1),
    "TRY": ("₺",    0.38),
    "CNY": ("¥",    0.085),
    "JPY": ("¥",    1.72),
    "GBP": ("£",    0.0092),
    "CHF": ("Fr",   0.0100),
    "INR": ("₹",    0.98),
    "BRL": ("R$",   0.058),
    "IDR": ("Rp",   182),
    "AED": ("د.إ",  0.043),
    "THB": ("฿",    0.39),
    "VND": ("₫",    270),
    "KRW": ("₩",    15.2),
    "PLN": ("zł",   0.043),
    "BYN": ("Br",   0.033),
    "UZS": ("soʻm", 136),
    "GEL": ("₾",    0.029),
    "AMD": ("֏",    4.3),
    "RON": ("lei",  0.050),
    "SEK": ("kr",   0.11),
    "AZN": ("₼",    0.019),
    "SAR": ("ر.س",  0.044),
    "IRR": ("﷼",    465),
    "NGN": ("₦",    17.5),
    "PHP": ("₱",    0.63),
}

# Maps language code → default ISO currency code
LANG_TO_CURRENCY: dict[str, str] = {
    "ru": "RUB", "uk": "UAH", "be": "BYN",
    "en": "USD", "tl": "PHP", "ha": "NGN",
    "de": "EUR", "fr": "EUR", "es": "EUR", "it": "EUR", "nl": "EUR", "pt": "BRL",
    "pl": "PLN", "ro": "RON", "sv": "SEK",
    "kk": "KZT", "uz": "UZS",
    "ka": "GEL", "hy": "AMD", "az": "AZN",
    "tr": "TRY",
    "zh": "CNY", "ja": "JPY", "ko": "KRW",
    "hi": "INR", "id": "IDR", "th": "THB", "vi": "VND",
    "ar": "SAR", "fa": "IRR",
}

# Top-15 currencies shown in first keyboard page
TOP_CURRENCIES = ["USD", "EUR", "GBP", "CHF", "JPY", "CNY", "RUB", "UAH", "TRY", "INR", "IDR", "BRL", "AED", "SAR", "KZT"]


def format_price(amount_rub: int, currency_code: str = "USD") -> str:
    """Convert rubles to local currency string for the given ISO currency code."""
    symbol, rate = _CURRENCIES.get(currency_code, ("$", 0.011))
    converted = round(amount_rub * rate)
    return f"{converted} {symbol}"
