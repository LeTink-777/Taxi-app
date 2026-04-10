import axios from 'axios';

// initData is set once at page load — Telegram signs it; server verifies HMAC.
const _initData = window?.Telegram?.WebApp?.initData ?? '';

const http = axios.create({
  baseURL: '/api',
  timeout: 10_000,
  headers: {
    'Content-Type': 'application/json',
    'X-Telegram-Init-Data': _initData,
  },
});

// ── Users ──────────────────────────────────────────────────────────────────

/** GET /api/user/{tg_id} → { tg_id, full_name, is_driver, city_name, default_payment, ... } */
export const getUser = (tgId) =>
  http.get(`/user/${tgId}`).then((r) => r.data);

// ── Client ─────────────────────────────────────────────────────────────────

/** GET /api/client/{tg_id}/active_order → { order } | { order: null } */
export const getActiveOrder = (tgId) =>
  http.get(`/client/${tgId}/active_order`).then((r) => r.data);

/**
 * POST /api/orders
 * Body: { client_tg_id, point_a, point_b, point_a_lat?, point_a_lon?,
 *         point_b_lat?, point_b_lon?, payment_method }
 * → { order_id }
 */
export const createOrder = (body) =>
  http.post('/orders', body).then((r) => r.data);

/** POST /api/orders/{id}/cancel */
export const cancelOrder = (orderId) =>
  http.post(`/orders/${orderId}/cancel`).then((r) => r.data);

// ── Geocoding ──────────────────────────────────────────────────────────────

/**
 * GET /api/geocode?q=…&city=…&city_lat=…&city_lon=…
 * → [{ name, lat, lon }, …]
 */
export const geocodeAddress = (query, city, cityLat = null, cityLon = null, lang = 'en') =>
  http.get('/geocode', {
    params: { q: query, city, lang, ...(cityLat != null && { city_lat: cityLat, city_lon: cityLon }) },
  }).then((r) => r.data);

/**
 * GET /api/reverse?lat=…&lon=…&lang=…
 * → { name: string }
 */
export const reverseGeocode = (lat, lon, lang = 'en') =>
  http.get('/reverse', { params: { lat, lon, lang } }).then((r) => r.data);

// ── Driver ─────────────────────────────────────────────────────────────────

/** GET /api/driver/{tg_id} → { id, is_online, car_brand, car_number, … } */
export const getDriverInfo = (tgId) =>
  http.get(`/driver/${tgId}`).then((r) => r.data);

/**
 * POST /api/driver/online
 * Body: { tg_id, is_online }
 */
export const setDriverStatus = (tgId, isOnline) =>
  http.post('/driver/online', { tg_id: tgId, is_online: isOnline }).then((r) => r.data);

/** GET /api/driver/{tg_id}/active_order → { order } | { order: null } */
export const getDriverActiveOrder = (tgId) =>
  http.get(`/driver/${tgId}/active_order`).then((r) => r.data);

/**
 * GET /api/driver/{tg_id}/pending_order
 * → { order: { id, point_a, point_b, point_a_lat, point_a_lon, price, payment_method } }
 *   | { order: null }
 */
export const getDriverPendingOrder = (tgId) =>
  http.get(`/driver/${tgId}/pending_order`).then((r) => r.data);

/**
 * POST /api/driver/location
 * Body: { tg_id, lat, lon }
 */
export const postDriverLocation = (tgId, lat, lon) =>
  http.post('/driver/location', { tg_id: tgId, lat, lon }).then((r) => r.data);

/**
 * POST /api/driver/accept
 * Body: { tg_id, order_id }
 * → { ok: true } | { ok: false, error }
 */
export const acceptOrder = (orderId, driverTgId) =>
  http.post('/driver/accept', { tg_id: driverTgId, order_id: orderId }).then((r) => r.data);

/**
 * POST /api/driver/reject
 * Body: { tg_id, order_id }
 */
export const rejectOrder = (orderId, driverTgId) =>
  http.post('/driver/reject', { tg_id: driverTgId, order_id: orderId }).then((r) => r.data);

/**
 * POST /api/driver/start
 * Body: { order_id }
 */
export const startOrder = (orderId) =>
  http.post('/driver/start', { order_id: orderId }).then((r) => r.data);

/**
 * POST /api/driver/complete
 * Body: { order_id }
 */
export const completeOrder = (orderId) =>
  http.post('/driver/complete', { order_id: orderId }).then((r) => r.data);

/**
 * POST /api/order/calculate
 * Body: { tg_id, lat_a, lon_a, lat_b, lon_b }
 * → { distance_km, duration_min, price, is_surge }
 */
export const calculateFare = (body) =>
  http.post('/order/calculate', body).then((r) => r.data);

/**
 * GET /api/order/{order_id}/driver_location
 * → { lat, lon } | null
 */
export const getDriverLocation = (orderId) =>
  http.get(`/order/${orderId}/driver_location`).then((r) => r.data);
