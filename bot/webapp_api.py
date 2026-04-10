"""
aiohttp.web REST API for the TaxiProject WebApp.
Runs on port 8080, parallel to the aiogram bot.

Security layers (applied in order):
  cors_middleware   — restricts Access-Control-Allow-Origin to WEBAPP_URL / ngrok
  auth_middleware   — verifies Telegram initData HMAC; attaches auth_tg_id
  rate_limit        — per-user bucket counters (in-memory, TTL-based)
  error_middleware  — converts unhandled exceptions to JSON 500

Endpoints
---------
GET  /api/user/{tg_id}
GET  /api/geocode?q=…&city=…
GET  /api/reverse?lat=…&lon=…
POST /api/order/calculate
POST /api/order/create
POST /api/orders
GET  /api/order/{order_id}/status
GET  /api/order/{order_id}/driver_location
POST /api/driver/location
POST /api/driver/accept
POST /api/driver/reject
POST /api/driver/start
POST /api/driver/complete
POST /api/driver/online
POST /api/orders/{order_id}/cancel
GET  /api/client/{tg_id}/active_order
GET  /api/driver/{tg_id}/active_order
GET  /api/driver/{tg_id}/pending_order
GET  /api/driver/{tg_id}
"""
import asyncio
import hashlib
import html
import hmac
import json
import logging
import time
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlparse

from aiohttp import web

from bot.config import BOT_TOKEN, WEBAPP_URL
from bot.db.database import get_db
from bot.db import queries as q
from bot.geocoder import search_address, GeocoderError, _get as _geo_get, reverse_geocode
from bot.i18n import t
from bot.pricing import calculate_fare
from bot import bot_instance
from bot.security_log import log_security_event

logger = logging.getLogger(__name__)


# ── JSON helper ────────────────────────────────────────────────────────────────

def _json(data, status: int = 200) -> web.Response:
    return web.Response(
        text=json.dumps(data, ensure_ascii=False, default=str),
        status=status,
        content_type="application/json",
    )


def _row(row) -> dict | None:
    return dict(row) if row is not None else None


# ── Telegram initData verification ────────────────────────────────────────────

def _verify_init_data(init_data_raw: str) -> int | None:
    """
    Verify Telegram WebApp initData HMAC-SHA256 signature.
    Returns the authenticated tg_id on success, None on any failure.

    Algorithm (https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app):
      secret  = HMAC-SHA256("WebAppData", bot_token)
      check   = "\n".join(sorted(key=value pairs, excluding hash))
      computed = HMAC-SHA256(secret, check)
    """
    try:
        parsed = dict(parse_qsl(init_data_raw, keep_blank_values=True))
        hash_str = parsed.pop("hash", "")
        if not hash_str:
            return None

        data_check = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))

        secret = hmac.new(
            b"WebAppData",
            BOT_TOKEN.encode(),
            hashlib.sha256,
        ).digest()

        computed = hmac.new(
            secret,
            data_check.encode(),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(computed, hash_str):
            return None

        user_data = json.loads(parsed.get("user", "{}"))
        tg_id = int(user_data.get("id", 0))
        return tg_id if tg_id > 0 else None
    except Exception:
        return None


# ── Rate limiter ───────────────────────────────────────────────────────────────

# endpoint_bucket → (max_requests, window_seconds)
_RATE_RULES: dict[str, tuple[int, float]] = {
    "geocode":         (10, 10.0),   # 10 req / 10 s
    "order_create":    (3,  60.0),   # 3  req / 60 s
    "driver_location": (1,  5.0),    # 1  req / 5  s
    "default":         (30, 60.0),   # 30 req / 60 s
}
_rate_history: dict[str, list[float]] = {}


def _endpoint_bucket(path: str) -> str:
    if "/geocode" in path or "/reverse" in path:
        return "geocode"
    if path.rstrip("/").endswith("/orders") or "/order/create" in path:
        return "order_create"
    if "/driver/location" in path:
        return "driver_location"
    return "default"


def _rate_ok(tg_id: int, bucket: str) -> bool:
    """Return True if the request is within the rate limit for this bucket."""
    limit, window = _RATE_RULES[bucket]
    key = f"{tg_id}:{bucket}"
    now = time.monotonic()
    history = [t for t in _rate_history.get(key, []) if now - t < window]
    if len(history) >= limit:
        _rate_history[key] = history
        return False
    history.append(now)
    _rate_history[key] = history
    return True


# ── Input validation ───────────────────────────────────────────────────────────

_VALID_PAYMENTS = {"cash", "card", "crypto", "stars", "USDT"}


def _int_field(val, name: str, min_val: int = 1) -> int:
    try:
        v = int(val)
        if v < min_val:
            raise ValueError
        return v
    except (TypeError, ValueError):
        raise web.HTTPBadRequest(reason=f"Invalid {name}")


def _float_field(val, name: str, lo: float, hi: float) -> float:
    try:
        v = float(val)
        if not (lo <= v <= hi):
            raise ValueError
        return v
    except (TypeError, ValueError):
        raise web.HTTPBadRequest(reason=f"Invalid {name}: must be [{lo}, {hi}]")


def _str_field(val, name: str, max_len: int = 500) -> str:
    if not isinstance(val, str) or not val.strip():
        raise web.HTTPBadRequest(reason=f"Invalid {name}")
    if len(val) > max_len:
        raise web.HTTPBadRequest(reason=f"{name} too long (max {max_len})")
    return val.strip()


def _payment_field(val) -> str:
    if val not in _VALID_PAYMENTS:
        raise web.HTTPBadRequest(reason="Invalid payment_method")
    return val


def _price_field(val) -> int | None:
    if val is None:
        return None
    try:
        v = int(val)
        if not (0 <= v <= 100_000):
            raise ValueError
        return v
    except (TypeError, ValueError):
        raise web.HTTPBadRequest(reason="Invalid price: must be 0–100000")


# ── CORS ───────────────────────────────────────────────────────────────────────

def _origin_allowed(origin: str) -> bool:
    if not origin:
        return True  # non-browser (bot internals, curl in dev)
    if origin == WEBAPP_URL:
        return True
    try:
        host = urlparse(origin).hostname or ""
        if host.endswith(".ngrok-free.app") or host.endswith(".ngrok-free.dev"):
            return True
    except Exception:
        pass
    return False


@web.middleware
async def cors_middleware(request: web.Request, handler):
    origin = request.headers.get("Origin", "")
    if request.method == "OPTIONS":
        resp = web.Response(status=204)
    else:
        resp = await handler(request)
    if _origin_allowed(origin):
        resp.headers["Access-Control-Allow-Origin"]  = origin or "*"
        resp.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type,X-Telegram-Init-Data"
    return resp


# ── Auth + rate-limit middleware ───────────────────────────────────────────────

@web.middleware
async def auth_middleware(request: web.Request, handler):
    # OPTIONS preflight does not carry credentials
    if request.method == "OPTIONS":
        return await handler(request)

    init_data = request.headers.get("X-Telegram-Init-Data", "")
    if not init_data:
        await log_security_event(
            "unauthorized_access", 0,
            f"Missing initData: {request.method} {request.path}",
        )
        return _json({"error": "Unauthorized"}, status=401)

    tg_id = _verify_init_data(init_data)
    if tg_id is None:
        await log_security_event(
            "unauthorized_access", 0,
            f"Invalid initData signature: {request.method} {request.path}",
        )
        return _json({"error": "Forbidden"}, status=403)

    request["auth_tg_id"] = tg_id

    bucket = _endpoint_bucket(request.path)
    if not _rate_ok(tg_id, bucket):
        await log_security_event(
            "rate_limit_exceeded", tg_id,
            f"{request.method} {request.path} bucket={bucket}",
        )
        return _json({"error": "Too Many Requests"}, status=429)

    return await handler(request)


# ── Error middleware ───────────────────────────────────────────────────────────

@web.middleware
async def error_middleware(request: web.Request, handler):
    try:
        return await handler(request)
    except web.HTTPException:
        raise
    except Exception:
        logger.exception("Unhandled error in %s %s", request.method, request.path)
        return _json({"error": "Internal server error"}, status=500)


# ── Bot push notification helper ──────────────────────────────────────────────

async def _notify(tg_id: int, text: str) -> None:
    """Send a push notification via the bot. Never raises."""
    try:
        if bot_instance.bot:
            await bot_instance.bot.send_message(chat_id=tg_id, text=text, parse_mode="HTML")
    except Exception as exc:
        logger.warning("Failed to notify tg_id=%s: %s", tg_id, exc)


async def _user_lang(tg_id: int) -> str:
    """Return stored language for tg_id, defaulting to 'en'."""
    user = await q.get_user(tg_id)
    if user:
        row = dict(user) if not isinstance(user, dict) else user
        return row.get("language") or "en"
    return "en"


# ── Authorization helpers ─────────────────────────────────────────────────────

async def _order_belongs_to(order_id: int, tg_id: int) -> bool:
    """True if tg_id is the client or the assigned driver of this order."""
    async with get_db() as db:
        async with db.execute(
            """
            SELECT 1 FROM orders o
            LEFT JOIN drivers d ON o.driver_id = d.id
            LEFT JOIN users   u ON d.user_id   = u.id
            WHERE o.id = ? AND (o.client_tg_id = ? OR u.tg_id = ?)
            """,
            (order_id, tg_id, tg_id),
        ) as cur:
            return (await cur.fetchone()) is not None


async def _order_driver_tg_id(order_id: int) -> int | None:
    """Return the tg_id of the driver currently assigned to this order."""
    async with get_db() as db:
        async with db.execute(
            """
            SELECT u.tg_id FROM orders o
            JOIN drivers d ON o.driver_id = d.id
            JOIN users   u ON d.user_id   = u.id
            WHERE o.id = ?
            """,
            (order_id,),
        ) as cur:
            row = await cur.fetchone()
    return row[0] if row else None


# ── GET /api/user/{tg_id} ─────────────────────────────────────────────────────

async def get_user(request: web.Request) -> web.Response:
    tg_id      = _int_field(request.match_info["tg_id"], "tg_id")
    auth_tg_id = request["auth_tg_id"]

    user = _row(await q.get_user(tg_id))
    if not user:
        return _json({"error": "not found"}, status=404)

    if auth_tg_id == tg_id:
        # Full profile — only the user can see their own phone / coordinates
        return _json({
            "tg_id":           user["tg_id"],
            "username":        user.get("username", ""),
            "full_name":       user.get("full_name", ""),
            "is_driver":       bool(user.get("is_driver")),
            "city_name":       user.get("city_name"),
            "city_lat":        user.get("city_lat"),
            "city_lon":        user.get("city_lon"),
            "phone_number":    user.get("phone_number"),
            "default_payment": user.get("default_payment", "cash"),
            "language":        user.get("language", "en") or "en",
            "currency":        user.get("currency", "USD") or "USD",
        })

    # Public profile — name and driver flag only; no sensitive fields
    await log_security_event(
        "unauthorized_access", auth_tg_id,
        f"Requested profile of tg_id={tg_id} — returning public data only",
        severity="info",
    )
    return _json({
        "tg_id":     user["tg_id"],
        "full_name": user.get("full_name", ""),
        "is_driver": bool(user.get("is_driver")),
    })


# ── GET /api/geocode ──────────────────────────────────────────────────────────

async def geocode(request: web.Request) -> web.Response:
    query = request.rel_url.query.get("q", "").strip()
    city  = request.rel_url.query.get("city", "").strip()
    lang  = request.rel_url.query.get("lang", "en").strip() or "en"
    if not query:
        return _json([])
    accept_lang = f"{lang},en;q=0.8"
    try:
        city_lat = request.rel_url.query.get("city_lat")
        city_lon = request.rel_url.query.get("city_lon")
        if city_lat and city_lon:
            results = await search_address(query, city,
                                           float(city_lat), float(city_lon), lang=lang)
        else:
            results = await _geo_get({
                "q":               f"{query}, {city}" if city else query,
                "format":          "json",
                "accept-language": accept_lang,
                "limit":           10,
                "addressdetails":  "1",
                "extratags":       "1",
            })
        if len(results) < 3 and city_lat and city_lon:
            try:
                fallback = await _geo_get({
                    "q":               f"{query}, {city}" if city else query,
                    "format":          "json",
                    "accept-language": accept_lang,
                    "limit":           10,
                    "addressdetails":  "1",
                    "extratags":       "1",
                })
                seen = {(round(r["lat"], 4), round(r["lon"], 4)) for r in results}
                for r in fallback:
                    key = (round(r["lat"], 4), round(r["lon"], 4))
                    if key not in seen:
                        results.append(r)
                        seen.add(key)
            except GeocoderError:
                pass
    except GeocoderError:
        results = []
    out = [{"name": r["name"], "lat": r["lat"], "lon": r["lon"]} for r in results[:10]]
    return _json(out)


# ── GET /api/reverse ──────────────────────────────────────────────────────────

async def reverse(request: web.Request) -> web.Response:
    try:
        lat = _float_field(request.rel_url.query.get("lat"), "lat", -90.0, 90.0)
        lon = _float_field(request.rel_url.query.get("lon"), "lon", -180.0, 180.0)
    except web.HTTPBadRequest:
        return _json({"error": "lat and lon are required and must be valid coordinates"}, status=400)
    lang = request.rel_url.query.get("lang", "en").strip() or "en"
    name = await reverse_geocode(lat, lon, lang=lang)
    return _json({"name": name or f"{lat:.5f}, {lon:.5f}"})


# ── POST /api/order/calculate ─────────────────────────────────────────────────

async def order_calculate(request: web.Request) -> web.Response:
    body       = await request.json()
    tg_id      = _int_field(body.get("tg_id"), "tg_id")
    auth_tg_id = request["auth_tg_id"]

    if auth_tg_id != tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"order/calculate: tried to use tg_id={tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    lat_a = _float_field(body.get("lat_a"), "lat_a", -90.0, 90.0)
    lon_a = _float_field(body.get("lon_a"), "lon_a", -180.0, 180.0)
    lat_b = _float_field(body.get("lat_b"), "lat_b", -90.0, 90.0)
    lon_b = _float_field(body.get("lon_b"), "lon_b", -180.0, 180.0)

    user      = _row(await q.get_user(tg_id))
    city_name = (user or {}).get("city_name") or ""
    result    = await calculate_fare(lat_a, lon_a, lat_b, lon_b, city_name)
    return _json({
        "distance_km":  result["distance_km"],
        "duration_min": result["duration_min"],
        "price":        result["price"],
        "is_surge":     result["is_surge"],
    })


# ── POST /api/order/create  &  POST /api/orders ───────────────────────────────

async def order_create(request: web.Request) -> web.Response:
    body          = await request.json()
    client_tg_id  = _int_field(body.get("client_tg_id") or body.get("tg_id"), "client_tg_id")
    auth_tg_id    = request["auth_tg_id"]

    if auth_tg_id != client_tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"order/create: tried to create order for tg_id={client_tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    point_a        = _str_field(body.get("point_a"), "point_a")
    point_b        = _str_field(body.get("point_b"), "point_b")
    payment_method = _payment_field(body.get("payment_method"))
    price          = _price_field(body.get("price"))

    raw_car_class = body.get("car_class", "economy")
    if raw_car_class not in ("economy", "comfort", "business"):
        raw_car_class = "economy"

    lat_a = body.get("point_a_lat") or body.get("lat_a")
    lon_a = body.get("point_a_lon") or body.get("lon_a")
    lat_b = body.get("point_b_lat") or body.get("lat_b")
    lon_b = body.get("point_b_lon") or body.get("lon_b")

    if lat_a is not None:
        lat_a = _float_field(lat_a, "point_a_lat", -90.0,  90.0)
        lon_a = _float_field(lon_a, "point_a_lon", -180.0, 180.0)
    if lat_b is not None:
        lat_b = _float_field(lat_b, "point_b_lat", -90.0,  90.0)
        lon_b = _float_field(lon_b, "point_b_lon", -180.0, 180.0)

    order_id = await q.create_order(
        client_tg_id   = client_tg_id,
        point_a        = point_a,
        point_b        = point_b,
        payment_method = payment_method,
        point_a_lat    = lat_a,
        point_a_lon    = lon_a,
        point_b_lat    = lat_b,
        point_b_lon    = lon_b,
        price          = price,
        car_class      = raw_car_class,
    )
    await _notify(client_tg_id, t("searching_driver", await _user_lang(client_tg_id)))
    return _json({"order_id": order_id, "status": "pending"})


async def orders_create(request: web.Request) -> web.Response:
    return await order_create(request)


# ── GET /api/order/{order_id}/status ─────────────────────────────────────────

async def order_status(request: web.Request) -> web.Response:
    order_id   = _int_field(request.match_info["order_id"], "order_id")
    auth_tg_id = request["auth_tg_id"]

    if not await _order_belongs_to(order_id, auth_tg_id):
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"order_status: order_id={order_id} does not belong to this user",
        )
        return _json({"error": "Forbidden"}, status=403)

    async with get_db() as db:
        async with db.execute(
            """
            SELECT o.status,
                   u.full_name    AS driver_name,
                   d.phone_number AS driver_phone,
                   d.car_brand, d.car_number, d.crypto_wallet
            FROM orders o
            LEFT JOIN drivers d ON o.driver_id = d.id
            LEFT JOIN users   u ON d.user_id   = u.id
            WHERE o.id = ?
            """,
            (order_id,),
        ) as cur:
            row = _row(await cur.fetchone())

    if not row:
        return _json({"error": "not found"}, status=404)

    return _json({
        "status":        row["status"],
        "driver_name":   row.get("driver_name"),
        "driver_phone":  row.get("driver_phone"),
        "car_brand":     row.get("car_brand"),
        "car_number":    row.get("car_number"),
        "crypto_wallet": row.get("crypto_wallet"),
    })


# ── GET /api/order/{order_id}/driver_location ─────────────────────────────────

async def order_driver_location(request: web.Request) -> web.Response:
    order_id   = _int_field(request.match_info["order_id"], "order_id")
    auth_tg_id = request["auth_tg_id"]

    if not await _order_belongs_to(order_id, auth_tg_id):
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver_location: order_id={order_id} does not belong to this user",
        )
        return _json({"error": "Forbidden"}, status=403)

    async with get_db() as db:
        async with db.execute(
            """
            SELECT d.last_lat, d.last_lon
            FROM orders  o
            JOIN drivers d ON o.driver_id = d.id
            WHERE o.id = ?
              AND o.status IN ('accepted', 'in_progress')
            """,
            (order_id,),
        ) as cur:
            row = _row(await cur.fetchone())

    if row and row.get("last_lat") is not None:
        return _json({"lat": row["last_lat"], "lon": row["last_lon"]})
    return _json({"lat": None, "lon": None})


# ── POST /api/driver/location ─────────────────────────────────────────────────

async def driver_location(request: web.Request) -> web.Response:
    body       = await request.json()
    tg_id      = _int_field(body.get("tg_id"), "tg_id")
    auth_tg_id = request["auth_tg_id"]

    if auth_tg_id != tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver/location: tried to update location for tg_id={tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    lat = _float_field(body.get("lat"), "lat", -90.0,  90.0)
    lon = _float_field(body.get("lon"), "lon", -180.0, 180.0)
    now = datetime.now(timezone.utc).isoformat()

    async with get_db() as db:
        await db.execute(
            """
            UPDATE drivers SET last_lat = ?, last_lon = ?, last_seen = ?
            WHERE user_id = (SELECT id FROM users WHERE tg_id = ?)
            """,
            (lat, lon, now, tg_id),
        )
        await db.commit()
    return _json({"ok": True})


# ── GET /api/driver/{tg_id} ───────────────────────────────────────────────────

async def driver_info(request: web.Request) -> web.Response:
    tg_id  = _int_field(request.match_info["tg_id"], "tg_id")
    driver = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        return _json({"error": "driver not found"}, status=404)
    # Public driver info — no phone exposed here
    return _json({
        "id":         driver["id"],
        "is_online":  bool(driver.get("is_online")),
        "car_brand":  driver.get("car_brand", ""),
        "car_number": driver.get("car_number", ""),
    })


# ── GET /api/driver/{tg_id}/active_order ─────────────────────────────────────

async def driver_active_order(request: web.Request) -> web.Response:
    tg_id      = _int_field(request.match_info["tg_id"], "tg_id")
    auth_tg_id = request["auth_tg_id"]

    if auth_tg_id != tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver/active_order: tried to read tg_id={tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    driver = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        return _json({"order": None})

    async with get_db() as db:
        async with db.execute(
            """
            SELECT o.id, o.status, o.point_a, o.point_b,
                   o.point_a_lat, o.point_a_lon, o.point_b_lat, o.point_b_lon,
                   o.price, o.payment_method,
                   u.phone_number AS client_phone, u.full_name AS client_name
            FROM orders o
            JOIN users u ON o.client_tg_id = u.tg_id
            WHERE o.driver_id = ? AND o.status IN ('accepted', 'in_progress')
            LIMIT 1
            """,
            (driver["id"],),
        ) as cur:
            row = _row(await cur.fetchone())

    if not row:
        return _json({"order": None})
    return _json({"order": {
        "id":             row["id"],
        "status":         row["status"],
        "point_a":        row["point_a"],
        "point_b":        row["point_b"],
        "point_a_lat":    row.get("point_a_lat"),
        "point_a_lon":    row.get("point_a_lon"),
        "point_b_lat":    row.get("point_b_lat"),
        "point_b_lon":    row.get("point_b_lon"),
        "price":          row.get("price"),
        "payment_method": row["payment_method"],
        "client_phone":   row.get("client_phone"),
        "client_name":    row.get("client_name"),
    }})


# ── GET /api/driver/{tg_id}/pending_order ────────────────────────────────────

async def driver_pending_order(request: web.Request) -> web.Response:
    tg_id      = _int_field(request.match_info["tg_id"], "tg_id")
    auth_tg_id = request["auth_tg_id"]

    if auth_tg_id != tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver/pending_order: tried to read tg_id={tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    # Verify this user is actually a registered driver
    driver = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        return _json({"error": "driver not found"}, status=404)

    async with get_db() as db:
        async with db.execute(
            """
            SELECT o.id, o.point_a, o.point_b,
                   o.point_a_lat, o.point_a_lon,
                   o.price, o.payment_method
            FROM orders o
            WHERE o.status = 'pending'
              AND o.id NOT IN (
                  SELECT order_id FROM order_rejections WHERE driver_tg_id = ?
              )
            ORDER BY o.created_at ASC
            LIMIT 1
            """,
            (tg_id,),
        ) as cur:
            row = _row(await cur.fetchone())

    if not row:
        return _json({"order": None})
    return _json({"order": {
        "id":             row["id"],
        "point_a":        row["point_a"],
        "point_b":        row["point_b"],
        "point_a_lat":    row.get("point_a_lat"),
        "point_a_lon":    row.get("point_a_lon"),
        "price":          row.get("price"),
        "payment_method": row["payment_method"],
    }})


# ── POST /api/driver/accept ───────────────────────────────────────────────────

async def driver_accept(request: web.Request) -> web.Response:
    body       = await request.json()
    tg_id      = _int_field(body.get("tg_id"), "tg_id")
    order_id   = _int_field(body.get("order_id"), "order_id")
    auth_tg_id = request["auth_tg_id"]

    if auth_tg_id != tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver/accept: tried to accept as tg_id={tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    driver = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        return _json({"ok": False, "error": "driver not found"}, status=404)

    ok = await q.accept_order(order_id, driver["id"])
    if not ok:
        return _json({"ok": False, "error": "order already taken"}, status=409)

    order = _row(await q.get_order(order_id))
    if order:
        user         = _row(await q.get_user(tg_id))
        c_lang       = await _user_lang(order["client_tg_id"])
        driver_name  = html.escape((user or {}).get("full_name") or t("role_driver", c_lang))
        driver_phone = html.escape(driver.get("phone_number") or (user or {}).get("phone_number") or "")
        car_info     = html.escape(" ".join(filter(None, [driver.get("car_brand"), driver.get("car_number")])))
        phone_line   = f"\n📞 {driver_phone}" if driver_phone else ""
        car_line     = f"\n🚗 {car_info}" if car_info else ""
        await _notify(
            order["client_tg_id"],
            t("driver_accepted_notify", c_lang, driver_name=driver_name) + car_line + phone_line,
        )
    return _json({"ok": True})


# ── POST /api/driver/reject ───────────────────────────────────────────────────

async def driver_reject(request: web.Request) -> web.Response:
    body       = await request.json()
    tg_id      = _int_field(body.get("tg_id"), "tg_id")
    order_id   = _int_field(body.get("order_id"), "order_id")
    auth_tg_id = request["auth_tg_id"]

    if auth_tg_id != tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver/reject: tried to reject as tg_id={tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    await q.add_order_rejection(order_id, tg_id)
    return _json({"ok": True})


# ── POST /api/driver/start ────────────────────────────────────────────────────

async def driver_start(request: web.Request) -> web.Response:
    body       = await request.json()
    order_id   = _int_field(body.get("order_id"), "order_id")
    auth_tg_id = request["auth_tg_id"]

    driver_tg_id = await _order_driver_tg_id(order_id)
    if driver_tg_id != auth_tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver/start: order_id={order_id} not assigned to this driver",
        )
        return _json({"error": "Forbidden"}, status=403)

    await q.update_order_status(order_id, "in_progress")
    order = _row(await q.get_order(order_id))
    if order:
        c_lang = await _user_lang(order["client_tg_id"])
        await _notify(order["client_tg_id"], t("driver_waiting_you", c_lang))
    return _json({"ok": True})


# ── POST /api/driver/complete ─────────────────────────────────────────────────

async def driver_complete(request: web.Request) -> web.Response:
    body       = await request.json()
    order_id   = _int_field(body.get("order_id"), "order_id")
    auth_tg_id = request["auth_tg_id"]

    driver_tg_id = await _order_driver_tg_id(order_id)
    if driver_tg_id != auth_tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver/complete: order_id={order_id} not assigned to this driver",
        )
        return _json({"error": "Forbidden"}, status=403)

    await q.update_order_status(order_id, "done")
    order = _row(await q.get_order(order_id))
    if order:
        c_lang = await _user_lang(order["client_tg_id"])
        await _notify(order["client_tg_id"], t("ride_completed_notify", c_lang))
    return _json({"ok": True})


# ── POST /api/driver/online ───────────────────────────────────────────────────

async def driver_online(request: web.Request) -> web.Response:
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.base import StorageKey
    from bot.states import DriverStates
    from bot.keyboards.driver_kb import driver_main_menu_kb

    body       = await request.json()
    tg_id      = _int_field(body.get("tg_id"), "tg_id")
    auth_tg_id = request["auth_tg_id"]

    if auth_tg_id != tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"driver/online: tried to set status for tg_id={tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    is_online = bool(body.get("is_online"))
    driver    = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        return _json({"ok": False, "error": "driver not found"}, status=404)

    if is_online and not driver.get("is_verified"):
        return _json({"ok": False, "error": "not_verified"}, status=403)

    await q.set_driver_online(driver["id"], is_online)

    # Sync FSM state and bot UI
    if bot_instance.storage and bot_instance.bot_id and bot_instance.bot:
        key = StorageKey(bot_id=bot_instance.bot_id, chat_id=tg_id, user_id=tg_id)
        ctx = FSMContext(storage=bot_instance.storage, key=key)

        lang = await _user_lang(tg_id)
        if is_online:
            await ctx.set_state(DriverStates.online_waiting)
            menu_text = t("driver_menu_online", lang)
        else:
            await ctx.set_state(DriverStates.main_menu)
            menu_text = t("driver_menu_offline", lang)

        try:
            await bot_instance.bot.send_message(
                chat_id=tg_id,
                text=menu_text,
                reply_markup=driver_main_menu_kb(is_online=is_online, lang=lang),
                parse_mode="HTML",
            )
        except Exception as exc:
            logger.warning("driver_online: failed to push bot message to %s: %s", tg_id, exc)

    return _json({"ok": True})


# ── GET /api/client/{tg_id}/active_order ─────────────────────────────────────

async def client_active_order(request: web.Request) -> web.Response:
    tg_id      = _int_field(request.match_info["tg_id"], "tg_id")
    auth_tg_id = request["auth_tg_id"]

    if auth_tg_id != tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"client/active_order: tried to read tg_id={tg_id}",
        )
        return _json({"error": "Forbidden"}, status=403)

    async with get_db() as db:
        async with db.execute(
            """
            SELECT o.id, o.status, o.point_a, o.point_b,
                   o.point_a_lat, o.point_a_lon, o.point_b_lat, o.point_b_lon,
                   o.price, o.payment_method,
                   u.full_name    AS driver_name,
                   d.phone_number AS driver_phone,
                   d.car_brand, d.car_number
            FROM orders o
            LEFT JOIN drivers d ON o.driver_id = d.id
            LEFT JOIN users   u ON d.user_id   = u.id
            WHERE o.client_tg_id = ?
              AND o.status IN ('pending', 'accepted', 'in_progress')
            ORDER BY o.created_at DESC
            LIMIT 1
            """,
            (tg_id,),
        ) as cur:
            row = _row(await cur.fetchone())

    if not row:
        return _json({"order": None})
    return _json({"order": {
        "id":             row["id"],
        "status":         row["status"],
        "point_a":        row["point_a"],
        "point_b":        row["point_b"],
        "point_a_lat":    row.get("point_a_lat"),
        "point_a_lon":    row.get("point_a_lon"),
        "point_b_lat":    row.get("point_b_lat"),
        "point_b_lon":    row.get("point_b_lon"),
        "price":          row.get("price"),
        "payment_method": row["payment_method"],
        "driver_name":    row.get("driver_name"),
        "driver_phone":   row.get("driver_phone"),
        "car_brand":      row.get("car_brand"),
        "car_number":     row.get("car_number"),
    }})


# ── POST /api/orders/{order_id}/cancel ───────────────────────────────────────

async def order_cancel(request: web.Request) -> web.Response:
    order_id   = _int_field(request.match_info["order_id"], "order_id")
    auth_tg_id = request["auth_tg_id"]

    order = _row(await q.get_order(order_id))
    if not order:
        return _json({"ok": False, "error": "not found"}, status=404)

    if order["client_tg_id"] != auth_tg_id:
        await log_security_event(
            "unauthorized_access", auth_tg_id,
            f"order/cancel: order_id={order_id} belongs to tg_id={order['client_tg_id']}",
        )
        return _json({"error": "Forbidden"}, status=403)

    if order["status"] not in ("pending", "accepted"):
        return _json({"ok": False, "error": "cannot cancel"}, status=409)

    await q.update_order_status(order_id, "cancelled")

    if order.get("driver_id"):
        async with get_db() as db:
            async with db.execute(
                "SELECT tg_id FROM users WHERE id = (SELECT user_id FROM drivers WHERE id = ?)",
                (order["driver_id"],),
            ) as cur:
                drv_row = await cur.fetchone()
        if drv_row:
            drv_lang = await _user_lang(drv_row[0])
            await _notify(drv_row[0], t("order_cancelled_by_client", drv_lang) + f" #{order_id}")

    return _json({"ok": True})


# ── POST /api/log ─────────────────────────────────────────────────────────────

async def client_log(request: web.Request) -> web.Response:
    try:
        data  = await request.json()
        level = str(data.get("level", "INFO"))[:16]
        msg   = str(data.get("msg",   ""))[:512]
        extra = data.get("extra", {})
        if not isinstance(extra, dict):
            extra = {}
        logger.info("[WEBAPP] [%s] %s | %s", level, msg, extra)
    except Exception:
        pass
    return _json({"ok": True})


# ── App factory ───────────────────────────────────────────────────────────────

def make_app() -> web.Application:
    app = web.Application(middlewares=[
        cors_middleware,    # 1. CORS headers
        auth_middleware,    # 2. Telegram initData verification + rate limiting
        error_middleware,   # 3. Unhandled exception → JSON 500
    ])
    app.router.add_route("GET",  "/api/user/{tg_id}",                    get_user)
    app.router.add_route("GET",  "/api/geocode",                          geocode)
    app.router.add_route("GET",  "/api/reverse",                          reverse)
    app.router.add_route("POST", "/api/order/calculate",                  order_calculate)
    app.router.add_route("POST", "/api/order/create",                     order_create)
    app.router.add_route("POST", "/api/orders",                           orders_create)
    app.router.add_route("GET",  "/api/order/{order_id}/status",          order_status)
    app.router.add_route("GET",  "/api/order/{order_id}/driver_location", order_driver_location)
    app.router.add_route("POST", "/api/driver/location",                  driver_location)
    app.router.add_route("POST", "/api/driver/accept",                    driver_accept)
    app.router.add_route("POST", "/api/driver/reject",                    driver_reject)
    app.router.add_route("POST", "/api/driver/start",                     driver_start)
    app.router.add_route("POST", "/api/driver/complete",                  driver_complete)
    app.router.add_route("POST", "/api/driver/online",                    driver_online)
    # More-specific sub-paths must come before the parameterised catch-all
    app.router.add_route("POST", "/api/orders/{order_id}/cancel",         order_cancel)
    app.router.add_route("GET",  "/api/client/{tg_id}/active_order",      client_active_order)
    app.router.add_route("GET",  "/api/driver/{tg_id}/active_order",      driver_active_order)
    app.router.add_route("GET",  "/api/driver/{tg_id}/pending_order",     driver_pending_order)
    app.router.add_route("GET",  "/api/driver/{tg_id}",                   driver_info)
    app.router.add_route("POST", "/api/log",                               client_log)
    return app


async def run_api(host: str = "0.0.0.0", port: int = 8080) -> None:
    """Start the aiohttp server. Called from main.py via asyncio.gather."""
    app    = make_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    await site.start()
    logger.info("WebApp API listening on http://%s:%d", host, port)
    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()
