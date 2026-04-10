import { useState, useCallback } from 'react';
import {
  MapPin, Navigation, CreditCard, Clock, Car,
  CheckCircle, XCircle, Loader2, Phone, AlertCircle,
  ChevronRight,
} from 'lucide-react';
import * as api from '../api';

const PAYMENT_OPTIONS = [
  { key: 'cash',   label: 'Наличные' },
  { key: 'bank',   label: 'Банковский перевод' },
  { key: 'crypto', label: 'Крипто' },
  { key: 'stars',  label: 'Telegram Stars' },
];

const STATUS_LABELS = {
  pending:     'Ищем водителя...',
  accepted:    'Водитель едет к вам',
  in_progress: 'Вы в пути',
};

// ── Shared UI atoms ────────────────────────────────────────────────────────

function Panel({ children, minHeight = 220 }) {
  return (
    <div style={{ ...s.panel, minHeight }} className="slide-up">
      <div style={s.handle} />
      {children}
    </div>
  );
}

function AddressRow({ icon: Icon, color, label, value, placeholder, onClick }) {
  return (
    <button style={s.addressRow} onClick={onClick}>
      <div style={{ ...s.addressDot, background: color }}>
        <Icon size={12} color="#fff" />
      </div>
      <div style={s.addressText}>
        <span style={s.addressLabel}>{label}</span>
        <span style={value ? s.addressValue : s.addressPlaceholder}>
          {value || placeholder}
        </span>
      </div>
      <ChevronRight size={16} color="var(--text-secondary)" />
    </button>
  );
}

function Btn({ label, onClick, variant = 'primary', loading = false, disabled = false }) {
  const bg = variant === 'danger' ? 'var(--accent-danger)'
           : variant === 'ghost'  ? 'transparent'
           : 'var(--accent)';
  const border = variant === 'ghost' ? '1px solid var(--border)' : 'none';
  return (
    <button
      style={{ ...s.btn, background: bg, border, opacity: disabled || loading ? 0.6 : 1 }}
      onClick={onClick}
      disabled={disabled || loading}
    >
      {loading
        ? <Loader2 size={18} className="spin" color="#fff" />
        : <span style={s.btnLabel}>{label}</span>
      }
    </button>
  );
}

// ── Address search (type to geocode) ──────────────────────────────────────

function AddressSearch({ point, cityName, onSelect, onCancel }) {
  const [query, setQuery]     = useState('');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);

  const search = useCallback(async (q) => {
    setQuery(q);
    if (q.trim().length < 3) { setResults([]); return; }
    setLoading(true);
    try {
      const data = await api.geocodeAddress(q, cityName);
      setResults((Array.isArray(data) ? data : []).filter(r => r.name && r.name.trim()));
    } catch {
      setResults([]);
    } finally {
      setLoading(false);
    }
  }, [cityName]);

  return (
    <div style={s.searchContainer} className="slide-up">
      <div style={s.searchHeader}>
        <span style={s.searchTitle}>
          {point === 'a' ? 'Место подачи' : 'Место назначения'}
        </span>
        <button style={s.cancelLink} onClick={onCancel}>Отмена</button>
      </div>

      <div style={s.inputRow}>
        {point === 'a'
          ? <MapPin size={18} color="var(--accent)" />
          : <Navigation size={18} color="var(--accent-danger)" />
        }
        <input
          autoFocus
          style={s.input}
          placeholder="Введите адрес..."
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        {loading && <Loader2 size={16} color="var(--text-secondary)" className="spin" />}
      </div>

      <div style={s.resultsList}>
        {results.map((r, i) => (
          <button key={i} style={s.resultItem} onClick={() => onSelect(r)}>
            <MapPin size={14} color="var(--text-secondary)" style={{ flexShrink: 0 }} />
            <span style={s.resultText}>{r.name}</span>
          </button>
        ))}
        {results.length === 0 && query.length >= 3 && !loading && (
          <p style={s.noResults}>Адрес не найден</p>
        )}
        <p style={s.hintText}>Или нажмите на карту, чтобы отметить точку</p>
      </div>
    </div>
  );
}

// ── Main export ────────────────────────────────────────────────────────────

/**
 * Props:
 *   screen         string  — current flow phase
 *   setScreen      fn
 *   pointA/B       { lat, lon, name } | null
 *   setPointA/B    fn
 *   payment        string
 *   setPayment     fn
 *   fare           { price, distance_km, duration_min, is_surge } | null
 *   activeOrder    order row | null
 *   onConfirm      async fn  — place order
 *   onCancel       async fn  — cancel active order
 *   error          string | null
 *   setError       fn
 *   userId         number
 *   cityName       string | null
 */
export default function OrderPanel({
  screen, setScreen,
  pointA, setPointA,
  pointB, setPointB,
  payment, setPayment,
  fare,
  activeOrder, onConfirm, onCancel,
  error, setError,
  userId, cityName,
}) {
  const [busy, setBusy] = useState(false);

  const doConfirm = async () => {
    setBusy(true);
    setError(null);
    try { await onConfirm(); }
    catch { setError('Не удалось создать заказ'); }
    finally { setBusy(false); }
  };

  const doCancel = async () => {
    setBusy(true);
    try { await onCancel(); }
    catch { setError('Не удалось отменить заказ'); }
    finally { setBusy(false); }
  };

  // ── Address search screens ────────────────────────────────────────────

  if (screen === 'entering_a') {
    return (
      <AddressSearch
        point="a"
        cityName={cityName}
        onSelect={(r) => {
          setPointA(r);
          setScreen('entering_b');
        }}
        onCancel={() => setScreen('idle')}
      />
    );
  }

  if (screen === 'entering_b') {
    return (
      <AddressSearch
        point="b"
        cityName={cityName}
        onSelect={(r) => {
          setPointB(r);
          setScreen('confirming');
        }}
        onCancel={() => setScreen('entering_a')}
      />
    );
  }

  // ── Idle: start order ─────────────────────────────────────────────────

  if (screen === 'idle') {
    return (
      <Panel>
        <h3 style={s.panelTitle}>Заказать поездку</h3>

        {error && <ErrorBanner msg={error} onDismiss={() => setError(null)} />}

        <AddressRow
          icon={MapPin} color="var(--accent)" label="Откуда"
          value={pointA?.name} placeholder="Выбрать место подачи"
          onClick={() => setScreen('entering_a')}
        />
        <div style={s.divider} />
        <AddressRow
          icon={Navigation} color="var(--accent-danger)" label="Куда"
          value={pointB?.name} placeholder="Выбрать место назначения"
          onClick={() => pointA ? setScreen('entering_b') : setScreen('entering_a')}
        />

        <div style={{ marginTop: 20 }}>
          <Btn
            label="Продолжить"
            onClick={() => {
              if (!pointA) { setScreen('entering_a'); return; }
              if (!pointB) { setScreen('entering_b'); return; }
              setScreen('confirming');
            }}
          />
        </div>
      </Panel>
    );
  }

  // ── Confirming order ──────────────────────────────────────────────────

  if (screen === 'confirming') {
    return (
      <Panel minHeight={320}>
        <h3 style={s.panelTitle}>Подтверждение</h3>

        {error && <ErrorBanner msg={error} onDismiss={() => setError(null)} />}

        <div style={s.summaryCard}>
          <SummaryRow icon={<MapPin size={14} color="var(--accent)" />}   label={pointA?.name} />
          <div style={s.routeLine} />
          <SummaryRow icon={<Navigation size={14} color="var(--accent-danger)" />} label={pointB?.name} />
        </div>

        {fare && (
          <div style={s.fareRow}>
            <span style={s.fareLabel}>
              {fare.distance_km} км · ~{Math.round(fare.duration_min)} мин
              {fare.is_surge && <span style={s.surgeTag}> повышенный спрос</span>}
            </span>
            <span style={s.farePrice}>{fare.price} ₽</span>
          </div>
        )}

        <div style={s.paymentGrid}>
          {PAYMENT_OPTIONS.map((p) => (
            <button
              key={p.key}
              style={{ ...s.paymentBtn, ...(payment === p.key ? s.paymentBtnActive : {}) }}
              onClick={() => setPayment(p.key)}
            >
              <CreditCard size={14} color={payment === p.key ? '#fff' : 'var(--text-secondary)'} />
              <span style={{ fontSize: 12, marginLeft: 6, color: payment === p.key ? '#fff' : 'var(--text-secondary)' }}>
                {p.label}
              </span>
            </button>
          ))}
        </div>

        <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
          <Btn label="Назад"     variant="ghost"  onClick={() => setScreen('idle')} />
          <Btn label="Заказать"  loading={busy}   onClick={doConfirm} />
        </div>
      </Panel>
    );
  }

  // ── Waiting for driver ────────────────────────────────────────────────

  if (screen === 'waiting') {
    return (
      <Panel>
        <div style={s.statusRow}>
          <Clock size={20} color="var(--accent)" className="pulse" />
          <div>
            <p style={s.statusTitle}>
              {STATUS_LABELS[activeOrder?.status] ?? 'Ищем водителя...'}
            </p>
            <p style={s.statusSub}>Заказ #{activeOrder?.id}</p>
          </div>
        </div>

        <div style={s.summaryCard}>
          <SummaryRow icon={<MapPin size={14} color="var(--accent)" />}            label={activeOrder?.point_a} />
          <div style={s.routeLine} />
          <SummaryRow icon={<Navigation size={14} color="var(--accent-danger)" />} label={activeOrder?.point_b} />
        </div>

        <Btn label="Отменить заказ" variant="danger" loading={busy} onClick={doCancel} />
      </Panel>
    );
  }

  // ── Ride in progress ──────────────────────────────────────────────────

  if (screen === 'in_progress') {
    const driver = activeOrder;
    return (
      <Panel>
        <div style={s.statusRow}>
          <Car size={20} color="#22c55e" />
          <div>
            <p style={s.statusTitle}>Вы в пути</p>
            <p style={s.statusSub}>Заказ #{driver?.id}</p>
          </div>
        </div>

        {driver?.driver_name && (
          <div style={s.driverCard}>
            <div style={s.driverAvatar}>
              <Car size={22} color="var(--accent)" />
            </div>
            <div>
              <p style={s.driverName}>{driver.driver_name}</p>
              <p style={s.driverCar}>{driver.car_brand} · {driver.car_number}</p>
              {driver.driver_phone && (
                <a href={`tel:${driver.driver_phone}`} style={s.phoneLink}>
                  <Phone size={12} color="var(--accent)" />
                  <span>{driver.driver_phone}</span>
                </a>
              )}
            </div>
          </div>
        )}

        <Btn label="Я прибыл домой" variant="ghost" loading={busy} onClick={doCancel} />
      </Panel>
    );
  }

  return null;
}

// ── Small helper components ────────────────────────────────────────────────

function SummaryRow({ icon, label }) {
  return (
    <div style={s.summaryRow}>
      {icon}
      <span style={s.summaryLabel}>{label || '—'}</span>
    </div>
  );
}

function ErrorBanner({ msg, onDismiss }) {
  return (
    <div style={s.errorBanner}>
      <AlertCircle size={15} color="var(--accent-danger)" />
      <span style={s.errorText}>{msg}</span>
      <button style={s.errorClose} onClick={onDismiss}>
        <XCircle size={15} color="var(--text-secondary)" />
      </button>
    </div>
  );
}

// ── Styles ─────────────────────────────────────────────────────────────────

const s = {
  panel: {
    position: 'absolute',
    bottom: 0, left: 0, right: 0,
    background: 'var(--bg-surface)',
    borderTop: '1px solid var(--border)',
    borderRadius: '24px 24px 0 0',
    padding: '12px 20px 32px',
    zIndex: 1000,
  },
  handle: {
    width: 36, height: 4,
    background: 'var(--border)',
    borderRadius: 2,
    margin: '0 auto 16px',
  },
  panelTitle: {
    fontSize: 17, fontWeight: 700,
    color: 'var(--text-primary)',
    marginBottom: 16,
  },

  addressRow: {
    display: 'flex', alignItems: 'center', gap: 12,
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 14,
    padding: '12px 14px',
    width: '100%',
    cursor: 'pointer',
  },
  addressDot: {
    width: 28, height: 28,
    borderRadius: '50%',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    flexShrink: 0,
  },
  addressText: {
    flex: 1, display: 'flex', flexDirection: 'column',
    alignItems: 'flex-start', gap: 2,
  },
  addressLabel:       { fontSize: 11, color: 'var(--text-secondary)', textTransform: 'uppercase', letterSpacing: '0.05em' },
  addressValue:       { fontSize: 14, color: 'var(--text-primary)', fontWeight: 500, textAlign: 'left' },
  addressPlaceholder: { fontSize: 14, color: 'var(--text-secondary)', textAlign: 'left' },

  divider: { height: 6 },

  btn: {
    width: '100%', height: 50,
    borderRadius: 14,
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    cursor: 'pointer',
    transition: 'opacity 0.15s',
  },
  btnLabel: { fontSize: 15, fontWeight: 600, color: '#fff' },

  summaryCard: {
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 14,
    padding: '12px 14px',
    marginBottom: 12,
  },
  summaryRow: {
    display: 'flex', alignItems: 'center', gap: 10,
  },
  summaryLabel: { fontSize: 14, color: 'var(--text-primary)', flex: 1 },
  routeLine: {
    width: 1, height: 10, background: 'var(--border)',
    margin: '4px 6px',
  },

  fareRow: {
    display: 'flex', alignItems: 'center', justifyContent: 'space-between',
    marginBottom: 14,
  },
  fareLabel: { fontSize: 13, color: 'var(--text-secondary)' },
  farePrice: { fontSize: 20, fontWeight: 700, color: 'var(--text-primary)' },
  surgeTag:  { fontSize: 11, color: 'var(--accent-danger)', marginLeft: 4 },

  paymentGrid: {
    display: 'grid', gridTemplateColumns: '1fr 1fr',
    gap: 8, marginBottom: 4,
  },
  paymentBtn: {
    display: 'flex', alignItems: 'center',
    padding: '10px 12px',
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 12,
    cursor: 'pointer',
    transition: 'all 0.15s',
  },
  paymentBtnActive: {
    background: 'var(--accent)',
    borderColor: 'var(--accent)',
  },

  statusRow: {
    display: 'flex', alignItems: 'center', gap: 12,
    marginBottom: 16,
  },
  statusTitle: { fontSize: 16, fontWeight: 600, color: 'var(--text-primary)' },
  statusSub:   { fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 },

  driverCard: {
    display: 'flex', alignItems: 'center', gap: 14,
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 14,
    padding: '14px',
    marginBottom: 14,
  },
  driverAvatar: {
    width: 48, height: 48, borderRadius: '50%',
    background: 'var(--bg-surface)',
    border: '1px solid var(--border)',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    flexShrink: 0,
  },
  driverName: { fontSize: 15, fontWeight: 600, color: 'var(--text-primary)' },
  driverCar:  { fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 },
  phoneLink: {
    display: 'inline-flex', alignItems: 'center', gap: 4,
    marginTop: 4, textDecoration: 'none',
    fontSize: 13, color: 'var(--accent)',
  },

  errorBanner: {
    display: 'flex', alignItems: 'center', gap: 8,
    background: 'rgba(233,69,96,0.1)',
    border: '1px solid rgba(233,69,96,0.3)',
    borderRadius: 10, padding: '10px 12px',
    marginBottom: 12,
  },
  errorText:  { flex: 1, fontSize: 13, color: 'var(--text-primary)' },
  errorClose: { background: 'none', border: 'none', cursor: 'pointer', padding: 0 },

  searchContainer: {
    position: 'absolute', bottom: 0, left: 0, right: 0,
    background: 'var(--bg-surface)',
    borderTop: '1px solid var(--border)',
    borderRadius: '24px 24px 0 0',
    padding: '20px 20px 32px',
    zIndex: 1000,
    maxHeight: '70vh', overflow: 'hidden',
    display: 'flex', flexDirection: 'column',
  },
  searchHeader: {
    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
    marginBottom: 14,
  },
  searchTitle:  { fontSize: 17, fontWeight: 700, color: 'var(--text-primary)' },
  cancelLink:   { fontSize: 14, color: 'var(--accent)', background: 'none', border: 'none', cursor: 'pointer' },

  inputRow: {
    display: 'flex', alignItems: 'center', gap: 10,
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 14,
    padding: '10px 14px',
    marginBottom: 12,
  },
  input: {
    flex: 1, background: 'none', border: 'none',
    color: 'var(--text-primary)', fontSize: 15,
  },

  resultsList:   { flex: 1, overflowY: 'auto' },
  resultItem: {
    display: 'flex', alignItems: 'flex-start', gap: 10,
    padding: '12px 0',
    border: 'none',
    borderBottom: '1px solid var(--border)',
    background: 'none',
    width: '100%', cursor: 'pointer',
    textAlign: 'left',
  },
  resultText:  { fontSize: 14, color: 'var(--text-primary)', lineHeight: 1.4 },
  noResults:   { fontSize: 14, color: 'var(--text-secondary)', padding: '12px 0' },
  hintText:    { fontSize: 12, color: 'var(--text-secondary)', marginTop: 12 },
};
