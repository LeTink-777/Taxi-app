import { useState, useEffect, useRef, useCallback, useContext } from 'react';
import {
  Car, MapPin, Flag, Phone, Banknote,
  CreditCard, Power, PowerOff, CheckCircle,
  XCircle, AlertTriangle, Navigation, Clock,
  User, Wifi, WifiOff,
} from 'lucide-react';
import MapView from '../components/Map';
import * as api from '../api';
import * as tg from '../telegram';
import { haptic } from '../haptic';
import { LangContext } from '../App';
import { t } from '../i18n';
import { log, logError, logGeo } from '../logger';

// ── Constants ─────────────────────────────────────────────────────────────

const POLL_PENDING_MS  = 3_000;
const POLL_ACTIVE_MS   = 5_000;
const GEO_POST_MS      = 10_000;
const INCOMING_TIMEOUT = 30;

const PAYMENT_LABELS = {
  cash:   'Наличные',
  bank:   'Перевод',
  crypto: 'Крипта',
  stars:  'Telegram Stars',
};

// ── Root ──────────────────────────────────────────────────────────────────

export default function DriverApp({ userId, user }) {
  const lang = useContext(LangContext);
  // panel: 'loading' | 'offline' | 'online' | 'incoming' | 'active'
  const [panel,         setPanel]         = useState('loading');
  const [driverInfo,    setDriverInfo]    = useState(null);
  const [selfPosition,  setSelfPosition]  = useState(null);  // { lat, lon }
  const [incomingOrder, setIncomingOrder] = useState(null);
  const [activeOrder,   setActiveOrder]   = useState(null);
  const [rideStarted,   setRideStarted]   = useState(false); // Начать → Завершить
  const [timeLeft,      setTimeLeft]      = useState(INCOMING_TIMEOUT);
  const [busy,          setBusy]          = useState(false);
  const [error,         setError]         = useState(null);
  // 'prompt' | 'granted' | 'denied'
  const [geoStatus,      setGeoStatus]      = useState('prompt');
  const [geoStale,       setGeoStale]       = useState(false);
  const [geoApproximate, setGeoApproximate] = useState(false);
  const [debugInfo,      setDebugInfo]      = useState('');

  // Refs so callbacks are never stale
  const selfPosRef    = useRef(null);
  const incomingRef   = useRef(null);
  const panelRef      = useRef(panel);
  const lastGeoTime   = useRef(null);
  const watchIdRef    = useRef(null);
  selfPosRef.current  = selfPosition;
  incomingRef.current = incomingOrder;
  panelRef.current    = panel;

  // ── Initial load ──────────────────────────────────────────────────────

  useEffect(() => {
    api.getDriverInfo(userId)
      .then((info) => {
        setDriverInfo(info);
        // Check for already-active order
        return api.getDriverActiveOrder(userId).then((data) => {
          const order = data?.order;
          if (order && ['accepted', 'in_progress'].includes(order.status)) {
            setActiveOrder(order);
            setRideStarted(order.status === 'in_progress');
            setPanel('active');
          } else {
            setPanel(info.is_online ? 'online' : 'offline');
          }
        });
      })
      .catch(() => setPanel('offline'));
  }, [userId]);

  // ── Geolocation ────────────────────────────────────────────────────────
  // Cascade: Method1=LM requestAccess → Method2=requestLocation →
  //          Method3=navigator(cached) → Method4=navigator(low acc) → Method5=IP

  const startLocationUpdates = () => {
    if (watchIdRef.current != null) clearInterval(watchIdRef.current);
    const id = setInterval(() => {
      if (!navigator.geolocation) return;
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setSelfPosition({ lat: pos.coords.latitude, lon: pos.coords.longitude });
          lastGeoTime.current = Date.now();
          setGeoStale(false);
        },
        () => {
          navigator.geolocation.getCurrentPosition(
            (pos) => {
              setSelfPosition({ lat: pos.coords.latitude, lon: pos.coords.longitude });
              lastGeoTime.current = Date.now();
              setGeoStale(false);
            },
            () => {
              fetch('https://ipapi.co/json/')
                .then(r => r.json())
                .then(data => {
                  if (data.latitude && data.longitude) {
                    setSelfPosition({ lat: data.latitude, lon: data.longitude });
                    lastGeoTime.current = Date.now();
                    setGeoStale(false);
                  }
                })
                .catch(() => {});
            },
            { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 }
          );
        },
        { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 }
      );
    }, 15000);
    watchIdRef.current = id;
  };

  const applyGeoSuccess = (lat, lon) => {
    logGeo('GEO SUCCESS', { lat, lon });
    setDebugInfo('Успех: ' + lat.toFixed(4) + ', ' + lon.toFixed(4));
    setGeoStatus('granted');
    setSelfPosition({ lat, lon });
    lastGeoTime.current = Date.now();
    setGeoStale(false);
    startLocationUpdates();
  };

  const tryMethod5 = () => {
    logGeo('Trying IP geolocation');
    setDebugInfo('Пробую IP геолокацию...');
    fetch('https://ipapi.co/json/')
      .then(r => r.json())
      .then(data => {
        logGeo('IP geo result', { lat: data.latitude, lon: data.longitude, city: data.city });
        if (data.latitude && data.longitude) {
          applyGeoSuccess(data.latitude, data.longitude);
          setGeoApproximate(true);
        } else {
          logError('IP geo no coords');
          setDebugInfo('IP гео: нет координат');
          setGeoStatus('denied');
        }
      })
      .catch(e => {
        logError('IP geo failed', { e: e.message });
        setDebugInfo('IP гео ошибка: ' + e.message);
        setGeoStatus('denied');
      });
  };

  const tryMethod4 = () => {
    logGeo('Trying low accuracy geolocation');
    setDebugInfo('Пробую низкоточный GPS...');
    if (!navigator.geolocation) { tryMethod5(); return; }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        logGeo('low accuracy success', {
          lat: pos.coords.latitude, lon: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        });
        applyGeoSuccess(pos.coords.latitude, pos.coords.longitude);
      },
      (err) => {
        logError('low accuracy failed', { code: err.code });
        setDebugInfo('Низкоточный GPS: ошибка код=' + err.code);
        tryMethod5();
      },
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 }
    );
  };

  const tryMethod3 = () => {
    logGeo('Trying navigator.geolocation');
    setDebugInfo('Пробую navigator.geolocation...');
    if (!navigator.geolocation) { tryMethod4(); return; }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        logGeo('navigator success', {
          lat: pos.coords.latitude, lon: pos.coords.longitude,
        });
        applyGeoSuccess(pos.coords.latitude, pos.coords.longitude);
      },
      (err) => {
        logError('navigator failed', { code: err.code, msg: err.message });
        setDebugInfo('navigator ошибка код=' + err.code);
        tryMethod4();
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 }
    );
  };

  const tryMethod2 = () => {
    logGeo('Trying postMessage method');
    setDebugInfo('Пробую tg.requestLocation...');
    try {
      window.Telegram.WebApp.requestLocation((data) => {
        logGeo('requestLocation result', { data });
        if (data?.latitude) {
          applyGeoSuccess(data.latitude, data.longitude);
        } else {
          tryMethod3();
        }
      });
    } catch (e) {
      logError('requestLocation failed', { e: e.message });
      setDebugInfo('requestLocation: ' + e.message);
      tryMethod3();
    }
  };

  const getLocationFromLM = (lm) => {
    logGeo('LM getLocation called');
    setDebugInfo('Получаю координаты через LM...');
    lm.getLocation((location) => {
      logGeo('LM getLocation result', { location });
      if (location) {
        applyGeoSuccess(location.latitude, location.longitude);
      } else {
        logGeo('LM getLocation null, trying method 2');
        setDebugInfo('LM вернул null, пробую method 2...');
        tryMethod2();
      }
    });
  };

  const requestGeoPermission = () => {
    logGeo('Permission requested — starting cascade');
    setDebugInfo('Запрашиваю...');

    const tg = window.Telegram?.WebApp;
    const lm = tg?.LocationManager;

    if (!lm) {
      logGeo('No LM, skipping to method 2');
      setDebugInfo('LM недоступен, пробую method 2...');
      tryMethod2();
      return;
    }

    logGeo('LM init start');
    setDebugInfo('Инициализирую LocationManager...');

    lm.init(() => {
      logGeo('LM init done', {
        isInited: lm.isInited,
        isAccessGranted: lm.isAccessGranted,
        isAccessRequested: lm.isAccessRequested,
      });
      setDebugInfo(
        'LM inited. granted=' + lm.isAccessGranted +
        ' requested=' + lm.isAccessRequested
      );

      if (lm.isAccessGranted) {
        getLocationFromLM(lm);
        return;
      }

      logGeo('LM requestAccess attempt');
      setDebugInfo('Запрашиваю разрешение через LM...');
      try {
        let callbackFired = false;
        lm.requestAccess(true, (granted) => {
          logGeo('LM requestAccess callback', { granted });
          setDebugInfo('requestAccess result: ' + granted);
          callbackFired = true;
          if (granted) {
            getLocationFromLM(lm);
          } else {
            tryMethod2();
          }
        });
        setTimeout(() => {
          if (geoStatus !== 'granted' && !callbackFired) {
            logGeo('LM requestAccess timeout, trying method 2');
            setDebugInfo('LM timeout, пробую method 2...');
            tryMethod2();
          }
        }, 3000);
      } catch (e) {
        logError('LM requestAccess failed', { e: e.message });
        setDebugInfo('LM requestAccess: ' + e.message);
        tryMethod2();
      }
    });
  };

  // Clean up interval on unmount
  useEffect(() => {
    return () => {
      if (watchIdRef.current != null) clearInterval(watchIdRef.current);
    };
  }, []);

  // ── Geo staleness detector (check every 2s) ───────────────────────────
  useEffect(() => {
    const id = setInterval(() => {
      if (lastGeoTime.current != null) {
        setGeoStale(Date.now() - lastGeoTime.current > 5_000);
      }
    }, 2_000);
    return () => clearInterval(id);
  }, []);

  // ── POST driver location every 10s ───────────────────────────────────

  useEffect(() => {
    const id = setInterval(() => {
      const pos = selfPosRef.current;
      if (pos) api.postDriverLocation(userId, pos.lat, pos.lon).catch(() => {});
    }, GEO_POST_MS);
    return () => clearInterval(id);
  }, [userId]);

  // ── Poll for pending order (while online) ────────────────────────────

  const checkPending = useCallback(async () => {
    try {
      const data = await api.getDriverPendingOrder(userId);
      const order = data?.order;
      if (order && panelRef.current === 'online') {
        setIncomingOrder(order);
        setTimeLeft(INCOMING_TIMEOUT);
        setPanel('incoming');
      }
    } catch { /* ignore */ }
  }, [userId]);

  useEffect(() => {
    if (panel !== 'online') return;
    const id = setInterval(checkPending, POLL_PENDING_MS);
    return () => clearInterval(id);
  }, [panel, checkPending]);

  // ── Poll active order status ─────────────────────────────────────────

  const checkActive = useCallback(async () => {
    try {
      const data = await api.getDriverActiveOrder(userId);
      const order = data?.order;
      if (order && ['accepted', 'in_progress'].includes(order.status)) {
        setActiveOrder((prev) => ({ ...prev, ...order }));
      } else if (!order) {
        // Order was cancelled by client
        setActiveOrder(null);
        setPanel('online');
      }
    } catch { /* ignore */ }
  }, [userId]);

  useEffect(() => {
    if (panel !== 'active') return;
    const id = setInterval(checkActive, POLL_ACTIVE_MS);
    return () => clearInterval(id);
  }, [panel, checkActive]);

  // ── Incoming order countdown timer ───────────────────────────────────

  useEffect(() => {
    if (panel !== 'incoming') return;
    const id = setInterval(() => {
      setTimeLeft((prev) => {
        if (prev <= 1) {
          // Auto-reject on timeout
          const order = incomingRef.current;
          if (order) {
            api.rejectOrder(order.id, userId).catch(() => {});
          }
          setIncomingOrder(null);
          setPanel('online');
          return INCOMING_TIMEOUT;
        }
        return prev - 1;
      });
    }, 1_000);
    return () => {
      clearInterval(id);
      setTimeLeft(INCOMING_TIMEOUT);
    };
  }, [panel, userId]);

  // ── Toggle online / offline ──────────────────────────────────────────

  const handleGoOnline = async () => {
    if (geoStatus !== 'granted') return;
    haptic.medium();
    setBusy(true);
    log('Going online');
    try {
      await api.setDriverStatus(userId, true);
      log('Online success');
      setPanel('online');
    } catch (err) {
      haptic.error();
      logError('Online failed', { error: err?.response?.data?.error ?? String(err) });
      if (err?.response?.data?.error === 'not_verified') {
        setError(t('driver_not_verified', lang));
      } else {
        setError('Ошибка подключения');
      }
    }
    finally { setBusy(false); }
  };

  const handleGoOffline = async () => {
    haptic.light();
    setBusy(true);
    try {
      await api.setDriverStatus(userId, false);
      setPanel('offline');
    } catch { haptic.error(); setError('Ошибка отключения'); }
    finally { setBusy(false); }
  };

  // ── Accept / reject incoming order ───────────────────────────────────

  const handleAccept = async () => {
    const order = incomingOrder;
    if (!order) return;
    haptic.success();
    setBusy(true);
    try {
      const result = await api.acceptOrder(order.id, userId);
      if (result.ok !== false) {
        const data = await api.getDriverActiveOrder(userId);
        setActiveOrder(data?.order ?? order);
        setRideStarted(false);
        setIncomingOrder(null);
        setPanel('active');
      } else {
        // Already taken
        setIncomingOrder(null);
        setPanel('online');
      }
    } catch { setError('Не удалось принять заказ'); }
    finally { setBusy(false); }
  };

  const handleReject = async () => {
    const order = incomingOrder;
    if (!order) return;
    haptic.light();
    setBusy(true);
    try {
      await api.rejectOrder(order.id, userId);
      setIncomingOrder(null);
      setPanel('online');
    } catch { setError('Ошибка'); }
    finally { setBusy(false); }
  };

  // ── Ride lifecycle ────────────────────────────────────────────────────

  const handleStartRide = async () => {
    if (!activeOrder) return;
    haptic.medium();
    setBusy(true);
    try {
      await api.startOrder(activeOrder.id);
      setRideStarted(true);
      setActiveOrder((prev) => ({ ...prev, status: 'in_progress' }));
    } catch { setError('Ошибка запуска поездки'); }
    finally { setBusy(false); }
  };

  const handleCompleteRide = async () => {
    if (!activeOrder) return;
    haptic.success();
    setBusy(true);
    try {
      await api.completeOrder(activeOrder.id);
      setActiveOrder(null);
      setRideStarted(false);
      setPanel('online');
    } catch { setError('Ошибка завершения поездки'); }
    finally { setBusy(false); }
  };

  const handleProblem = async () => {
    haptic.warning();
    await tg.showAlert('Свяжитесь с поддержкой через бота. Заказ сохранён.');
  };

  // ── Map props ────────────────────────────────────────────────────────

  // Map center: own position > city center from profile
  const cityCenter = (user?.city_lat && user?.city_lon)
    ? [user.city_lat, user.city_lon]
    : [55.7558, 37.6173];
  const mapCenter = selfPosition
    ? [selfPosition.lat, selfPosition.lon]
    : cityCenter;

  // Route line: before ride start → driver→pointA; after → pointA→pointB
  let routePoints = null;
  if (panel === 'active' && activeOrder) {
    const pA = activeOrder.point_a_lat && activeOrder.point_a_lon
      ? [activeOrder.point_a_lat, activeOrder.point_a_lon] : null;
    const pB = activeOrder.point_b_lat && activeOrder.point_b_lon
      ? [activeOrder.point_b_lat, activeOrder.point_b_lon] : null;

    if (!rideStarted && selfPosition && pA) {
      routePoints = [[selfPosition.lat, selfPosition.lon], pA];
    } else if (rideStarted && pA && pB) {
      routePoints = [pA, pB];
    }
  }

  const mapPointA = (panel === 'active' && activeOrder?.point_a_lat)
    ? { lat: activeOrder.point_a_lat, lon: activeOrder.point_a_lon, name: activeOrder.point_a }
    : null;
  const mapPointB = (panel === 'active' && rideStarted && activeOrder?.point_b_lat)
    ? { lat: activeOrder.point_b_lat, lon: activeOrder.point_b_lon, name: activeOrder.point_b }
    : null;

  // ─────────────────────────────────────────────────────────────────────

  if (panel === 'loading') return <LoadingScreen />;
  if (geoStatus === 'prompt') return <GeoPermissionScreen lang={lang} onRequest={requestGeoPermission} debugInfo={debugInfo} />;
  if (geoStatus === 'denied') return <GeoBlockedScreen lang={lang} onRetry={requestGeoPermission} />;

  return (
    <div style={css.root}>
      <MapView
        center={mapCenter}
        pointA={mapPointA}
        pointB={mapPointB}
        selfPosition={selfPosition}
        routePoints={routePoints}
        lang={lang}
      />

      {/* Bottom panel — key changes on 'incoming' to retrigger slide-up */}
      <div
        key={panel === 'incoming' ? 'incoming' : 'static'}
        style={{ ...css.panel, ...(panel === 'incoming' ? css.panelTall : {}) }}
        className={panel === 'incoming' ? 'slide-up' : ''}
      >
        <div style={css.handle} />

        <GeoIndicator active={geoStatus === 'granted' && !geoStale} lang={lang} />

        {error && <ErrorBanner msg={error} onDismiss={() => setError(null)} />}

        {panel === 'offline'  && <OfflinePanel  onGoOnline={handleGoOnline}  busy={busy} driverInfo={driverInfo} user={user} geoOk={geoStatus === 'granted'} geoApproximate={geoApproximate} />}
        {panel === 'online'   && <OnlinePanel   onGoOffline={handleGoOffline} busy={busy} driverInfo={driverInfo} user={user} />}
        {panel === 'incoming' && incomingOrder && (
          <IncomingPanel
            order={incomingOrder}
            timeLeft={timeLeft}
            onAccept={handleAccept}
            onReject={handleReject}
            busy={busy}
            selfPosition={selfPosition}
          />
        )}
        {panel === 'active' && activeOrder && (
          <ActivePanel
            order={activeOrder}
            rideStarted={rideStarted}
            onStart={handleStartRide}
            onComplete={handleCompleteRide}
            onProblem={handleProblem}
            busy={busy}
          />
        )}
      </div>
    </div>
  );
}

// ── OfflinePanel ──────────────────────────────────────────────────────────

function OfflinePanel({ onGoOnline, busy, driverInfo, user, geoOk, geoApproximate }) {
  const lang = useContext(LangContext);
  return (
    <div style={css.section}>
      <DriverHeader driverInfo={driverInfo} user={user} />
      <div style={css.statusHeading}>
        <WifiOff size={20} color="var(--text-secondary)" />
        <span style={{ ...css.statusTitle, color: 'var(--text-secondary)' }}>Вы не в сети</span>
      </div>
      <ActionButton
        Icon={Power}
        label="Выйти на линию"
        color="#ffcc00"
        textColor="#1a1a1a"
        onClick={onGoOnline}
        busy={busy || !geoOk}
      />
      {geoApproximate && (
        <div style={{
          marginTop: 10,
          padding: '10px 14px',
          background: '#fffbe6',
          border: '1px solid #ffe58f',
          borderRadius: 10,
          fontSize: 13,
          color: '#7c5a00',
          lineHeight: 1.5,
        }}>
          ⚠️ Позиция приблизительная (по IP).<br />
          Для точной геолокации разрешите доступ в настройках Telegram.
        </div>
      )}
    </div>
  );
}

// ── GeoPermissionScreen ───────────────────────────────────────────────────────
// Shown on first open — button press triggers the system permission dialog (iOS-safe)

function GeoPermissionScreen({ lang, onRequest, debugInfo }) {
  return (
    <div style={{
      display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      minHeight: '100vh', padding: '24px 20px',
      background: 'var(--bg-primary)',
    }}>
      <div style={{
        background: 'var(--bg-surface)',
        borderRadius: 20, padding: 28,
        maxWidth: 360, width: '100%',
        boxShadow: '0 8px 32px rgba(0,0,0,0.18)',
        display: 'flex', flexDirection: 'column',
        alignItems: 'center', gap: 16, textAlign: 'center',
      }}>
        <MapPin size={52} color="#ffcc00" />
        <h2 style={{ fontSize: 20, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
          {t('geo_permission_title', lang)}
        </h2>
        <p style={{
          fontSize: 14, color: 'var(--text-secondary)',
          lineHeight: 1.65, margin: 0,
        }}>
          {t('geo_permission_desc', lang)}
        </p>
        <button
          style={{
            width: '100%', padding: '14px 16px',
            background: '#ffcc00', border: 'none', borderRadius: 12,
            fontSize: 15, fontWeight: 600, color: '#1a1a1a', cursor: 'pointer',
          }}
          onClick={onRequest}
        >
          {t('geo_permission_btn', lang)}
        </button>
        {debugInfo && (
          <p style={{ fontSize: 11, color: '#999',
                      textAlign: 'center', marginTop: 8,
                      wordBreak: 'break-all' }}>
            {debugInfo}
          </p>
        )}
      </div>
    </div>
  );
}

// ── GeoBlockedScreen ──────────────────────────────────────────────────────────
// Shown after the user explicitly denied the permission dialog

function GeoBlockedScreen({ lang, onRetry }) {
  const [accordionOpen, setAccordionOpen] = useState(false);

  const isIOS      = /iPad|iPhone|iPod/.test(navigator.userAgent);
  const isTelegram = !!(window.Telegram?.WebApp?.initData);
  const steps = isTelegram
    ? (isIOS ? t('geo_ios_telegram_steps', lang) : t('geo_android_telegram_steps', lang))
    : (isIOS ? t('geo_ios_hint', lang) : t('geo_android_hint', lang));

  return (
    <div style={{
      display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
      minHeight: '100vh', padding: '24px 20px',
      background: 'var(--bg-primary)',
    }}>
      <div style={{
        background: 'var(--bg-surface)',
        borderRadius: 20, padding: 28,
        maxWidth: 360, width: '100%',
        boxShadow: '0 8px 32px rgba(0,0,0,0.18)',
        display: 'flex', flexDirection: 'column',
        alignItems: 'center', gap: 16, textAlign: 'center',
      }}>
        <AlertTriangle size={52} color="#ffcc00" />
        <h2 style={{ fontSize: 20, fontWeight: 700, color: 'var(--text-primary)', margin: 0 }}>
          {t('geo_required_title', lang)}
        </h2>
        <p style={{
          fontSize: 14, color: 'var(--text-primary)',
          lineHeight: 1.65, margin: 0,
          textAlign: 'left', whiteSpace: 'pre-line', alignSelf: 'stretch',
        }}>
          {t('geo_denied_text', lang)}
        </p>

        {/* Accordion: how to enable */}
        <div style={{ width: '100%', textAlign: 'left' }}>
          <button
            style={{
              width: '100%', padding: '13px 16px',
              background: accordionOpen ? 'rgba(255,204,0,0.12)' : '#ffcc00',
              border: accordionOpen ? '1.5px solid #ffcc00' : 'none',
              borderRadius: accordionOpen ? '12px 12px 0 0' : 12,
              fontSize: 15, fontWeight: 600,
              color: accordionOpen ? '#ffcc00' : '#1a1a1a',
              cursor: 'pointer', display: 'flex',
              alignItems: 'center', justifyContent: 'space-between',
            }}
            onClick={() => setAccordionOpen((o) => !o)}
          >
            <span>{t('geo_show_instructions', lang)}</span>
            <span style={{ fontSize: 12, transform: accordionOpen ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s' }}>▼</span>
          </button>
          {accordionOpen && (
            <div style={{
              padding: '14px 16px',
              background: 'rgba(255,204,0,0.07)',
              border: '1.5px solid #ffcc00',
              borderTop: 'none',
              borderRadius: '0 0 12px 12px',
              fontSize: 13, color: 'var(--text-primary)',
              lineHeight: 1.7, whiteSpace: 'pre-line',
            }}>
              {steps}
            </div>
          )}
        </div>

        <button
          style={{
            width: '100%', padding: '13px 16px',
            background: 'transparent',
            border: '1.5px solid #ffcc00', borderRadius: 12,
            fontSize: 15, fontWeight: 600, color: '#ffcc00', cursor: 'pointer',
          }}
          onClick={onRetry}
        >
          {t('geo_retry_btn', lang)}
        </button>
      </div>
    </div>
  );
}

// ── GeoIndicator ──────────────────────────────────────────────────────────────

function GeoIndicator({ active, lang }) {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 6,
      marginBottom: 6, flexShrink: 0,
    }}>
      <div style={{
        width: 8, height: 8, borderRadius: '50%', flexShrink: 0,
        background: active ? '#22c55e' : 'var(--accent-danger)',
      }} />
      <span style={{ fontSize: 11, color: 'var(--text-secondary)', letterSpacing: '0.03em' }}>
        {active ? t('geo_active', lang) : t('geo_inactive', lang)}
      </span>
    </div>
  );
}

// ── OnlinePanel ───────────────────────────────────────────────────────────

function OnlinePanel({ onGoOffline, busy, driverInfo, user }) {
  return (
    <div style={css.section}>
      <DriverHeader driverInfo={driverInfo} user={user} />
      <div style={css.statusHeading}>
        <Wifi size={20} color="#22c55e" />
        <span style={{ ...css.statusTitle, color: '#22c55e' }}>На линии</span>
        <span style={css.onlineDot} className="pulse" />
      </div>
      <p style={css.onlineHint}>Ожидаем входящие заказы...</p>
      <ActionButton
        Icon={PowerOff}
        label="Завершить смену"
        color="var(--text-secondary)"
        borderColor="var(--border)"
        ghost
        onClick={onGoOffline}
        busy={busy}
      />
    </div>
  );
}

// ── Haversine distance helper ─────────────────────────────────────────────

function haversineKm(lat1, lon1, lat2, lon2) {
  const R = 6371;
  const dLat = (lat2 - lat1) * Math.PI / 180;
  const dLon = (lon2 - lon1) * Math.PI / 180;
  const a = Math.sin(dLat / 2) ** 2
    + Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180)
    * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.asin(Math.sqrt(a));
}

// ── IncomingPanel ─────────────────────────────────────────────────────────

function IncomingPanel({ order, timeLeft, onAccept, onReject, busy, selfPosition }) {
  const payLabel = PAYMENT_LABELS[order.payment_method] ?? order.payment_method;

  const distKm = (selfPosition && order.point_a_lat && order.point_a_lon)
    ? haversineKm(selfPosition.lat, selfPosition.lon, order.point_a_lat, order.point_a_lon)
    : null;

  return (
    <div style={css.section}>
      <div style={css.incomingHeader}>
        <span style={css.incomingTitle}>Новый заказ #{order.id}</span>
        <CircularTimer seconds={timeLeft} total={INCOMING_TIMEOUT} />
      </div>

      <div style={css.card}>
        <InfoRow Icon={MapPin}    color="#4f8ef7"               label={order.point_a} />
        <InfoRow Icon={Flag}      color="var(--accent-danger)"  label={order.point_b} />
        <div style={css.cardDivider} />
        <InfoRow
          Icon={Banknote}
          color="var(--text-secondary)"
          label={order.price ? `${order.price} ₽` : 'Цена договорная'}
          dim
        />
        <InfoRow Icon={CreditCard} color="var(--text-secondary)" label={payLabel} dim />
        {distKm !== null && (
          <InfoRow
            Icon={Navigation}
            color="var(--text-secondary)"
            label={`${distKm < 1 ? `${Math.round(distKm * 1000)} м` : `${distKm.toFixed(1)} км`} до подачи`}
            dim
          />
        )}
      </div>

      <div style={css.incomingButtons}>
        <button
          style={{ ...css.rejectBtn, opacity: busy ? 0.5 : 1 }}
          onClick={onReject}
          disabled={busy}
        >
          <XCircle size={16} color="var(--text-secondary)" />
          <span style={{ color: 'var(--text-secondary)', fontSize: 14, fontWeight: 600 }}>
            Отклонить
          </span>
        </button>
        <button
          style={{ ...css.acceptBtn, opacity: busy ? 0.5 : 1 }}
          onClick={onAccept}
          disabled={busy}
        >
          <CheckCircle size={16} color="#1a1a1a" />
          <span style={{ color: '#1a1a1a', fontSize: 15, fontWeight: 700 }}>Принять</span>
        </button>
      </div>
    </div>
  );
}

// ── CircularTimer ─────────────────────────────────────────────────────────

function CircularTimer({ seconds, total }) {
  const R    = 20;
  const circ = 2 * Math.PI * R;
  const offset = circ * (1 - seconds / total);
  const color  = seconds <= 10 ? 'var(--accent-danger)' : 'var(--accent)';

  return (
    <svg width="52" height="52" viewBox="0 0 50 50">
      <circle cx="25" cy="25" r={R} fill="none" stroke="var(--border)" strokeWidth="3" />
      <circle
        cx="25" cy="25" r={R}
        fill="none"
        stroke={color}
        strokeWidth="3"
        strokeDasharray={circ}
        strokeDashoffset={offset}
        strokeLinecap="round"
        transform="rotate(-90 25 25)"
        style={{ transition: 'stroke-dashoffset 0.9s linear, stroke 0.3s' }}
      />
      <text
        x="25" y="25"
        textAnchor="middle"
        dominantBaseline="central"
        style={{ fill: 'var(--text-primary)', fontSize: 14, fontWeight: 700, fontFamily: 'system-ui' }}
      >
        {seconds}
      </text>
    </svg>
  );
}

// ── ActivePanel ───────────────────────────────────────────────────────────

function ActivePanel({ order, rideStarted, onStart, onComplete, onProblem, busy }) {
  const payLabel = PAYMENT_LABELS[order.payment_method] ?? order.payment_method;

  return (
    <div style={css.section}>
      {/* Client card */}
      <div style={css.card}>
        <InfoRow Icon={User}    color="var(--accent)"        label="Клиент" bold />
        {order.client_phone && (
          <a href={`tel:${order.client_phone}`} style={css.phoneLink}>
            <Phone size={16} color="var(--accent)" />
            <span>{order.client_phone}</span>
          </a>
        )}
        <div style={css.cardDivider} />
        <InfoRow Icon={MapPin}    color="var(--accent)"        label={order.point_a} sublabel="Подача" />
        <InfoRow Icon={Flag}      color="var(--accent-danger)"  label={order.point_b} sublabel="Назначение" />
        <div style={css.cardDivider} />
        <InfoRow
          Icon={Banknote}
          color="var(--text-secondary)"
          label={order.price ? `${order.price} ₽ · ${payLabel}` : payLabel}
          dim
        />
      </div>

      {/* Ride control button */}
      {!rideStarted ? (
        <ActionButton
          Icon={Navigation}
          label="Начать поездку"
          color="#ffcc00"
          textColor="#1a1a1a"
          onClick={onStart}
          busy={busy}
        />
      ) : (
        <ActionButton
          Icon={CheckCircle}
          label="Завершить поездку"
          color="#22c55e"
          onClick={onComplete}
          busy={busy}
        />
      )}

      {/* Problem button */}
      <button style={{ ...css.dangerBtn, marginTop: 8 }} onClick={onProblem}>
        <AlertTriangle size={16} color="#fff" />
        <span style={{ fontSize: 15, fontWeight: 600, color: '#fff' }}>
          Проблема с заказом
        </span>
      </button>
    </div>
  );
}

// ── Shared components ─────────────────────────────────────────────────────

function DriverHeader({ driverInfo, user }) {
  if (!driverInfo && !user) return null;
  return (
    <div style={css.driverHeader}>
      <div style={css.driverAvatar}>
        <Car size={20} color="var(--accent)" />
      </div>
      <div>
        <p style={css.driverName}>{user?.full_name ?? 'Водитель'}</p>
        {driverInfo && (
          <p style={css.driverCar}>{driverInfo.car_brand} · {driverInfo.car_number}</p>
        )}
      </div>
    </div>
  );
}

function InfoRow({ Icon, color, label, sublabel, dim = false, bold = false }) {
  return (
    <div style={css.infoRow}>
      <Icon size={16} color={color} style={{ flexShrink: 0 }} />
      <div style={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
        <span style={{ fontSize: 14, color: dim ? 'var(--text-secondary)' : 'var(--text-primary)', fontWeight: bold ? 600 : 400, lineHeight: 1.3 }}>
          {label ?? '—'}
        </span>
        {sublabel && (
          <span style={{ fontSize: 11, color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            {sublabel}
          </span>
        )}
      </div>
    </div>
  );
}

function ActionButton({ Icon, label, color, textColor, ghost = false, borderColor, onClick, busy }) {
  const fg = ghost ? color : (textColor ?? '#fff');
  return (
    <button
      style={{
        ...css.actionBtn,
        background: ghost ? 'transparent' : color,
        border: ghost ? `1px solid ${borderColor ?? color}` : 'none',
        opacity: busy ? 0.55 : 1,
      }}
      onClick={onClick}
      disabled={busy}
    >
      {busy
        ? <span style={{ ...css.spinner, borderTopColor: fg }} />
        : <Icon size={16} color={fg} />
      }
      <span style={{ fontSize: 15, fontWeight: 600, color: fg }}>
        {label}
      </span>
    </button>
  );
}

function ErrorBanner({ msg, onDismiss }) {
  return (
    <div style={css.errorRow}>
      <AlertTriangle size={15} color="var(--accent-danger)" />
      <span style={css.errorText}>{msg}</span>
      <button style={css.iconBtn} onClick={onDismiss}>
        <XCircle size={14} color="var(--text-secondary)" />
      </button>
    </div>
  );
}

function LoadingScreen() {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', width: '100vw', height: '100vh', background: 'var(--bg-primary)' }}>
      <div style={css.spinner} />
    </div>
  );
}

// ── Styles ─────────────────────────────────────────────────────────────────

const css = {
  root: {
    position: 'relative',
    width: '100vw',
    height: '100vh',
    overflow: 'hidden',
  },

  panel: {
    position: 'absolute',
    bottom: 0, left: 0, right: 0,
    height: 260,
    background: 'var(--bg-surface)',
    borderRadius: '16px 16px 0 0',
    borderTop: '1px solid var(--border)',
    padding: '10px 16px 28px',
    zIndex: 500,
    display: 'flex',
    flexDirection: 'column',
    overflow: 'hidden',
    transition: 'height 0.3s ease',
  },
  panelTall: {
    height: 380,
  },

  handle: {
    width: 36, height: 4,
    background: 'var(--border)',
    borderRadius: 2,
    margin: '0 auto 12px',
    flexShrink: 0,
  },

  section: {
    flex: 1,
    display: 'flex',
    flexDirection: 'column',
    gap: 8,
    overflow: 'hidden',
  },

  // Driver identity header
  driverHeader: {
    display: 'flex',
    alignItems: 'center',
    gap: 12,
    paddingBottom: 6,
    borderBottom: '1px solid var(--border)',
    marginBottom: 4,
  },
  driverAvatar: {
    width: 42, height: 42,
    borderRadius: '50%',
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    flexShrink: 0,
  },
  driverName: { fontSize: 15, fontWeight: 600, color: 'var(--text-primary)' },
  driverCar:  { fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 },

  // Status heading
  statusHeading: {
    display: 'flex',
    alignItems: 'center',
    gap: 10,
  },
  statusTitle: {
    fontSize: 17,
    fontWeight: 700,
    flex: 1,
  },
  onlineDot: {
    width: 10, height: 10,
    borderRadius: '50%',
    background: '#22c55e',
    flexShrink: 0,
  },
  onlineHint: {
    fontSize: 13,
    color: 'var(--text-secondary)',
    marginBottom: 4,
  },

  // Incoming order
  incomingHeader: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 2,
  },
  incomingTitle: {
    fontSize: 17,
    fontWeight: 700,
    color: 'var(--text-primary)',
  },

  incomingButtons: {
    display: 'flex',
    gap: 10,
    marginTop: 4,
  },
  rejectBtn: {
    flex: '0 0 38%',
    display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 7,
    padding: '13px 8px',
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 12,
    cursor: 'pointer',
    transition: 'opacity 0.2s',
  },
  acceptBtn: {
    flex: '1 1 auto',
    display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8,
    padding: '13px 8px',
    background: '#ffcc00',
    border: 'none',
    borderRadius: 12,
    cursor: 'pointer',
    transition: 'opacity 0.2s',
  },

  // Info card
  card: {
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 12,
    padding: '10px 14px',
    display: 'flex',
    flexDirection: 'column',
    gap: 7,
  },
  cardDivider: {
    height: 1,
    background: 'var(--border)',
    margin: '2px 0',
  },
  infoRow: {
    display: 'flex',
    alignItems: 'flex-start',
    gap: 10,
  },
  phoneLink: {
    display: 'inline-flex',
    alignItems: 'center',
    gap: 8,
    fontSize: 14,
    fontWeight: 500,
    color: 'var(--accent)',
    textDecoration: 'none',
  },

  // Action button (primary/ghost)
  actionBtn: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 9,
    width: '100%',
    padding: '14px',
    borderRadius: 12,
    cursor: 'pointer',
    transition: 'opacity 0.2s',
    flexShrink: 0,
  },

  dangerBtn: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 9,
    width: '100%',
    padding: '13px',
    background: 'var(--accent-danger)',
    border: 'none',
    borderRadius: 12,
    cursor: 'pointer',
    flexShrink: 0,
  },

  // Error banner
  errorRow: {
    display: 'flex',
    alignItems: 'center',
    gap: 8,
    background: 'rgba(233,69,96,0.1)',
    border: '1px solid rgba(233,69,96,0.25)',
    borderRadius: 10,
    padding: '8px 12px',
    marginBottom: 4,
    flexShrink: 0,
  },
  errorText: {
    flex: 1,
    fontSize: 13,
    color: 'var(--text-primary)',
  },
  iconBtn: {
    background: 'none', border: 'none',
    padding: 0, cursor: 'pointer',
    display: 'flex', alignItems: 'center',
  },

  spinner: {
    display: 'inline-block',
    width: 18, height: 18,
    border: '2.5px solid rgba(255,255,255,0.3)',
    borderTop: '2.5px solid #fff',
    borderRadius: '50%',
    animation: 'spin 0.8s linear infinite',
  },
};
