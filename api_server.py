"""
FastAPI REST API for the TaxiProject WebApp.

Run alongside the bot:
    uvicorn api_server:app --host 0.0.0.0 --port 8000 --reload

All endpoints are prefixed /api to match the Vite proxy config.
Driver locations are kept in-memory (dict keyed by order_id) since they
update every 10 s and don't need to survive restarts.
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from bot.db.database import create_tables
from bot.db import queries as q
from bot.geocoder import search_address, GeocoderError
from bot.pricing import calculate_fare as _calculate_fare

logger = logging.getLogger(__name__)

# ── In-memory driver locations: { order_id: {lat, lon} } ─────────────────────
_driver_locations: dict[int, dict] = {}

# ── In-memory pending orders per driver: { driver_tg_id: order_row } ─────────
# Populated when the bot assigns a pending order; cleared on accept/reject.
# The bot is the source of truth for order state; the API only exposes it.


# ── App lifecycle ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_tables()
    logger.info("Database ready")
    yield


app = FastAPI(title="TaxiProject API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _row(row) -> dict | None:
    """Convert aiosqlite.Row to plain dict, or return None."""
    if row is None:
        return None
    return dict(row)


def _not_found(what: str = "Not found"):
    raise HTTPException(status_code=404, detail=what)


# ── Users ─────────────────────────────────────────────────────────────────────

@app.get("/api/user/{tg_id}")
async def get_user(tg_id: int):
    user = _row(await q.get_user(tg_id))
    if not user:
        _not_found("User not found")
    return user


# ── Client ────────────────────────────────────────────────────────────────────

@app.get("/api/client/{tg_id}/active_order")
async def client_active_order(tg_id: int):
    order = _row(await q.get_active_order_for_client(tg_id))
    return {"order": order}


class CreateOrderBody(BaseModel):
    client_tg_id:   int
    point_a:        str
    point_b:        str
    payment_method: str
    point_a_lat:    Optional[float] = None
    point_a_lon:    Optional[float] = None
    point_b_lat:    Optional[float] = None
    point_b_lon:    Optional[float] = None
    price:          Optional[int]   = None
    order_type:     str             = "city"
    scheduled_at:   Optional[str]   = None
    city_from:      Optional[str]   = None
    city_to:        Optional[str]   = None


@app.post("/api/orders")
async def create_order(body: CreateOrderBody):
    order_id = await q.create_order(
        client_tg_id   = body.client_tg_id,
        point_a        = body.point_a,
        point_b        = body.point_b,
        payment_method = body.payment_method,
        point_a_lat    = body.point_a_lat,
        point_a_lon    = body.point_a_lon,
        point_b_lat    = body.point_b_lat,
        point_b_lon    = body.point_b_lon,
        price          = body.price,
        order_type     = body.order_type,
        scheduled_at   = body.scheduled_at,
        city_from      = body.city_from,
        city_to        = body.city_to,
    )
    return {"order_id": order_id}


@app.post("/api/orders/{order_id}/cancel")
async def cancel_order(order_id: int):
    order = await q.get_order(order_id)
    if not order:
        _not_found("Order not found")
    await q.update_order_status(order_id, "cancelled")
    return {"ok": True}


# ── Geocode ───────────────────────────────────────────────────────────────────

@app.get("/api/geocode")
async def geocode(
    q_param:  str            = Query(...,     alias="q"),
    city:     str            = Query(default=""),
    city_lat: Optional[float] = Query(default=None),
    city_lon: Optional[float] = Query(default=None),
):
    """
    Search addresses. Pass city_lat/city_lon for bounded results,
    or just city (name) for a fallback unbounded search.
    """
    try:
        if city_lat is not None and city_lon is not None:
            results = await search_address(q_param, city, city_lat, city_lon)
        else:
            # No coordinates — do an unbounded city-scoped search
            from bot.geocoder import _get as _geo_get
            results = await _geo_get({
                "q":               f"{q_param}, {city}" if city else q_param,
                "format":          "json",
                "accept-language": "ru",
                "limit":           5,
            })
    except GeocoderError:
        results = []
    return results


# ── Driver ────────────────────────────────────────────────────────────────────

@app.get("/api/driver/{tg_id}")
async def get_driver(tg_id: int):
    user = _row(await q.get_user(tg_id))
    if not user:
        _not_found("User not found")
    driver = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        _not_found("Driver profile not found")
    # Merge useful user fields
    driver["full_name"]    = user.get("full_name", "")
    driver["tg_id"]        = tg_id
    driver["phone_number"] = driver.get("phone_number") or user.get("phone_number")
    return driver


class DriverStatusBody(BaseModel):
    is_online: bool


@app.post("/api/driver/{tg_id}/status")
async def set_driver_status(tg_id: int, body: DriverStatusBody):
    driver = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        _not_found("Driver not found")
    await q.set_driver_online(driver["id"], body.is_online)
    return {"ok": True}


@app.get("/api/driver/{tg_id}/active_order")
async def driver_active_order(tg_id: int):
    driver = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        return {"order": None}
    order = _row(await q.get_active_order_for_driver(driver["id"]))
    return {"order": order}


@app.get("/api/driver/{tg_id}/pending_order")
async def driver_pending_order(tg_id: int):
    """
    Return the oldest pending order that has not been rejected by this driver
    and is not already taken. Used for polling.
    """
    driver = _row(await q.get_driver_by_tg_id(tg_id))
    if not driver:
        return {"order": None}

    from bot.db.database import get_db
    async with get_db() as db:
        async with db.execute(
            """
            SELECT o.*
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
            row = await cur.fetchone()
    return {"order": _row(row)}


class DriverLocationBody(BaseModel):
    tg_id: int
    lat:   float
    lon:   float


@app.post("/api/driver/location")
async def post_driver_location(body: DriverLocationBody):
    """Store driver location keyed by their active order id (if any)."""
    driver = _row(await q.get_driver_by_tg_id(body.tg_id))
    if not driver:
        return {"ok": False}
    order = _row(await q.get_active_order_for_driver(driver["id"]))
    if order:
        _driver_locations[order["id"]] = {"lat": body.lat, "lon": body.lon}
    return {"ok": True}


# ── Order lifecycle ───────────────────────────────────────────────────────────

class AcceptOrderBody(BaseModel):
    driver_tg_id: int


@app.post("/api/orders/{order_id}/accept")
async def accept_order(order_id: int, body: AcceptOrderBody):
    driver = _row(await q.get_driver_by_tg_id(body.driver_tg_id))
    if not driver:
        return {"ok": False, "reason": "driver not found"}
    ok = await q.accept_order(order_id, driver["id"])
    if not ok:
        return {"ok": False, "reason": "order already taken"}
    return {"ok": True}


class RejectOrderBody(BaseModel):
    driver_tg_id: int


@app.post("/api/orders/{order_id}/reject")
async def reject_order(order_id: int, body: RejectOrderBody):
    await q.add_order_rejection(order_id, body.driver_tg_id)
    return {"ok": True}


@app.post("/api/orders/{order_id}/start")
async def start_order(order_id: int):
    order = _row(await q.get_order(order_id))
    if not order:
        _not_found("Order not found")
    if order["status"] != "accepted":
        raise HTTPException(status_code=400, detail="Order is not in accepted state")
    await q.update_order_status(order_id, "in_progress")
    return {"ok": True}


@app.post("/api/orders/{order_id}/complete")
async def complete_order(order_id: int):
    order = _row(await q.get_order(order_id))
    if not order:
        _not_found("Order not found")
    await q.update_order_status(order_id, "done")
    _driver_locations.pop(order_id, None)
    return {"ok": True}


# ── Fare calculation ──────────────────────────────────────────────────────────

class FareBody(BaseModel):
    lat_a:     float
    lon_a:     float
    lat_b:     float
    lon_b:     float
    city_name: str


@app.post("/api/fare")
async def fare(body: FareBody):
    result = await _calculate_fare(
        body.lat_a, body.lon_a,
        body.lat_b, body.lon_b,
        body.city_name,
    )
    return result


# ── Driver location for client ────────────────────────────────────────────────

@app.get("/api/order/{order_id}/driver_location")
async def order_driver_location(order_id: int):
    loc = _driver_locations.get(order_id)
    return loc  # None serialises to null in JSON
