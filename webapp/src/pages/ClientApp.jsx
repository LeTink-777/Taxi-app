import { useState, useEffect, useRef, useCallback, memo, useContext } from 'react';
import {
  Search, XCircle, Navigation, Banknote,
  CreditCard, Phone, AlertTriangle, ChevronLeft,
  Zap, Ruler, Clock, Star,
} from 'lucide-react';
import MapView from '../components/Map';
import * as api from '../api';
import * as tg from '../telegram';
import { haptic } from '../haptic';
import { LangContext } from '../App';
import { t, formatPrice } from '../i18n';
import { log, logError, logGeo } from '../logger';

// ── Constants ─────────────────────────────────────────────────────────────

const POLL_MS       = 5_000;
const DEBOUNCE_MS   = 700;
const GEO_CACHE_MAX = 20;  // geocoding query cache size

const CAR_CLASSES = [
  { key: 'economy',  i18nKey: 'economy',      mult: 1.0 },
  { key: 'comfort',  i18nKey: 'comfort',       mult: 1.4 },
  { key: 'comfort+', i18nKey: 'comfort_plus',  mult: 1.8 },
  { key: 'business', i18nKey: 'business',      mult: 2.5 },
];

const PAYMENT_OPTIONS = [
  { key: 'cash',   i18nKey: 'pay_cash',   Icon: Banknote   },
  { key: 'bank',   i18nKey: 'pay_bank',   Icon: CreditCard },
  { key: 'crypto', i18nKey: 'pay_crypto', Icon: CreditCard },
  { key: 'stars',  i18nKey: 'pay_stars',  Icon: Star        },
];

const STATUS_CONFIG = {
  pending:     { i18nKey: 'searching_driver', color: 'var(--accent)',  pulse: true  },
  accepted:    { i18nKey: 'driver_arriving',  color: 'var(--success)', pulse: false },
  in_progress: { i18nKey: 'in_ride',          color: 'var(--success)', pulse: false },
};

// ── SVG car silhouettes (outline style) ──────────────────────────────────

function CarSvg({ type, active }) {
  const col = active ? '#1A1A1A' : '#C8C8C8';
  const sw  = active ? 2 : 1.5;

  const shapes = {
    economy: (
      <svg viewBox="0 0 80 40" width="64" height="32">
        <path
          d="M8,28 L8,22 Q8,18 12,18 L20,14 Q24,10 32,10 L48,10 Q56,10 60,14 L68,18 Q72,18 72,22 L72,28 Z"
          fill="none" stroke={col} strokeWidth={sw} strokeLinejoin="round"
        />
        <circle cx="20" cy="28" r="5" fill="none" stroke={col} strokeWidth={sw}/>
        <circle cx="60" cy="28" r="5" fill="none" stroke={col} strokeWidth={sw}/>
        <line x1="8"  y1="22" x2="72" y2="22" stroke={col} strokeWidth="1" opacity="0.5"/>
      </svg>
    ),
    comfort: (
      <svg viewBox="0 0 80 40" width="64" height="32">
        <path
          d="M6,28 L6,22 Q6,18 10,18 L18,12 Q22,8 34,8 L46,8 Q58,8 62,12 L70,18 Q74,18 74,22 L74,28 Z"
          fill="none" stroke={col} strokeWidth={sw} strokeLinejoin="round"
        />
        <circle cx="20" cy="28" r="5" fill="none" stroke={col} strokeWidth={sw}/>
        <circle cx="60" cy="28" r="5" fill="none" stroke={col} strokeWidth={sw}/>
        <line x1="46" y1="8" x2="46" y2="18" stroke={col} strokeWidth="1.5" opacity="0.6"/>
        <line x1="6"  y1="22" x2="74" y2="22" stroke={col} strokeWidth="1" opacity="0.4"/>
      </svg>
    ),
    'comfort+': (
      <svg viewBox="0 0 84 40" width="68" height="32">
        <path
          d="M5,28 L5,21 Q5,17 9,17 L17,11 Q22,7 36,7 L52,7 Q64,7 68,11 L74,17 Q79,17 79,21 L79,28 Z"
          fill="none" stroke={col} strokeWidth={sw} strokeLinejoin="round"
        />
        <circle cx="19" cy="28" r="5.5" fill="none" stroke={col} strokeWidth={sw}/>
        <circle cx="65" cy="28" r="5.5" fill="none" stroke={col} strokeWidth={sw}/>
        <line x1="48" y1="7" x2="48" y2="17" stroke={col} strokeWidth="1.5" opacity="0.6"/>
        {/* Mirror */}
        <path d="M5,20 L2,19 L2,21 L5,21" fill={col} stroke="none" opacity="0.7"/>
        <path d="M79,20 L82,19 L82,21 L79,21" fill={col} stroke="none" opacity="0.7"/>
      </svg>
    ),
    business: (
      <svg viewBox="0 0 90 38" width="72" height="30">
        <path
          d="M5,27 L5,20 Q5,16 9,16 L17,10 Q22,6 38,6 L58,6 Q72,6 76,10 L82,16 Q85,16 85,20 L85,27 Z"
          fill="none" stroke={col} strokeWidth={sw} strokeLinejoin="round"
        />
        <circle cx="19" cy="27" r="5.5" fill="none" stroke={col} strokeWidth={sw}/>
        <circle cx="71" cy="27" r="5.5" fill="none" stroke={col} strokeWidth={sw}/>
        <line x1="52" y1="6" x2="52" y2="16" stroke={col} strokeWidth="1.5" opacity="0.6"/>
        <line x1="38" y1="6" x2="38" y2="16" stroke={col} strokeWidth="1.5" opacity="0.5"/>
        {/* Mirrors */}
        <path d="M5,19 L2,18 L2,20 L5,20" fill={col} stroke="none" opacity="0.7"/>
        <path d="M85,19 L88,18 L88,20 L85,20" fill={col} stroke="none" opacity="0.7"/>
      </svg>
    ),
  };
  return shapes[type] ?? shapes.economy;
}

// ── Ripple effect helper ──────────────────────────────────────────────────

function addRipple(e) {
  try {
    const btn = e && e.currentTarget;
    if (!btn) return;
    const circle   = document.createElement('span');
    const diameter = Math.max(btn.clientWidth || 0, btn.clientHeight || 0);
    const radius   = diameter / 2;
    const rect     = btn.getBoundingClientRect();
    circle.style.cssText = `
      width: ${diameter}px; height: ${diameter}px;
      left: ${(e.clientX || 0) - rect.left - radius}px;
      top:  ${(e.clientY || 0) - rect.top  - radius}px;
      position: absolute; border-radius: 50%;
      background: rgba(0,0,0,0.12);
      animation: ripple 0.6s linear;
      pointer-events: none;
    `;
    btn.style.position = 'relative';
    btn.style.overflow = 'hidden';
    btn.appendChild(circle);
    setTimeout(() => { try { circle.remove(); } catch { /* ignore */ } }, 620);
  } catch { /* ignore ripple errors — purely cosmetic */ }
}

// ── Root component ────────────────────────────────────────────────────────

export default function ClientApp({ userId, user }) {
  const lang = useContext(LangContext);
  // panel: 'loading' | 'address' | 'confirm' | 'active'
  const [panel,          setPanel]          = useState('loading');
  const [valA,           setValA]           = useState('');
  const [valB,           setValB]           = useState('');
  const [resultsA,       setResultsA]       = useState([]);
  const [resultsB,       setResultsB]       = useState([]);
  const [pointA,         setPointA]         = useState(null);
  const [pointB,         setPointB]         = useState(null);
  const [focusedField,   setFocusedField]   = useState(null);
  const [fare,           setFare]           = useState(null);
  const [fareLoading,    setFareLoading]    = useState(false);
  const [payment,        setPayment]        = useState(user?.default_payment ?? 'cash');
  const [activeOrder,    setActiveOrder]    = useState(null);
  const [driverPosition, setDriverPosition] = useState(null);
  const [clientPos,      setClientPos]      = useState(null);
  const [geoLoading,     setGeoLoading]     = useState(false);
  const [busy,           setBusy]           = useState(false);
  const [error,          setError]          = useState(null);
  const [errorKey,       setErrorKey]       = useState(0);    // triggers shake re-animation
  const [carClass,       setCarClass]       = useState('economy');

  const timerA     = useRef(null);
  const timerB     = useRef(null);
  const pollOrder  = useRef(null);
  const pollDrv    = useRef(null);
  const placeRef   = useRef(null);
  const geoCache = useRef(new Map());   // geocoding query cache

  // ── Geolocation button handler ────────────────────────────────────────
  // Priority: 1) Telegram LocationManager  2) tg.requestLocation  3) browser

  const applyClientPos = async (lat, lon) => {
    setGeoLoading(false);
    if (!lat || !lon) return;
    logGeo('Success', { lat, lon });
    setClientPos({ lat, lon });
    if (panel === 'address') {
      const fallback = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
      setValA(fallback);
      setPointA({ lat, lon, name: fallback });
      setFocusedField(null);
      try {
        const data = await api.reverseGeocode(lat, lon, lang);
        if (data?.name) { setValA(data.name); setPointA({ lat, lon, name: data.name }); }
      } catch { /* keep coords */ }
    }
  };

  const handleGeolocate = () => {
    logGeo('Geo button clicked');
    const tgApp = window.Telegram?.WebApp;

    // Method 1 — Telegram LocationManager (Bot API 7.x, works on iOS WKWebView)
    if (tgApp?.LocationManager) {
      tgApp.LocationManager.init(() => {
        if (tgApp.LocationManager.isAccessGranted) {
          setGeoLoading(true);
          tgApp.LocationManager.getLocation((location) => {
            if (location) applyClientPos(location.latitude, location.longitude);
            else setGeoLoading(false);
          });
        }
      });
      return;
    }

    // Method 2 — tg.requestLocation (older Telegram API)
    if (tgApp?.requestLocation) {
      setGeoLoading(true);
      tgApp.requestLocation((data) => {
        if (data?.latitude) applyClientPos(data.latitude, data.longitude);
        else setGeoLoading(false);
      });
      return;
    }

    // Method 3 — browser navigator.geolocation (desktop / Android / iOS fallback)
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => applyClientPos(pos?.coords?.latitude, pos?.coords?.longitude),
      () => { setGeoLoading(false); },
      { enableHighAccuracy: true, timeout: 10_000 },
    );
    setGeoLoading(true);
  };

  // ── Initial load ──────────────────────────────────────────────────────

  useEffect(() => {
    api.getActiveOrder(userId)
      .then((data) => {
        const order = data?.order;
        if (order && ['pending', 'accepted', 'in_progress'].includes(order.status)) {
          setActiveOrder(order);
          setPanel('active');
        } else {
          setPanel('address');
        }
      })
      .catch(() => setPanel('address'));
  }, [userId]);

  // ── Poll active order ─────────────────────────────────────────────────

  const fetchActive = useCallback(async () => {
    try {
      const data  = await api.getActiveOrder(userId);
      const order = data?.order;
      if (order && ['pending', 'accepted', 'in_progress'].includes(order.status)) {
        setActiveOrder(order);
      } else {
        resetFlow();
      }
    } catch { /* ignore */ }
  }, [userId]); // eslint-disable-line

  useEffect(() => {
    if (panel !== 'active') return;
    pollOrder.current = setInterval(fetchActive, POLL_MS);
    return () => clearInterval(pollOrder.current);
  }, [panel, fetchActive]);

  // ── Poll driver location ──────────────────────────────────────────────

  useEffect(() => {
    const id = activeOrder?.id;
    if (!id || activeOrder?.status === 'pending') {
      setDriverPosition(null);
      return;
    }
    const fetch = async () => {
      try {
        const loc = await api.getDriverLocation(id);
        if (loc?.lat && loc?.lon) setDriverPosition({ lat: loc.lat, lon: loc.lon });
      } catch { /* ignore */ }
    };
    fetch();
    pollDrv.current = setInterval(fetch, POLL_MS);
    return () => clearInterval(pollDrv.current);
  }, [activeOrder?.id, activeOrder?.status]);

  // ── Telegram MainButton ───────────────────────────────────────────────

  placeRef.current = async () => {
    if (!pointA || !pointB || busy) return;
    setBusy(true);
    tg.setMainButton(null, null);
    setError(null);
    try {
      const selectedClass = CAR_CLASSES.find(c => c.key === carClass) ?? CAR_CLASSES[0];
      const finalPrice = fare?.price ? Math.round(fare.price * selectedClass.mult) : null;
      log('Order creating', { pointA: pointA.name, pointB: pointB.name, payment });
      const data = await api.createOrder({
        client_tg_id:   userId,
        point_a:        pointA.name,
        point_b:        pointB.name,
        point_a_lat:    pointA.lat,
        point_a_lon:    pointA.lon,
        point_b_lat:    pointB.lat,
        point_b_lon:    pointB.lon,
        payment_method: payment,
        price:          finalPrice,
        car_class:      carClass,
      });
      if (!data?.order_id) throw new Error('No order_id in response');
      log('Order created', { orderId: data.order_id });

      // Stars: close WebApp — the invoice is sent by the bot in the chat
      if (payment === 'stars') {
        tg.close();
        return;
      }

      setActiveOrder({
        id:             data.order_id,
        status:         'pending',
        point_a:        pointA.name,
        point_b:        pointB.name,
        payment_method: payment,
        price:          finalPrice,
      });
      setPanel('active');
    } catch (err) {
      haptic.error();
      logError('Order failed', { error: String(err) });
      showError(t('err_place_order', lang));
      tg.setMainButton(t('order_ride', lang), () => placeRef.current());
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (panel === 'confirm') tg.setMainButton(t('order_ride', lang), () => placeRef.current());
    else                     tg.hideMainButton();
    return () => tg.hideMainButton();
  }, [panel, lang]); // eslint-disable-line

  // ── Geocoding with debounce + cache ──────────────────────────────────

  const runGeocode = useCallback((val, setResults, timerRef) => {
    clearTimeout(timerRef.current);
    if (val.trim().length < 3) { setResults([]); return; }
    const cacheKey = `${val.trim().toLowerCase()}|${user?.city_name ?? ''}`;
    // Immediate cache hit
    if (geoCache.current.has(cacheKey)) {
      setResults(geoCache.current.get(cacheKey));
      return;
    }
    timerRef.current = setTimeout(async () => {
      try {
        const rows = await api.geocodeAddress(
          val, user?.city_name ?? '', user?.city_lat ?? null, user?.city_lon ?? null, lang,
        );
        const normalized = (Array.isArray(rows) ? rows : [])
          .filter(r => r && typeof r === 'object')   // skip null/non-object elements
          .map(r => ({ name: r.name ?? r.address ?? '', lat: r.lat, lon: r.lon }))
          .filter(r => r.name?.trim() && r.lat != null && r.lon != null)
          .slice(0, 7);
        // Store in cache (evict oldest if full)
        if (geoCache.current.size >= GEO_CACHE_MAX) {
          geoCache.current.delete(geoCache.current.keys().next().value);
        }
        geoCache.current.set(cacheKey, normalized);
        setResults(normalized);
      } catch { setResults([]); }
    }, DEBOUNCE_MS);
  }, [user, lang]); // eslint-disable-line

  const handleValA = (v) => { setValA(v); setPointA(null); runGeocode(v, setResultsA, timerA); };
  const handleValB = (v) => { setValB(v); setPointB(null); runGeocode(v, setResultsB, timerB); };

  const pickA = (r) => { haptic.light(); setValA(r.name); setPointA(r); setResultsA([]); setFocusedField(null); };
  const pickB = (r) => { haptic.light(); setValB(r.name); setPointB(r); setResultsB([]); setFocusedField(null); };

  // ── Error helper ──────────────────────────────────────────────────────

  const showError = (msg) => {
    setError(msg);
    setErrorKey(k => k + 1);
  };

  // ── Fare calculation ──────────────────────────────────────────────────

  const handleCalculate = async (e) => {
    if (!pointA || !pointB) return;
    haptic.medium();
    addRipple(e);
    setFareLoading(true);
    setError(null);
    try {
      const f = await api.calculateFare({
        tg_id: userId,
        lat_a: pointA.lat, lon_a: pointA.lon,
        lat_b: pointB.lat, lon_b: pointB.lon,
      });
      setFare(f);
      setPanel('confirm');
    } catch {
      haptic.error();
      showError(t('err_calculate', lang));
    } finally {
      setFareLoading(false);
    }
  };

  // ── Place order ───────────────────────────────────────────────────────

  const handlePlaceOrder = (e) => {
    haptic.heavy();
    addRipple(e);
    placeRef.current();
  };

  // ── Cancel / done ─────────────────────────────────────────────────────

  const handleCancel = async () => {
    haptic.warning();
    const ok = await tg.showConfirm(t('cancel_order', lang) + '?');
    if (!ok) return;
    try {
      if (activeOrder?.id) await api.cancelOrder(activeOrder.id);
      resetFlow();
    } catch {
      showError(t('err_cancel_order', lang));
    }
  };

  const handleDone = () => resetFlow();

  const resetFlow = () => {
    setActiveOrder(null); setDriverPosition(null); setFare(null);
    setValA(''); setValB('');
    setPointA(null); setPointB(null);
    setResultsA([]); setResultsB([]);
    setError(null);
    setPanel('address');
  };

  // ── Map click → reverse geocode ──────────────────────────────────────

  const handleMapClick = useCallback(async (coords) => {
    // Guard: never destructure coords directly — on some iOS/Leaflet versions it may be null
    if (!coords) return;
    const lat = coords.lat;
    const lon = coords.lon;
    if (lat == null || lon == null) return;
    const field = focusedField;
    if (!field) return;
    const fallback = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
    if (field === 'a') { setValA(fallback); setPointA({ lat, lon, name: fallback }); setResultsA([]); setFocusedField(null); }
    else               { setValB(fallback); setPointB({ lat, lon, name: fallback }); setResultsB([]); setFocusedField(null); }
    try {
      const data = await api.reverseGeocode(lat, lon, lang);
      if (data?.name && data.name !== fallback) {
        if (field === 'a') { setValA(data.name); setPointA(p => p ? { ...p, name: data.name } : null); }
        else               { setValB(data.name); setPointB(p => p ? { ...p, name: data.name } : null); }
      }
    } catch { /* keep coords */ }
  }, [focusedField]); // eslint-disable-line

  // ── Derived map props ─────────────────────────────────────────────────

  const cityCenter = (user?.city_lat && user?.city_lon)
    ? [user.city_lat, user.city_lon]
    : [55.7558, 37.6173];

  const mapCenter = pointA
    ? [pointA.lat, pointA.lon]
    : clientPos ? [clientPos.lat, clientPos.lon] : cityCenter;

  const pulseCenter = (panel === 'active' && activeOrder?.status === 'pending')
    ? (pointA ?? (activeOrder?.point_a_lat ? { lat: activeOrder.point_a_lat, lon: activeOrder.point_a_lon } : null))
    : null;

  // ─────────────────────────────────────────────────────────────────────

  if (panel === 'loading') return <LoadingScreen />;

  return (
    <div style={css.root}>
      <MapView
        center={mapCenter}
        pointA={pointA}
        pointB={pointB}
        driverPosition={driverPosition}
        selfPosition={clientPos}
        pulseCenter={pulseCenter}
        selectionMode={focusedField}
        onMapClick={handleMapClick}
        lang={lang}
        initialZoom
      />

      {/* Geo button — rendered outside MapView so it sits below the bottom panel */}
      {panel === 'address' && (
        <button
          onClick={handleGeolocate}
          style={{
            position: 'absolute',
            right: 16,
            bottom: 296,
            width: 44,
            height: 44,
            borderRadius: '50%',
            background: '#ffffff',
            border: 'none',
            boxShadow: '0 2px 10px rgba(0,0,0,0.18)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 450,
            cursor: 'pointer',
            outline: 'none',
          }}
        >
          <Navigation size={18} color={geoLoading ? '#ccc' : '#1A1A1A'} />
        </button>
      )}

      <TopBar
        panel={panel}
        pointA={pointA}
        pointB={pointB}
        activeOrder={activeOrder}
        onTapFrom={() => { setPanel('address'); setFocusedField('a'); }}
        onTapTo={()   => { setPanel('address'); setFocusedField('b'); }}
        onClearB={() => { setValB(''); setPointB(null); setPanel('address'); setFocusedField('b'); }}
      />

      {/* Bottom panel — always present, content animated per panel */}
      <div style={{ ...css.panel, ...(panel === 'confirm' ? css.panelTall : {}) }}>
        <div style={css.handle} />

        {error && (
          <div
            key={errorKey}
            style={css.errorRow}
            className="shake"
          >
            <XCircle size={14} color="var(--accent-danger)" style={{ flexShrink: 0 }} />
            <span style={css.errorText}>{error}</span>
            <button style={css.iconBtn} onClick={() => setError(null)}>
              <XCircle size={13} color="var(--text-secondary)" />
            </button>
          </div>
        )}

        {panel === 'address' && (
          <AddressPanel
            key="address"
            valA={valA}      onValA={handleValA}
            valB={valB}      onValB={handleValB}
            resultsA={resultsA} onPickA={pickA}
            resultsB={resultsB} onPickB={pickB}
            focusedField={focusedField}
            setFocusedField={setFocusedField}
            canCalculate={!!(pointA && pointB)}
            onCalculate={handleCalculate}
            loading={fareLoading}
          />
        )}

        {panel === 'confirm' && fare && (
          <ConfirmPanel
            key="confirm"
            pointA={pointA}
            pointB={pointB}
            fare={fare}
            payment={payment}
            onPayment={setPayment}
            carClass={carClass}
            onCarClass={(k) => { haptic.select(); setCarClass(k); }}
            onBack={() => setPanel('address')}
            onPlace={handlePlaceOrder}
            busy={busy}
            currency={user?.currency}
          />
        )}

        {panel === 'active' && (
          <ActivePanel
            key="active"
            order={activeOrder}
            onDone={handleDone}
            onCancel={handleCancel}
          />
        )}
      </div>
    </div>
  );
}

// ── TopBar ────────────────────────────────────────────────────────────────

function TopBar({ panel, pointA, pointB, activeOrder, onTapFrom, onTapTo, onClearB }) {
  const lang = useContext(LangContext);
  if (panel === 'active') {
    const st = STATUS_CONFIG[activeOrder?.status] ?? STATUS_CONFIG.pending;
    return (
      <div style={css.topBar} className="topbar">
        <span
          style={{ ...css.statusDot, background: st.color }}
          className={st.pulse ? 'pulse' : ''}
        />
        <span style={css.topBarText}>{t(st.i18nKey, lang)}</span>
        {activeOrder?.status === 'pending' && (
          <span style={css.dotRow}>
            <span className="dot-1">.</span>
            <span className="dot-2">.</span>
            <span className="dot-3">.</span>
          </span>
        )}
      </div>
    );
  }

  if (panel === 'confirm' && pointB) {
    return (
      <div style={css.topBar} className="topbar fade-in">
        <div style={css.topBarDotA} />
        <span style={{ ...css.topBarText, flex: 1 }} onClick={onTapFrom}>
          {shorten(pointA?.name ?? '—', 18)}
        </span>
        <span style={css.topBarArrow}>→</span>
        <div style={css.topBarDotB} />
        <span style={{ ...css.topBarText, flex: 1 }} onClick={onTapTo}>
          {shorten(pointB.name ?? '', 18)}
        </span>
      </div>
    );
  }

  return (
    <div style={{ ...css.topBar, cursor: 'pointer' }} className="topbar" onClick={onTapTo}>
      <Search size={16} color="var(--text-secondary)" style={{ flexShrink: 0 }} />
      <span style={{
        ...css.topBarText,
        color: pointB ? 'var(--text-primary)' : 'var(--text-secondary)',
        flex: 1,
      }}>
        {pointB ? shorten(pointB.name ?? '', 30) : t('where_to', lang)}
      </span>
      {pointB && (
        <button style={css.iconBtn} onClick={(e) => { e.stopPropagation(); onClearB(); }}>
          <XCircle size={16} color="var(--text-secondary)" />
        </button>
      )}
    </div>
  );
}

// ── AddressPanel ──────────────────────────────────────────────────────────

const AddressPanel = memo(function AddressPanel({
  valA, onValA, valB, onValB,
  resultsA, onPickA, resultsB, onPickB,
  focusedField, setFocusedField,
  canCalculate, onCalculate, loading,
}) {
  const lang = useContext(LangContext);
  const refA = useRef(null);
  const refB = useRef(null);

  useEffect(() => {
    if (focusedField === 'a') refA.current?.focus();
    else if (focusedField === 'b') refB.current?.focus();
  }, [focusedField]);

  return (
    <div style={css.section} className="panel-enter">
      <div style={css.addressTrack}>

        {/* Left dot track */}
        <div style={css.trackLeft}>
          <div style={css.dotA} />
          <div style={css.trackLine} />
          <div style={{
            ...css.dotB,
            background: focusedField === 'b' ? '#FFCC00' : '#C8C8C8',
            boxShadow:  focusedField === 'b' ? '0 0 0 3px rgba(255,204,0,0.25)' : 'none',
            transform:  focusedField === 'b' ? 'scale(1.15)' : 'scale(1)',
            transition: 'all 0.2s cubic-bezier(0.34, 1.56, 0.64, 1)',
          }} />
        </div>

        {/* Input fields */}
        <div style={css.trackRight}>

          <div style={{ position: 'relative', paddingBottom: 2 }}>
            <div style={css.fieldRow}>
              <input
                ref={refA}
                style={css.input}
                placeholder={t('from', lang)}
                value={valA}
                onChange={e => onValA(e.target.value)}
                onFocus={() => setFocusedField('a')}
              />
              {valA && (
                <button style={css.iconBtn} onClick={() => { onValA(''); setFocusedField('a'); }}>
                  <XCircle size={15} color="var(--text-secondary)" />
                </button>
              )}
            </div>
            <div className={`field-line${focusedField === 'a' ? ' focused' : ''}`} />
            {focusedField === 'a' && resultsA.length > 0 && (
              <Dropdown results={resultsA} onPick={onPickA} />
            )}
          </div>

          <div style={{ height: 20 }} />

          <div style={{ position: 'relative', paddingBottom: 2 }}>
            <div style={css.fieldRow}>
              <input
                ref={refB}
                style={css.input}
                placeholder={t('where_to', lang)}
                value={valB}
                onChange={e => onValB(e.target.value)}
                onFocus={() => setFocusedField('b')}
              />
              {valB && (
                <button style={css.iconBtn} onClick={() => { onValB(''); setFocusedField('b'); }}>
                  <XCircle size={15} color="var(--text-secondary)" />
                </button>
              )}
            </div>
            <div className={`field-line${focusedField === 'b' ? ' focused' : ''}`} />
            {focusedField === 'b' && resultsB.length > 0 && (
              <Dropdown results={resultsB} onPick={onPickB} />
            )}
          </div>

        </div>
      </div>

      {NON_LATIN_LANGS.has(lang) && (
        <p style={{ fontSize: 12, color: 'var(--text-secondary)', margin: '10px 0 0', lineHeight: 1.4 }}>
          {t('search_in_english_hint', lang)}
        </p>
      )}

      <button
        style={{ ...css.calcBtn, opacity: canCalculate && !loading ? 1 : 0.45, marginTop: 20 }}
        disabled={!canCalculate || loading}
        onClick={onCalculate}
        className="btn"
      >
        {loading
          ? <span style={css.btnSpinner} />
          : <Navigation size={17} color="#1A1A1A" />
        }
        <span style={css.calcBtnLabel}>{t('calculate_trip', lang)}</span>
      </button>
    </div>
  );
});

// ── Dropdown ──────────────────────────────────────────────────────────────

const Dropdown = memo(function Dropdown({ results, onPick }) {
  return (
    <div style={css.dropdown} className="dropdown fade-in">
      {results.map((r, i) => (
        <DropdownItem key={i} r={r} onPick={onPick} last={i === results.length - 1} />
      ))}
    </div>
  );
});

function DropdownItem({ r, onPick, last }) {
  const [pressed, setPressed] = useState(false);
  return (
    <button
      style={{
        ...css.dropdownItem,
        background: pressed ? '#F4F4F4' : 'transparent',
        borderBottom: last ? 'none' : '1px solid var(--border)',
        transition: 'background 0.15s ease',
      }}
      onMouseDown={() => { setPressed(true); onPick(r); }}
      onTouchStart={() => setPressed(true)}
      onTouchEnd={() => setPressed(false)}
      onMouseUp={() => setPressed(false)}
    >
      <div style={css.dropdownDot} />
      <span style={css.dropdownText}>{r.name}</span>
    </button>
  );
}

// ── ConfirmPanel ──────────────────────────────────────────────────────────

const NON_LATIN_LANGS = new Set(['zh', 'ja', 'ko', 'ar', 'fa', 'hi', 'th', 'vi', 'tl', 'ha', 'id']);

const USDT_RATE  = 0.0118;  // 1 RUB ≈ 0.0118 USDT
const STARS_PRICE_RUB = 1.75; // 1 Star = 1.75 руб (апрель 2026)

function _formatByPayment(priceRub, payment, currency, lang) {
  if (priceRub == null) return '—';
  if (payment === 'crypto') {
    return (Math.round(priceRub * USDT_RATE * 100) / 100).toFixed(2) + ' USDT';
  }
  if (payment === 'stars') {
    return Math.round(priceRub / STARS_PRICE_RUB) + ' ⭐';
  }
  return formatPrice(priceRub, currency ?? lang);
}

const ConfirmPanel = memo(function ConfirmPanel({
  pointA, pointB, fare, payment, onPayment,
  carClass, onCarClass, onBack, onPlace, busy, currency,
}) {
  const lang = useContext(LangContext);
  const selectedClass = CAR_CLASSES.find(c => c.key === carClass) ?? CAR_CLASSES[0];
  const basePrice = fare?.price ? Math.round(fare.price * selectedClass.mult) : null;

  const [priceDisplay, setPriceDisplay] = useState(null);
  useEffect(() => {
    setPriceDisplay(basePrice != null
      ? _formatByPayment(basePrice, payment, currency, lang)
      : '—'
    );
  }, [payment, basePrice, currency, lang]);

  return (
    <div style={{ ...css.section, overflowY: 'auto' }} className="panel-enter">

      {/* Route summary */}
      <div style={css.routeSummary} className="card">
        <div style={css.routeSummaryRow}>
          <div style={css.dotA} />
          <span style={css.routeAddr}>{shorten(pointA?.name ?? '—', 36)}</span>
        </div>
        <div style={{ ...css.trackLine, height: 10, margin: '3px 0 3px 4px' }} />
        <div style={css.routeSummaryRow}>
          <div style={{ ...css.dotB, background: '#FF3B30', boxShadow: 'none' }} />
          <span style={css.routeAddr}>{shorten(pointB?.name ?? '—', 36)}</span>
        </div>
        <div style={css.routeMetaRow}>
          <span style={css.routeMeta}>
            <Ruler size={13} color="var(--text-secondary)" />{fare.distance_km ?? '—'} {t('km', lang)}
          </span>
          <span style={css.routeMeta}>
            <Clock size={13} color="var(--text-secondary)" />~{fare.duration_min != null ? Math.round(fare.duration_min) : '—'} {t('minutes', lang)}
          </span>
          {/* Price — rerenders on payment change */}
          <span
            key={priceDisplay}
            style={{ ...css.routeMeta, fontWeight: 700, color: 'var(--text-primary)', fontSize: 18, marginLeft: 'auto' }}
            className="price-in"
          >
            {priceDisplay ?? '—'}
          </span>
          {fare.is_surge && (
            <div style={css.surgeTag}>
              <Zap size={11} color="var(--accent-danger)" />
              <span style={css.surgeText}>{t('surge', lang)}</span>
            </div>
          )}
        </div>
      </div>

      {/* Car class cards */}
      <div style={css.classScroll} className="scroll-x">
        {CAR_CLASSES.map((cls) => {
          const active   = carClass === cls.key;
          const clsPrice = fare?.price ? Math.round(fare.price * cls.mult) : null;
          return (
            <button
              key={cls.key}
              style={{ ...css.classCard, ...(active ? css.classCardActive : {}) }}
              className={`class-card${active ? ' selected' : ''}`}
              onClick={() => onCarClass(cls.key)}
            >
              <CarSvg type={cls.key} active={active} />
              <span style={css.classLabel}>{t(cls.i18nKey, lang)}</span>
              <span style={{ ...css.classPrice, color: active ? '#1A1A1A' : 'var(--text-secondary)' }}>
                {clsPrice != null ? _formatByPayment(clsPrice, payment, currency, lang) : `×${cls.mult}`}
              </span>
            </button>
          );
        })}
      </div>

      {/* Payment selector */}
      <div style={css.paymentRow}>
        {PAYMENT_OPTIONS.map((opt) => {
          const key    = opt.key;
          const Icon   = opt.Icon;
          const active = payment === key;
          return (
            <button
              key={key}
              style={{ ...css.payBtn, ...(active ? css.payBtnActive : {}) }}
              onClick={(e) => { e.currentTarget.blur(); haptic.select(); onPayment(key); }}
            >
              <Icon size={15} color={active ? '#1A1A1A' : 'var(--text-secondary)'} />
              <span style={{ ...css.payBtnLabel, color: active ? '#1A1A1A' : 'var(--text-secondary)' }}>
                {t(opt.i18nKey, lang)}
              </span>
            </button>
          );
        })}
      </div>

      {/* Order button */}
      <button
        style={{ ...css.calcBtn, opacity: busy ? 0.65 : 1, marginTop: 4 }}
        disabled={busy}
        onClick={onPlace}
        className="btn"
      >
        {busy ? <span style={css.btnSpinner} /> : null}
        <span style={css.calcBtnLabel}>{busy ? t('placing', lang) : t('order_ride', lang)}</span>
      </button>

      <button style={css.backBtn} onClick={onBack}>
        <ChevronLeft size={15} color="var(--text-secondary)" />
        {t('back', lang)}
      </button>
    </div>
  );
});

// ── ActivePanel ───────────────────────────────────────────────────────────

function ActivePanel({ order, onDone, onCancel }) {
  const lang      = useContext(LangContext);
  const st        = STATUS_CONFIG[order?.status] ?? STATUS_CONFIG.pending;
  const isPending = order?.status === 'pending';
  const hasDriver = order?.status === 'accepted' || order?.status === 'in_progress';

  // Animated dots counter (interval-based)
  const [dots, setDots] = useState('');
  useEffect(() => {
    if (!isPending) return;
    const t = setInterval(() => setDots(d => (typeof d === 'string' && d.length >= 3) ? '' : (d || '') + '.'), 500);
    return () => clearInterval(t);
  }, [isPending]);

  return (
    <div style={css.section} className="panel-enter">

      <div style={css.statusRow}>
        <span
          style={{ ...css.statusDot, background: st.color }}
          className={st.pulse ? 'pulse' : ''}
        />
        <span style={css.statusLabel}>
          {t(st.i18nKey, lang)}{isPending ? dots : ''}
        </span>
        <span style={css.orderId}>#{order?.id}</span>
      </div>

      {/* Driver card — appears when driver is assigned */}
      {hasDriver && (
        <div style={css.driverCard} className="driver-card slide-up">
          <div style={css.driverCardRow}>
            {/* Initials avatar */}
            <div style={css.driverAvatar}>
              <span style={css.driverInitial}>
                {(order.driver_name ?? 'В')[0].toUpperCase()}
              </span>
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={css.driverName}>{order.driver_name ?? 'Водитель'}</div>
              <div style={css.driverMeta}>
                {[order.car_brand, order.car_number].filter(Boolean).join(' · ')}
              </div>
            </div>
            {order.driver_phone && (
              <a href={`tel:${order.driver_phone}`} style={css.phoneBtn}>
                <Phone size={18} color="#1A1A1A" />
              </a>
            )}
          </div>

          <div style={css.driverDivider} />

          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <div style={css.driverRouteRow}>
              <div style={{ ...css.dotA, width: 8, height: 8 }} />
              <span style={css.driverRouteText}>{shorten(order.point_a ?? '—', 40)}</span>
            </div>
            <div style={css.driverRouteRow}>
              <div style={{ width: 8, height: 8, borderRadius: '50%', background: '#FF3B30', flexShrink: 0 }} />
              <span style={css.driverRouteText}>{shorten(order.point_b ?? '—', 40)}</span>
            </div>
          </div>
        </div>
      )}

      <div style={css.actionRow}>
        <button style={css.doneBtn} onClick={onDone}>
          {t('i_am_home', lang)}
        </button>
        <button style={css.cancelBtn} onClick={onCancel}>
          <AlertTriangle size={14} color="#fff" />
          {t('problem', lang)}
        </button>
      </div>
    </div>
  );
}

// ── LoadingScreen ─────────────────────────────────────────────────────────

function LoadingScreen() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: '100vw', height: '100vh', background: '#fff' }}>
      <div style={css.spinner} />
    </div>
  );
}

// ── Helpers ───────────────────────────────────────────────────────────────

function shorten(str, max) {
  if (!str) return '';
  return str.length > max ? str.slice(0, max) + '…' : str;
}

// ── Styles ────────────────────────────────────────────────────────────────

const css = {
  root: {
    position: 'relative',
    width: '100vw',
    height: '100vh',
    overflow: 'hidden',
  },

  // ── TopBar ──
  topBar: {
    position: 'absolute',
    top: 0, left: 0, right: 0,
    zIndex: 900,
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    height: 52,
    margin: '12px 12px 0',
    padding: '0 16px',
    background: '#ffffff',
    boxShadow: '0 2px 16px rgba(0,0,0,0.12)',
    borderRadius: 26,
  },
  topBarText: {
    fontSize: 15,
    fontWeight: 500,
    color: 'var(--text-primary)',
    whiteSpace: 'nowrap',
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    cursor: 'pointer',
  },
  topBarArrow: { fontSize: 13, color: 'var(--text-secondary)', flexShrink: 0 },
  topBarDotA:  { width: 8, height: 8, borderRadius: '50%', background: '#4f8ef7', flexShrink: 0 },
  topBarDotB:  { width: 8, height: 8, borderRadius: '50%', background: '#FF3B30', flexShrink: 0 },
  dotRow:  { fontSize: 18, color: 'var(--accent)', fontWeight: 700, letterSpacing: 1 },
  statusDot: { width: 10, height: 10, borderRadius: '50%', flexShrink: 0 },

  // ── Panel ──
  panel: {
    position: 'absolute',
    bottom: 0, left: 0, right: 0,
    background: '#ffffff',
    borderRadius: '20px 20px 0 0',
    boxShadow: '0 -4px 24px rgba(0,0,0,0.10)',
    padding: '10px 20px 32px',
    zIndex: 500,
    overflow: 'visible',
    display: 'flex',
    flexDirection: 'column',
  },
  panelTall: {
    maxHeight: '80vh',
    overflow: 'hidden',
  },
  handle: {
    width: 36, height: 4,
    background: '#DDDDDD',
    borderRadius: 2,
    margin: '0 auto 14px',
    flexShrink: 0,
  },

  // ── Section ──
  section: {
    display: 'flex',
    flexDirection: 'column',
    overflow: 'visible',
  },

  // ── Address track ──
  addressTrack: { display: 'flex', gap: 14, padding: '4px 0' },
  trackLeft: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    paddingTop: 10,
  },
  dotA: {
    width: 10, height: 10,
    borderRadius: '50%',
    background: '#4f8ef7',
    boxShadow: '0 0 0 3px rgba(79,142,247,0.2)',
    flexShrink: 0,
  },
  trackLine: {
    flex: 1,
    width: 2,
    minHeight: 20,
    background: 'repeating-linear-gradient(to bottom, #CCCCCC 0px, #CCCCCC 3px, transparent 3px, transparent 7px)',
    margin: '4px 0',
  },
  dotB: {
    width: 10, height: 10,
    borderRadius: '50%',
    flexShrink: 0,
  },
  trackRight: { flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 },
  fieldRow: { display: 'flex', alignItems: 'center', paddingBottom: 4 },
  input: {
    flex: 1,
    background: 'none',
    border: 'none',
    color: '#1A1A1A',
    fontSize: 16,
    fontWeight: 400,
    outline: 'none',
    minWidth: 0,
  },
  iconBtn: {
    background: 'none', border: 'none', padding: 0,
    cursor: 'pointer', display: 'flex', alignItems: 'center', flexShrink: 0,
  },

  // ── Dropdown ──
  dropdown: {
    position: 'absolute',
    bottom: 'calc(100% + 6px)',
    left: 0, right: 0,
    background: '#ffffff',
    border: '1px solid var(--border)',
    borderRadius: 16,
    zIndex: 700,
    maxHeight: 220,
    overflowY: 'scroll',
    WebkitOverflowScrolling: 'touch',
    overscrollBehavior: 'contain',
    boxShadow: '0 4px 20px rgba(0,0,0,0.12)',
  },
  dropdownItem: {
    display: 'flex',
    alignItems: 'center',
    gap: 10,
    width: '100%',
    padding: '11px 16px',
    background: 'none',
    border: 'none',
    cursor: 'pointer',
    textAlign: 'left',
  },
  dropdownDot: { width: 6, height: 6, borderRadius: '50%', background: '#C8C8C8', flexShrink: 0 },
  dropdownText: { fontSize: 14, color: '#1A1A1A', lineHeight: 1.4, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' },

  // ── Buttons ──
  calcBtn: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    width: '100%',
    height: 56,
    background: '#FFCC00',
    border: 'none',
    borderRadius: 16,
    cursor: 'pointer',
    transition: 'opacity 0.2s',
    flexShrink: 0,
    position: 'relative',
    overflow: 'hidden',
  },
  calcBtnLabel: { fontSize: 17, fontWeight: 700, color: '#1A1A1A' },
  btnSpinner: {
    display: 'inline-block',
    width: 20, height: 20,
    border: '2.5px solid rgba(26,26,26,0.2)',
    borderTop: '2.5px solid #1A1A1A',
    borderRadius: '50%',
    animation: 'spin 0.8s linear infinite',
  },
  backBtn: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    width: '100%',
    padding: '11px',
    background: 'transparent',
    border: 'none',
    cursor: 'pointer',
    fontSize: 14,
    fontWeight: 500,
    color: 'var(--text-secondary)',
    marginTop: 2,
  },

  // ── Confirm: route summary ──
  routeSummary: {
    background: 'var(--bg-card)',
    borderRadius: 16,
    padding: '14px 16px',
    display: 'flex',
    flexDirection: 'column',
    marginBottom: 10,
  },
  routeSummaryRow: {
    display: 'flex',
    alignItems: 'center',
    gap: 10,
  },
  routeAddr: {
    fontSize: 14,
    color: 'var(--text-primary)',
    flex: 1,
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },
  routeMetaRow: {
    display: 'flex',
    alignItems: 'center',
    gap: 10,
    marginTop: 8,
    paddingTop: 8,
    borderTop: '1px solid var(--border)',
    flexWrap: 'wrap',
  },
  routeMeta: {
    display: 'flex',
    alignItems: 'center',
    gap: 4,
    fontSize: 13,
    color: 'var(--text-secondary)',
  },
  surgeTag: {
    display: 'flex', alignItems: 'center', gap: 3,
    background: 'rgba(255,59,48,0.1)',
    border: '1px solid rgba(255,59,48,0.25)',
    borderRadius: 20,
    padding: '2px 7px',
  },
  surgeText: { fontSize: 11, color: 'var(--accent-danger)', fontWeight: 600 },

  // ── Car class ──
  classScroll: {
    display: 'flex',
    gap: 8,
    overflowX: 'auto',
    scrollbarWidth: 'none',
    padding: '4px 2px',
    marginBottom: 10,
  },
  classCard: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    gap: 4,
    padding: '10px 12px',
    background: 'var(--bg-card)',
    border: '2px solid var(--border)',
    borderRadius: 14,
    cursor: 'pointer',
    flexShrink: 0,
    minWidth: 80,
  },
  classCardActive: {
    background: '#FFFAE6',
    border: '2px solid #FFCC00',
  },
  classLabel: { fontSize: 12, fontWeight: 600, color: '#1A1A1A', whiteSpace: 'nowrap' },
  classPrice: { fontSize: 11, fontWeight: 500, whiteSpace: 'nowrap' },

  // ── Payment ──
  paymentRow: { display: 'flex', gap: 8, marginBottom: 10 },
  payBtn: {
    flex: 1,
    display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4,
    padding: '10px 4px',
    background: 'var(--bg-card)',
    border: '1.5px solid var(--border)',
    borderRadius: 14,
    cursor: 'pointer',
    transition: 'all 0.18s ease',
    outline: 'none',
  },
  payBtnActive: { background: '#FFF8D6', borderColor: '#FFCC00' },
  payBtnLabel:  { fontSize: 11, fontWeight: 600 },

  // ── Status / Active ──
  statusRow: { display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 },
  statusLabel: { fontSize: 18, fontWeight: 700, color: 'var(--text-primary)', flex: 1 },
  orderId: { fontSize: 12, color: 'var(--text-secondary)' },

  // ── Driver card ──
  driverCard: {
    background: 'var(--bg-card)',
    borderRadius: 16,
    padding: '14px 16px',
    marginBottom: 14,
  },
  driverCardRow: { display: 'flex', alignItems: 'center', gap: 12 },
  driverAvatar: {
    width: 48, height: 48,
    borderRadius: '50%',
    background: '#FFCC00',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    flexShrink: 0,
  },
  driverInitial: { fontSize: 20, fontWeight: 700, color: '#1A1A1A' },
  driverName:   { fontSize: 15, fontWeight: 600, color: 'var(--text-primary)', lineHeight: 1.2 },
  driverMeta:   { fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 },
  phoneBtn: {
    width: 40, height: 40,
    borderRadius: '50%',
    background: '#FFCC00',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    textDecoration: 'none',
    flexShrink: 0,
  },
  driverDivider: {
    height: 1,
    background: 'var(--border)',
    margin: '12px 0',
  },
  driverRouteRow: { display: 'flex', alignItems: 'center', gap: 8 },
  driverRouteText: {
    fontSize: 13,
    color: 'var(--text-secondary)',
    overflow: 'hidden',
    textOverflow: 'ellipsis',
    whiteSpace: 'nowrap',
  },

  // ── Action row ──
  actionRow: { display: 'flex', gap: 10 },
  doneBtn: {
    flex: 1, height: 48,
    background: 'var(--bg-card)',
    border: '1.5px solid var(--border)',
    borderRadius: 14,
    cursor: 'pointer',
    fontSize: 15, fontWeight: 600,
    color: 'var(--text-primary)',
  },
  cancelBtn: {
    flex: 1, height: 48,
    display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6,
    background: 'var(--accent-danger)',
    border: 'none',
    borderRadius: 14,
    cursor: 'pointer',
    fontSize: 15, fontWeight: 600,
    color: '#fff',
  },

  // ── Error ──
  errorRow: {
    display: 'flex', alignItems: 'center', gap: 8,
    background: 'rgba(255,59,48,0.08)',
    border: '1px solid rgba(255,59,48,0.2)',
    borderRadius: 12,
    padding: '9px 12px',
    marginBottom: 12,
    flexShrink: 0,
  },
  errorText: { flex: 1, fontSize: 13, color: 'var(--text-primary)' },

  // ── Spinner ──
  spinner: {
    width: 36, height: 36,
    border: '3px solid rgba(255,204,0,0.2)',
    borderTop: '3px solid #FFCC00',
    borderRadius: '50%',
    animation: 'spin 0.9s linear infinite',
  },
};
