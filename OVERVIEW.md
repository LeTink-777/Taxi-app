# TaxiBot — Project Overview

Commission-free Telegram taxi service (~7000 lines of code).  
Drivers pay a fixed subscription instead of a per-ride commission.

---

## Architecture

Passengers interact with the service via the Telegram Mini App (WebApp) built into this repository.

Drivers operate through a dedicated native mobile application (iOS/Android) developed in a separate repository. The driver app communicates with the same backend API endpoints documented here.

This separation exists because iOS blocks geolocation access inside Telegram WebApp (WKWebView limitation). The native driver app has full geolocation access required for real-time tracking and order dispatch.

---

## How it works

1. **Client** opens the Mini App inside Telegram, picks a pickup and destination on the map, selects a car class and payment method, then places the order.
2. **Bot** broadcasts the order to all online, verified drivers in the same city.
3. **Driver** receives a notification in the bot, has 30 seconds to accept.
4. Once accepted, the client sees the driver on the map and can message them directly.
5. Driver starts and completes the ride; the bot closes the order and notifies the client.

---

## Component summary

### Bot (`bot/`)

| File | Role |
|---|---|
| `main.py` | Entry point — starts polling + aiohttp API concurrently |
| `webapp_api.py` | REST API with HMAC auth, rate limiting, CORS |
| `i18n.py` | 30-language translation table with format placeholders |
| `pricing.py` | City-tier fare calc, night/rush multipliers, Stars rate |
| `geocoder.py` | Nominatim wrapper with timeout/retry |
| `scheduler.py` | APScheduler jobs — auto-cancel stale orders |
| `anti_flood.py` | aiogram outer middleware (10 msg / 10 s per user) |
| `security_log.py` | Separate security event log (never mixed with app log) |
| `handlers/common.py` | `/start`, language, city, currency onboarding |
| `handlers/client.py` | Full order flow — place, track, cancel, problem report |
| `handlers/driver.py` | Registration (car brand/model/number/phone), order accept/reject/complete |
| `handlers/intercity.py` | Intercity order creation and driver broadcast |
| `handlers/messages.py` | In-trip chat relay between client and driver |
| `handlers/admin.py` | `/verify_{tg_id}` — driver verification from support chat |
| `db/database.py` | Connection factory, schema creation, incremental migrations |
| `db/queries.py` | All SQL, parameterised only — no string interpolation |

### WebApp (`webapp/src/`)

| File | Role |
|---|---|
| `App.jsx` | Root component — loads user, always renders ClientApp |
| `api.js` | Axios client — attaches `X-Telegram-Init-Data` to every request |
| `i18n.js` | Frontend translations + currency table (30 languages, 28 currencies) |
| `pages/ClientApp.jsx` | Client UX — map, address picker, car class, fare estimate, order tracking |
| `pages/DriverApp.jsx` | **Legacy / disabled** — driver WebApp prototype; drivers now use the native app |
| `components/Map.jsx` | Mapbox GL JS (vector tiles) with Leaflet + CartoDB fallback |

---

## Geolocation flow

**Clients (WebApp):** Geolocation is optional. A floating geo button appears above the address panel; if denied or unavailable, the client simply types the address manually. No error is shown.

**Drivers (native app):** Geolocation is handled entirely by the native iOS/Android application which has unrestricted system-level location access. The `DriverApp.jsx` WebApp component (legacy, disabled) contained a 5-method cascade for geolocation research purposes:

1. `Telegram.WebApp.LocationManager.requestAccess` (Bot API 7.x)
2. `Telegram.WebApp.requestLocation` (older Telegram API)
3. `navigator.geolocation` with cached position (`maximumAge: 300000`)
4. `navigator.geolocation` low-accuracy fallback
5. IP geolocation via `ipapi.co` (approximate, shown with warning banner)

---

## Driver verification

New drivers are **unverified** by default (`is_verified = 0` in `drivers` table).

- On registration, the bot sends a notification to `SUPPORT_CHAT_ID` with driver details and a `/verify_{tg_id}` command.
- Admin runs the command from the support chat.
- Bot marks the driver as verified and sends them a confirmation message.
- Until verified, the `POST /api/driver/online` endpoint returns `403 not_verified`.
- The WebApp shows a `driver_not_verified` error banner.

---

## Security highlights

- HMAC-SHA256 Telegram initData verification on every API request
- Per-user authorisation checks (users can only read/write their own data)
- Per-endpoint rate limiting (geocoding 10/10s, order creation 3/60s, etc.)
- Parameterised SQL only — no string-interpolated queries
- CORS restricted to configured `WEBAPP_URL`
- Anti-flood middleware on the bot (10 msg / 10 s)
- Driver verification gate before going online
- Security event log separate from application log

---

## Environment variables

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | Yes | Telegram bot token from BotFather |
| `WEBAPP_URL` | Yes | Public URL of the deployed WebApp |
| `SUPPORT_CHAT_ID` | Yes | Admin chat — receives new driver notifications, runs `/verify_*` |
| `SUPPORT_PHONE` | No | Support phone shown to users in help screens |
| `PAYMENTS_TOKEN` | No | Provider token; leave empty for Telegram Stars |
| `VITE_MAPBOX_TOKEN` | No | Mapbox GL access token (WebApp only; uses CartoDB tiles if omitted) |
