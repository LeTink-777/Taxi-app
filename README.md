# TaxiBot — Telegram-based ride-hailing service

## Overview

Commission-free taxi service built as a Telegram bot + Mini App (WebApp).  
Drivers pay a fixed subscription instead of a per-ride commission.

Clients order rides through an interactive Telegram Mini App (WebApp) with a live map.  
Drivers work through a dedicated native mobile application (iOS/Android) in a separate repository.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Bot runtime | Python 3.12, aiogram 3.27 |
| Database | SQLite via aiosqlite |
| REST API | aiohttp 3.11 |
| Task scheduling | APScheduler 3.11 |
| Frontend | React 18, Vite 5 |
| Map | Mapbox GL JS 3 (vector tiles) / Leaflet + CartoDB (fallback) |
| Payments | Telegram Stars, USDT |
| Geocoding | Nominatim (OpenStreetMap) |
| Routing / fare calc | OSRM (open-source, Haversine fallback) |

---

## Key Features

- [x] Client-facing Telegram Mini App (order flow, map, payments)
- [x] Shared REST API for client WebApp and driver native app
- [x] 30 languages — bot UI + WebApp fully localised
- [x] 28 currencies — per-user price display with live conversion
- [x] Real-time driver tracking on map during a ride
- [x] Multi-tier pricing — tier1 (major cities) / tier2 / tier3 with night and rush-hour multipliers
- [x] Driver proximity search with radius expansion (3km → 5km → 10km)
- [x] Surge pricing based on driver distance
- [x] ETA calculation via OSRM routing
- [x] Intercity orders
- [x] In-trip chat between client and driver (via bot)
- [x] Driver blocklist — clients can block individual drivers
- [x] Anti-fraud: cancellation limits, order cooldowns, abuse log
- [x] Telegram Stars and USDT payment support
- [x] Secure API: Telegram initData HMAC verification, per-user rate limiting, CORS
- [x] Car class selection — Economy / Comfort / Comfort+ / Business with fare multipliers
- [x] Driver city geo-filter — only drivers in the same city as the client receive orders
- [x] Driver verification system — admin `/verify_{tg_id}` command; drivers cannot go online until verified
- [x] Driver native app (iOS/Android) developed in separate repository

---

## Architecture

Passengers interact with the service via the Telegram Mini App (WebApp) built into this repository.

Drivers operate through a dedicated native mobile application (iOS/Android) developed in a separate repository. The driver app communicates with the same backend API endpoints documented here.

This separation exists because iOS blocks geolocation access inside Telegram WebApp (WKWebView limitation). The native driver app has full geolocation access required for real-time tracking and order dispatch.

```
┌──────────────────────────────────────────────────────────────────┐
│                          Telegram                                 │
│   ┌──────────────────┐               ┌───────────────────────┐   │
│   │   Bot Chat UI    │               │   Mini App (WebApp)   │   │
│   └────────┬─────────┘               └───────────┬───────────┘   │
└────────────┼─────────────────────────────────────┼───────────────┘
             │ Bot API (long polling)               │ HTTPS + REST
             ▼                                     ▼
┌────────────────────────────┐       ┌─────────────────────────────┐
│       aiogram 3 Bot        │       │      aiohttp REST API       │
│                            │       │          :8080              │
│  Routers / Handlers        │       │                             │
│  ├── common   (onboarding) │ push  │  Middleware stack           │
│  ├── client   (order flow) │◄──────┤  ├── CORS (origin check)   │
│  ├── driver   (accept/nav) │       │  ├── Auth (initData HMAC)  │
│  ├── intercity             │       │  └── Rate limiting / 429   │
│  └── messages  (in-trip)   │       │                             │
│                            │       │  Endpoints                  │
│  FSM (MemoryStorage)       │       │  /api/user/{tg_id}         │
│  Anti-flood middleware     │       │  /api/order/…              │
│  APScheduler (stale orders)│       │  /api/driver/…             │
│  Security log              │       │  /api/geocode, /api/reverse │
└────────────┬───────────────┘       └────────────┬────────────────┘
             │                                    │
             └──────────────┬─────────────────────┘
                            │
                            ▼
               ┌────────────────────────┐
               │     SQLite  taxi.db    │
               │                        │
               │  users                 │
               │  drivers               │
               │  orders                │
               │  blocklist             │
               │  messages              │
               │  abuse_log             │
               │  order_rejections      │
               └────────────┬───────────┘
                            │
          ┌─────────────────┼─────────────────┐
          ▼                 ▼                 ▼
 ┌──────────────┐   ┌──────────────┐   ┌─────────────────┐
 │  Nominatim   │   │     OSRM     │   │    Telegram     │
 │  Geocoding   │   │   Routing    │   │  Payments API   │
 │  (OSM data)  │   │  (osrm.org)  │   │  Stars / USDT   │
 └──────────────┘   └──────────────┘   └─────────────────┘
```

### Order lifecycle

```
Client opens WebApp
    │
    ├─ GET /api/user/{tg_id}          ← load profile, language, currency
    │
    ├─ Picks addresses on map
    │
    ├─ POST /api/order/calculate       ← fare estimate via OSRM
    │
    ├─ POST /api/orders                ← create order (status: pending)
    │                                     bot notifies online drivers
    │
    ├─ [Driver accepts in bot]
    │     POST /api/driver/accept       ← status → accepted
    │     bot pushes notification to client
    │
    ├─ Client polls GET /api/order/{id}/status
    │              GET /api/order/{id}/driver_location
    │
    ├─ [Driver starts ride]
    │     POST /api/driver/start        ← status → in_progress
    │
    └─ [Driver completes ride]
          POST /api/driver/complete     ← status → done
          bot notifies client with price summary
```

### Project layout

```
TaxiProject/
├── main.py                   # Entry point — bot + API run concurrently
├── requirements.txt
├── taxi.db                   # SQLite database (auto-created on first run)
│
├── bot/
│   ├── config.py             # Environment variables
│   ├── webapp_api.py         # aiohttp REST API + all middleware
│   ├── pricing.py            # Fare calculation, currency table, Stars rate
│   ├── geocoder.py           # Nominatim wrapper
│   ├── i18n.py               # Bot translations (10 languages, full UI)
│   ├── states.py             # aiogram FSM states
│   ├── nav.py                # Menu navigation helpers
│   ├── scheduler.py          # Stale-order cleanup jobs
│   ├── anti_flood.py         # Bot rate-limit middleware
│   ├── security_log.py       # security.log writer
│   │
│   ├── handlers/
│   │   ├── common.py         # /start, language, city, currency onboarding
│   │   ├── client.py         # Full client order flow
│   │   ├── driver.py         # Driver registration and order management
│   │   ├── intercity.py      # Intercity order flow
│   │   ├── messages.py       # In-trip client ↔ driver messaging
│   │   └── admin.py          # Admin commands (/verify_{tg_id})
│   │
│   ├── keyboards/
│   │   ├── client_kb.py      # Client inline keyboards
│   │   └── driver_kb.py      # Driver inline keyboards
│   │
│   └── db/
│       ├── database.py       # Connection factory, schema creation, migrations
│       └── queries.py        # All SQL — parameterised queries only
│
└── webapp/
    ├── .env.example          # Frontend env template
    ├── vite.config.js
    ├── src/
    │   ├── App.jsx           # Root component, user loader
    │   ├── api.js            # Axios client (sends X-Telegram-Init-Data)
    │   ├── i18n.js           # Frontend translations + currency table
    │   ├── pages/
    │   │   ├── ClientApp.jsx # Client WebApp (order flow, map, optional geo button)
    │   │   └── DriverApp.jsx # Legacy driver WebApp component (disabled — drivers use native app)
    │   └── components/
    │       └── Map.jsx       # Mapbox GL (token set) / Leaflet (fallback)
    └── dist/                 # Production build output
```

---

## Screenshots

> Add screenshots here after first deployment.

| Bot — onboarding | Bot — order flow |
|---|---|
| *(screenshot)* | *(screenshot)* |

| WebApp — map + address picker | WebApp — order tracking |
|---|---|
| *(screenshot)* | *(screenshot)* |

---

## Security

17 vulnerability classes mitigated + additional UX-level security controls.

### API authentication
Every WebApp request must include the `X-Telegram-Init-Data` header.  
The server verifies the HMAC-SHA256 signature using the bot token as the secret key,  
per the [Telegram Mini Apps spec](https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app).  
Unauthenticated requests receive **401**; tampered signatures receive **403**.

### Per-endpoint authorisation
| Endpoint | Rule |
|---|---|
| `GET /api/user/{tg_id}` | Full data (phone, coordinates) only for own `tg_id`; others get name only |
| `GET /api/order/{id}/status` | Order must belong to the requesting user (client or assigned driver) |
| `POST /api/driver/accept/reject/online/location` | `tg_id` in body must match the verified caller |
| `POST /api/driver/start/complete` | Order must be assigned to this driver |
| `POST /api/orders/{id}/cancel` | Order must belong to the requesting client |

### Rate limiting (in-memory, per user)
| Endpoint | Limit |
|---|---|
| `/api/geocode`, `/api/reverse` | 10 req / 10 s |
| `/api/orders` (create) | 3 req / 60 s |
| `/api/driver/location` | 1 req / 5 s |
| All other endpoints | 30 req / 60 s |

### Bot anti-flood
Global aiogram outer middleware: max 10 messages per 10 seconds per user.  
Excess updates are silently dropped.

### Additional measures
- All SQL uses parameterised queries (`?` placeholders) — no string interpolation
- CORS restricted to `WEBAPP_URL` and `*.ngrok-free.app` (dev only)
- Secrets loaded exclusively from `.env` — never hardcoded
- Security events written to `security.log` (not the main application log):
  - `unauthorized_access` — attempt to access another user's data
  - `rate_limit_exceeded` — API or bot flood
  - `invalid_data` — malformed input
  - `blocked_user_attempt` — blocked user action
- Driver verification gate — new drivers cannot go online until an admin runs `/verify_{tg_id}` from `SUPPORT_CHAT_ID`
- UX security: payment button focus ring removed to prevent accidental double-tap; geo button disabled during loading state

---

## Local Development

### Prerequisites
- Python 3.12
- Node.js 18+
- A Telegram bot token — create one via [@BotFather](https://t.me/BotFather)
- *(Optional)* A [Mapbox access token](https://account.mapbox.com/access-tokens/) for vector map tiles

### 1. Clone and configure

```bash
git clone <repo-url>
cd TaxiProject
cp .env.example .env          # create if not present
```

Edit `.env`:

```env
BOT_TOKEN=123456789:AAF...your_token_here
SUPPORT_CHAT_ID=0             # your admin Telegram chat ID
SUPPORT_PHONE=+7999000000     # optional support phone
WEBAPP_URL=https://your-domain.ngrok-free.app
PAYMENTS_TOKEN=               # leave empty for Telegram Stars
```

### 2. Python dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. WebApp dependencies

```bash
cd webapp
cp .env.example .env          # add VITE_MAPBOX_TOKEN if you have one
npm install
```

### 4. Run

**Development (two terminals):**

```bash
# Terminal 1 — bot + API server
python main.py

# Terminal 2 — WebApp dev server with HMR
cd webapp
npm run dev
```

The bot API listens on `http://localhost:8080`.  
The WebApp dev server listens on `http://localhost:5173` and proxies `/api/*` to `:8080`.

**Production build (WebApp):**

```bash
cd webapp
npm run build        # output → webapp/dist/
```

Serve `webapp/dist/` via nginx or any static host, then set `WEBAPP_URL` accordingly  
and register the URL with BotFather as your bot's Menu Button.

### 5. First run

On the first launch, `main.py` creates `taxi.db` automatically with all required tables.  
No migrations need to be run manually.

---

## Environment Variables Reference

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | Yes | Telegram bot token from BotFather |
| `WEBAPP_URL` | Yes | Public URL of the deployed WebApp |
| `SUPPORT_CHAT_ID` | No | Admin chat for support escalations |
| `SUPPORT_PHONE` | No | Support phone shown to users |
| `PAYMENTS_TOKEN` | No | Provider token; leave empty for Stars |
| `VITE_MAPBOX_TOKEN` | No | Mapbox GL access token (WebApp only) |
