import { useState } from 'react';
import {
  Wifi, WifiOff, Car, MapPin, Navigation,
  CheckCircle, XCircle, Clock, CreditCard,
  Loader2, Phone, AlertCircle,
} from 'lucide-react';

const STATUS_COLOR = {
  pending:     'var(--accent)',
  accepted:    '#22c55e',
  in_progress: '#f59e0b',
};

// ── Shared atoms ──────────────────────────────────────────────────────────

function Panel({ children, minHeight = 240 }) {
  return (
    <div style={{ ...s.panel, minHeight }} className="slide-up">
      <div style={s.handle} />
      {children}
    </div>
  );
}

function Btn({ label, onClick, variant = 'primary', loading = false, disabled = false, icon: Icon }) {
  const bg = variant === 'danger'   ? 'var(--accent-danger)'
           : variant === 'success'  ? '#22c55e'
           : variant === 'ghost'    ? 'transparent'
           : 'var(--accent)';
  const border = variant === 'ghost' ? '1px solid var(--border)' : 'none';
  return (
    <button
      style={{ ...s.btn, background: bg, border, opacity: disabled || loading ? 0.6 : 1 }}
      onClick={onClick}
      disabled={disabled || loading}
    >
      {loading ? (
        <Loader2 size={18} className="spin" color="#fff" />
      ) : (
        <>
          {Icon && <Icon size={16} color="#fff" style={{ marginRight: 8 }} />}
          <span style={s.btnLabel}>{label}</span>
        </>
      )}
    </button>
  );
}

function RouteCard({ pointA, pointB, scheduled }) {
  return (
    <div style={s.routeCard}>
      <div style={s.routeRow}>
        <MapPin size={14} color="var(--accent)" style={{ flexShrink: 0 }} />
        <span style={s.routeText}>{pointA || '—'}</span>
      </div>
      <div style={s.routeDivider} />
      <div style={s.routeRow}>
        <Navigation size={14} color="var(--accent-danger)" style={{ flexShrink: 0 }} />
        <span style={s.routeText}>{pointB || '—'}</span>
      </div>
      {scheduled && (
        <div style={{ ...s.routeRow, marginTop: 8 }}>
          <Clock size={13} color="var(--text-secondary)" style={{ flexShrink: 0 }} />
          <span style={{ ...s.routeText, color: 'var(--text-secondary)', fontSize: 13 }}>{scheduled}</span>
        </div>
      )}
    </div>
  );
}

// ── Main export ────────────────────────────────────────────────────────────

/**
 * Props:
 *   screen        'loading' | 'offline' | 'online' | 'incoming' | 'active'
 *   isOnline      bool
 *   onToggleOnline async fn
 *   incomingOrder order | null  — order waiting for accept/reject
 *   activeOrder   order | null  — currently active ride
 *   onAccept      async fn(orderId)
 *   onReject      async fn(orderId)
 *   onComplete    async fn(orderId)
 *   driverInfo    { car_brand, car_number }
 */
export default function DriverPanel({
  screen,
  isOnline,
  onToggleOnline,
  incomingOrder,
  activeOrder,
  onAccept,
  onReject,
  onComplete,
  driverInfo,
}) {
  const [busy, setBusy] = useState(false);

  const wrap = (fn) => async (...args) => {
    setBusy(true);
    try { await fn(...args); }
    finally { setBusy(false); }
  };

  // ── Loading ──────────────────────────────────────────────────────────

  if (screen === 'loading') {
    return (
      <Panel>
        <div style={s.centered}>
          <Loader2 size={32} color="var(--accent)" className="spin" />
        </div>
      </Panel>
    );
  }

  // ── Offline / Online idle ────────────────────────────────────────────

  if (screen === 'offline' || screen === 'online') {
    return (
      <Panel>
        {/* Driver identity */}
        {driverInfo && (
          <div style={s.driverHeader}>
            <div style={s.driverAvatar}>
              <Car size={22} color="var(--accent)" />
            </div>
            <div>
              <p style={s.driverName}>{driverInfo.full_name || 'Водитель'}</p>
              <p style={s.driverCar}>{driverInfo.car_brand} · {driverInfo.car_number}</p>
            </div>
          </div>
        )}

        {/* Online toggle */}
        <button
          style={{ ...s.onlineToggle, background: isOnline ? 'rgba(34,197,94,0.12)' : 'var(--bg-card)', borderColor: isOnline ? '#22c55e' : 'var(--border)' }}
          onClick={wrap(onToggleOnline)}
          disabled={busy}
        >
          {isOnline
            ? <Wifi    size={20} color="#22c55e" />
            : <WifiOff size={20} color="var(--text-secondary)" />
          }
          <div style={{ flex: 1 }}>
            <p style={{ fontSize: 15, fontWeight: 600, color: isOnline ? '#22c55e' : 'var(--text-primary)' }}>
              {isOnline ? 'Вы на линии' : 'Вы не на линии'}
            </p>
            <p style={s.toggleSub}>
              {isOnline ? 'Ожидаем заказы...' : 'Нажмите, чтобы выйти на линию'}
            </p>
          </div>
          {busy && <Loader2 size={16} color="var(--text-secondary)" className="spin" />}
        </button>
      </Panel>
    );
  }

  // ── Incoming order ───────────────────────────────────────────────────

  if (screen === 'incoming' && incomingOrder) {
    const order = incomingOrder;
    const priceText = order.price ? `${order.price} ₽` : 'Цена договорная';
    const payLabel  = { cash: 'Наличные', bank: 'Перевод', crypto: 'Крипто', stars: 'Stars' }[order.payment_method] ?? order.payment_method;

    return (
      <Panel minHeight={360}>
        <div style={s.incomingHeader}>
          <AlertCircle size={18} color="var(--accent)" />
          <span style={s.incomingTitle}>Новый заказ #{order.id}</span>
        </div>

        <RouteCard
          pointA={order.city_from ? `${order.city_from}, ${order.point_a}` : order.point_a}
          pointB={order.city_to   ? `${order.city_to}, ${order.point_b}`   : order.point_b}
          scheduled={order.scheduled_at ? formatDate(order.scheduled_at) : null}
        />

        <div style={s.orderMeta}>
          <MetaChip icon={<CreditCard size={13} color="var(--text-secondary)" />} label={payLabel} />
          <MetaChip icon={<Clock      size={13} color="var(--text-secondary)" />} label={priceText} accent />
        </div>

        {order.order_type === 'intercity' && (
          <div style={s.intercityBadge}>
            <Navigation size={13} color="var(--accent)" />
            <span style={s.intercityLabel}>Межгород</span>
          </div>
        )}

        <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
          <Btn label="Отказать" variant="ghost"   loading={busy} onClick={wrap(() => onReject(order.id))} />
          <Btn label="Принять"  variant="success"  loading={busy} onClick={wrap(() => onAccept(order.id))}
               icon={CheckCircle} />
        </div>
      </Panel>
    );
  }

  // ── Active ride ──────────────────────────────────────────────────────

  if (screen === 'active' && activeOrder) {
    const order = activeOrder;
    const statusColor = STATUS_COLOR[order.status] ?? 'var(--text-secondary)';
    const statusLabel = { accepted: 'Едем к клиенту', in_progress: 'Поездка началась' }[order.status] ?? order.status;

    return (
      <Panel>
        <div style={s.statusRow}>
          <div style={{ width: 10, height: 10, borderRadius: '50%', background: statusColor }} className={order.status === 'accepted' ? 'pulse' : ''} />
          <span style={{ ...s.statusText, color: statusColor }}>{statusLabel}</span>
          <span style={s.orderId}>#{order.id}</span>
        </div>

        {order.client_phone && (
          <a href={`tel:${order.client_phone}`} style={s.clientPhone}>
            <Phone size={14} color="var(--accent)" />
            <span>{order.client_name || 'Клиент'} · {order.client_phone}</span>
          </a>
        )}

        <RouteCard
          pointA={order.point_a}
          pointB={order.point_b}
          scheduled={order.scheduled_at ? formatDate(order.scheduled_at) : null}
        />

        {order.price && (
          <p style={s.priceText}>{order.price} ₽ · {({ cash: 'Наличные', bank: 'Перевод', crypto: 'Крипто', stars: 'Stars' }[order.payment_method] ?? order.payment_method)}</p>
        )}

        <Btn
          label="Завершить поездку"
          variant="success"
          icon={CheckCircle}
          loading={busy}
          onClick={wrap(() => onComplete(order.id))}
        />
      </Panel>
    );
  }

  return null;
}

// ── Helpers ────────────────────────────────────────────────────────────────

function MetaChip({ icon, label, accent = false }) {
  return (
    <div style={{ ...s.metaChip, ...(accent ? s.metaChipAccent : {}) }}>
      {icon}
      <span style={{ fontSize: 13, color: accent ? 'var(--text-primary)' : 'var(--text-secondary)', marginLeft: 5 }}>
        {label}
      </span>
    </div>
  );
}

function formatDate(isoStr) {
  try {
    const d = new Date(isoStr);
    return d.toLocaleString('ru', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
  } catch {
    return isoStr;
  }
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
    background: 'var(--border)', borderRadius: 2,
    margin: '0 auto 16px',
  },
  centered: {
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    padding: '32px 0',
  },

  driverHeader: {
    display: 'flex', alignItems: 'center', gap: 12,
    marginBottom: 16,
  },
  driverAvatar: {
    width: 48, height: 48, borderRadius: '50%',
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    flexShrink: 0,
  },
  driverName: { fontSize: 15, fontWeight: 600, color: 'var(--text-primary)' },
  driverCar:  { fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 },

  onlineToggle: {
    display: 'flex', alignItems: 'center', gap: 14,
    width: '100%', padding: '14px 16px',
    borderRadius: 16,
    border: '1px solid',
    cursor: 'pointer',
    transition: 'all 0.2s',
    textAlign: 'left',
  },
  toggleSub: { fontSize: 13, color: 'var(--text-secondary)', marginTop: 2 },

  incomingHeader: {
    display: 'flex', alignItems: 'center', gap: 8,
    marginBottom: 14,
  },
  incomingTitle: { fontSize: 17, fontWeight: 700, color: 'var(--text-primary)' },

  routeCard: {
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 14,
    padding: '12px 14px',
    marginBottom: 12,
  },
  routeRow: { display: 'flex', alignItems: 'flex-start', gap: 10 },
  routeText: { fontSize: 14, color: 'var(--text-primary)', lineHeight: 1.4, flex: 1 },
  routeDivider: {
    width: 1, height: 8, background: 'var(--border)',
    margin: '4px 6px',
  },

  orderMeta: {
    display: 'flex', gap: 8, flexWrap: 'wrap',
    marginBottom: 8,
  },
  metaChip: {
    display: 'flex', alignItems: 'center',
    background: 'var(--bg-card)',
    border: '1px solid var(--border)',
    borderRadius: 20, padding: '5px 10px',
  },
  metaChipAccent: {
    background: 'rgba(79,142,247,0.12)',
    borderColor: 'rgba(79,142,247,0.3)',
  },

  intercityBadge: {
    display: 'inline-flex', alignItems: 'center', gap: 5,
    background: 'rgba(79,142,247,0.12)',
    border: '1px solid rgba(79,142,247,0.3)',
    borderRadius: 20, padding: '4px 10px',
    marginBottom: 8,
  },
  intercityLabel: { fontSize: 12, fontWeight: 600, color: 'var(--accent)' },

  statusRow: {
    display: 'flex', alignItems: 'center', gap: 8,
    marginBottom: 12,
  },
  statusText: { fontSize: 15, fontWeight: 600, flex: 1 },
  orderId:    { fontSize: 13, color: 'var(--text-secondary)' },

  clientPhone: {
    display: 'inline-flex', alignItems: 'center', gap: 6,
    fontSize: 14, color: 'var(--accent)', textDecoration: 'none',
    marginBottom: 12,
  },
  priceText: {
    fontSize: 20, fontWeight: 700, color: 'var(--text-primary)',
    marginBottom: 14,
  },

  btn: {
    flex: 1, height: 50,
    borderRadius: 14,
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    cursor: 'pointer', transition: 'opacity 0.15s',
  },
  btnLabel: { fontSize: 15, fontWeight: 600, color: '#fff' },
};
