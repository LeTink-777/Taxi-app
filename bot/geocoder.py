"""
Nominatim (OpenStreetMap) geocoding — no API key required.

All functions raise GeocoderError on network/timeout failure.
Results: list of {"name": str, "lat": float, "lon": float}
"""
import logging
import ssl

import aiohttp

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent":      "TaxiUsolie/1.0 (telegram bot; contact@taxiusolie.ru)",
    "Accept-Language": "ru,en;q=0.9",
    "Referer":         "https://t.me/TaxiUsolie_bot",
}
_BASE    = "https://nominatim.openstreetmap.org/search"
_TIMEOUT = aiohttp.ClientTimeout(total=5)
_MAX_PARTS = 4  # how many comma-separated parts to keep in display_name

# macOS ships without system CA bundle; disable verification to avoid
# SSLCertVerificationError on dev machines.
_ssl_ctx = ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode = ssl.CERT_NONE


class GeocoderError(Exception):
    """Raised when the Nominatim request fails or times out."""


def _shorten(display_name: str) -> str:
    parts = display_name.split(", ")
    return ", ".join(parts[:_MAX_PARTS]) if len(parts) > _MAX_PARTS else display_name


def _parse(data: list) -> list[dict]:
    return [
        {
            "name": _shorten(item.get("display_name", "")),
            "lat":  float(item["lat"]),
            "lon":  float(item["lon"]),
        }
        for item in data
    ]


async def _get(params: dict) -> list[dict]:
    connector = aiohttp.TCPConnector(ssl=_ssl_ctx)
    try:
        async with aiohttp.ClientSession(
            headers=_HEADERS, timeout=_TIMEOUT, connector=connector
        ) as session:
            async with session.get(_BASE, params=params) as resp:
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        return _parse(data)
    except aiohttp.ClientError as exc:
        logger.warning("Nominatim request failed: %s", exc)
        raise GeocoderError() from exc
    except Exception as exc:
        logger.warning("Nominatim unexpected error: %s", exc)
        raise GeocoderError() from exc


async def search_city(query: str, lang: str = "en") -> list[dict]:
    """Search for a city/settlement by name."""
    return await _get({
        "q":               query,
        "format":          "json",
        "accept-language": f"{lang},en;q=0.8",
        "limit":           "5",
        "addressdetails":  "1",
    })


_BASE_REVERSE = "https://nominatim.openstreetmap.org/reverse"


async def reverse_geocode(lat: float, lon: float, lang: str = "en") -> str | None:
    """Return a human-readable address for the given coordinates, or None on failure."""
    connector = aiohttp.TCPConnector(ssl=_ssl_ctx)
    try:
        async with aiohttp.ClientSession(
            headers=_HEADERS, timeout=_TIMEOUT, connector=connector
        ) as session:
            async with session.get(_BASE_REVERSE, params={
                "lat": lat, "lon": lon,
                "format": "json", "accept-language": f"{lang},en;q=0.8",
            }) as resp:
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        name = data.get("display_name", "")
        return _shorten(name) if name else None
    except Exception as exc:
        logger.warning("Nominatim reverse failed: %s", exc)
        return None


async def search_address(
    query: str,
    city_name: str,
    city_lat: float,
    city_lon: float,
    lang: str = "en",
) -> list[dict]:
    """Search for an address.

    For short queries (≤5 chars) the search stays within the city bounding box.
    For longer queries (airport, station names, etc.) ``bounded`` is dropped so
    that large objects outside the strict viewbox are still found.
    """
    params: dict = {
        "q":               f"{query}, {city_name}",
        "format":          "json",
        "accept-language": f"{lang},en;q=0.8",
        "limit":           10,
        "addressdetails":  "1",
        "extratags":       "1",
        "viewbox": (
            f"{city_lon - 0.5},{city_lat + 0.5},"
            f"{city_lon + 0.5},{city_lat - 0.5}"
        ),
    }
    if len(query.strip()) <= 5:
        params["bounded"] = "1"
    return await _get(params)
