import { useEffect, useRef, useState } from 'react';
import {
  MapContainer, TileLayer, Marker,
  Polyline, useMapEvents, useMap,
} from 'react-leaflet';
import L from 'leaflet';
import { t } from '../i18n';
import mapboxgl from 'mapbox-gl';
import MapboxLanguage from '@mapbox/mapbox-gl-language';
import 'mapbox-gl/dist/mapbox-gl.css';

const MAPBOX_TOKEN = import.meta.env.VITE_MAPBOX_TOKEN;
if (!MAPBOX_TOKEN) {
  console.warn('Mapbox token not set, using CartoDB tiles');
}

// ── Mapbox language mapping ───────────────────────────────────────────────────
// Supported by @mapbox/mapbox-gl-language: ar de en es fr it ja ko pt ru zh zh-Hans
const MB_LANGS = new Set(['ar', 'de', 'en', 'es', 'fr', 'it', 'ja', 'ko', 'pt', 'ru', 'zh', 'zh-Hans']);
function toMbLang(lang) {
  if (!lang) return 'en';
  if (MB_LANGS.has(lang)) return lang;
  if (lang === 'uk' || lang === 'be') return 'ru';
  if (lang === 'zh') return 'zh-Hans';
  return 'en';
}

// ── SVG icons ────────────────────────────────────────────────────────────────

const SVG_PIN = (color) => `
  <svg xmlns="http://www.w3.org/2000/svg" width="28" height="36" viewBox="0 0 28 36">
    <path d="M14 1C8.477 1 4 5.477 4 11c0 7.18 10 24 10 24S24 18.18 24 11C24 5.477 19.523 1 14 1z"
          fill="${color}" stroke="#fff" stroke-width="1.5"/>
    <circle cx="14" cy="11" r="4" fill="#fff" fill-opacity="0.95"/>
  </svg>`;

const SVG_FLAG = `
  <svg xmlns="http://www.w3.org/2000/svg" width="24" height="34" viewBox="0 0 24 34">
    <line x1="4" y1="2" x2="4" y2="32"
          stroke="#fff" stroke-width="2.5" stroke-linecap="round"/>
    <path d="M4 3 L22 8 L16 16 L4 16 Z"
          fill="#FF3B30" stroke="#fff" stroke-width="1" stroke-linejoin="round"/>
  </svg>`;

const SVG_CAR = `
  <svg xmlns="http://www.w3.org/2000/svg" width="38" height="26" viewBox="0 0 38 26">
    <rect x="2" y="11" width="34" height="13" rx="3"
          fill="#34C759" stroke="#fff" stroke-width="1.5"/>
    <path d="M8 11 L12 4 L26 4 L30 11"
          fill="#34C759" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/>
    <rect x="12" y="5" width="6" height="5" rx="1" fill="rgba(255,255,255,0.35)"/>
    <rect x="20" y="5" width="6" height="5" rx="1" fill="rgba(255,255,255,0.35)"/>
    <circle cx="9"  cy="24" r="2.5" fill="#fff"/>
    <circle cx="29" cy="24" r="2.5" fill="#fff"/>
  </svg>`;

/** Create a DOM element from an SVG string for use as a mapboxgl.Marker element. */
function svgEl(svgStr, w, h) {
  const div = document.createElement('div');
  div.innerHTML = svgStr.trim();
  div.style.width  = `${w}px`;
  div.style.height = `${h}px`;
  div.style.lineHeight = '0';
  return div;
}

// ── Leaflet icons (CartoDB fallback) ──────────────────────────────────────────

function lfIcon(svg, w, h, ax, ay) {
  return L.divIcon({ html: svg, className: '', iconSize: [w, h], iconAnchor: [ax, ay] });
}

const ICON_A      = lfIcon(SVG_PIN('#4f8ef7'), 28, 36, 14, 36);
const ICON_B      = lfIcon(SVG_FLAG,            24, 34,  4, 32);
const ICON_DRIVER = lfIcon(SVG_CAR,             38, 26, 19, 13);

const ICON_SELF = L.divIcon({
  html: '<div class="driver-dot"><div class="driver-dot-ring"></div></div>',
  className: '', iconSize: [14, 14], iconAnchor: [7, 7],
});
const ICON_PULSE = L.divIcon({
  html: '<div class="search-pulse"><div class="search-ring r1"></div><div class="search-ring r2"></div><div class="search-ring r3"></div></div>',
  className: '', iconSize: [0, 0], iconAnchor: [0, 0],
});

// ── Leaflet helpers ───────────────────────────────────────────────────────────

function ClickCatcher({ selectionMode, onMapClick }) {
  useMapEvents({
    click(e) {
      if (selectionMode && onMapClick) onMapClick({ lat: e.latlng.lat, lon: e.latlng.lng });
    },
  });
  return null;
}

function MapZoomIn({ target }) {
  const map  = useMap();
  const done = useRef(false);
  useEffect(() => {
    if (done.current) return;
    done.current = true;
    map.setView(target, 10, { animate: false });
    setTimeout(() => map.flyTo(target, 14, { duration: 1.5, easeLinearity: 0.2 }), 200);
  }, []); // eslint-disable-line
  return null;
}

function MapController({ center, skipFirst }) {
  const map   = useMap();
  const first = useRef(false);
  useEffect(() => {
    if (!center) return;
    if (!first.current) {
      first.current = true;
      if (!skipFirst) map.setView(center, map.getZoom(), { animate: true });
      return;
    }
    map.flyTo(center, 15, { duration: 1.0, easeLinearity: 0.3 });
  }, [center, map]); // eslint-disable-line
  return null;
}

// ── Mapbox GL implementation ──────────────────────────────────────────────────

const EMPTY_GEOJSON = { type: 'FeatureCollection', features: [] };

function lineGeoJSON(points) {
  // points: [[lat,lon], ...] — convert to GeoJSON [lon,lat]
  return {
    type: 'FeatureCollection',
    features: [{
      type: 'Feature',
      geometry: {
        type: 'LineString',
        coordinates: points.map(([la, lo]) => [lo, la]),
      },
    }],
  };
}

function MapboxView({
  center, pointA, pointB, driverPosition, selfPosition,
  routePoints, pulseCenter, selectionMode, onMapClick,
  lang, initialZoom,
}) {
  const elRef    = useRef(null);
  const mapRef   = useRef(null);
  const mlRef    = useRef(null);       // MapboxLanguage control
  const mA       = useRef(null);
  const mB       = useRef(null);
  const mDrv     = useRef(null);
  const mSelf    = useRef(null);
  const mPulse   = useRef(null);
  const [ready, setReady] = useState(false);

  const safeC = (c) => (Array.isArray(c) && c.length >= 2 ? c : [55.7558, 37.6173]);

  // ── Init ──────────────────────────────────────────────────────────────────
  useEffect(() => {
    if (!elRef.current) return;

    mapboxgl.accessToken = MAPBOX_TOKEN;
    const [lat, lon] = safeC(center);

    const map = new mapboxgl.Map({
      container:        elRef.current,
      style:            'mapbox://styles/mapbox/streets-v12',
      center:           [lon, lat],
      zoom:             initialZoom ? 10 : 14,
      attributionControl: false,
    });
    mapRef.current = map;

    const ml = new MapboxLanguage({ defaultLanguage: toMbLang(lang) });
    map.addControl(ml);
    mlRef.current = ml;

    if (initialZoom) {
      setTimeout(() => map.flyTo({ center: [lon, lat], zoom: 14, duration: 1500, essential: true }), 200);
    }

    map.on('load', () => {
      map.addSource('route', { type: 'geojson', data: EMPTY_GEOJSON });
      map.addLayer({
        id: 'route-line', type: 'line', source: 'route',
        paint: { 'line-color': '#4f8ef7', 'line-width': 3.5, 'line-opacity': 0.8 },
        layout: { 'line-cap': 'round', 'line-join': 'round' },
      });
      // Dashed overlay
      map.addLayer({
        id: 'route-dash', type: 'line', source: 'route',
        paint: { 'line-color': '#fff', 'line-width': 1.5, 'line-opacity': 0.4, 'line-dasharray': [0, 3] },
        layout: { 'line-cap': 'round', 'line-join': 'round' },
      });
      setReady(true);
    });

    return () => {
      [mA, mB, mDrv, mSelf, mPulse].forEach((r) => { if (r.current) { r.current.remove(); r.current = null; } });
      map.remove();
      mapRef.current = null;
    };
  }, []); // eslint-disable-line

  // ── Click ─────────────────────────────────────────────────────────────────
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const handler = (e) => { if (onMapClick) onMapClick({ lat: e.lngLat.lat, lon: e.lngLat.lng }); };
    if (selectionMode) {
      map.on('click', handler);
      map.getCanvas().style.cursor = 'crosshair';
    } else {
      map.getCanvas().style.cursor = '';
    }
    return () => {
      map.off('click', handler);
      if (map.getCanvas()) map.getCanvas().style.cursor = '';
    };
  }, [selectionMode, onMapClick, ready]); // eslint-disable-line

  // ── Language update ───────────────────────────────────────────────────────
  useEffect(() => {
    const map = mapRef.current;
    const ml  = mlRef.current;
    if (!map || !ml) return;
    try {
      ml.setLanguage(toMbLang(lang));
    } catch {
      // Fallback: remove and re-add control
      map.removeControl(ml);
      const newMl = new MapboxLanguage({ defaultLanguage: toMbLang(lang) });
      map.addControl(newMl);
      mlRef.current = newMl;
    }
  }, [lang]); // eslint-disable-line

  // ── Center ────────────────────────────────────────────────────────────────
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !center || !ready) return;
    const [lat, lon] = center;
    map.flyTo({ center: [lon, lat], zoom: 15, duration: 1000, essential: true });
  }, [center]); // eslint-disable-line

  // ── Marker helper ─────────────────────────────────────────────────────────
  function upsertMarker(ref, pos, elFactory, anchor = 'bottom') {
    const map = mapRef.current;
    if (!map) return;
    if (!pos) {
      if (ref.current) { ref.current.remove(); ref.current = null; }
      return;
    }
    const lngLat = [pos.lon, pos.lat];
    if (ref.current) {
      ref.current.setLngLat(lngLat);
    } else {
      ref.current = new mapboxgl.Marker({ element: elFactory(), anchor })
        .setLngLat(lngLat)
        .addTo(map);
    }
  }

  // ── Markers ───────────────────────────────────────────────────────────────
  useEffect(() => {
    upsertMarker(mA, pointA, () => svgEl(SVG_PIN('#4f8ef7'), 28, 36));
  }, [pointA, ready]); // eslint-disable-line

  useEffect(() => {
    upsertMarker(mB, pointB, () => svgEl(SVG_FLAG, 24, 34), 'bottom-left');
  }, [pointB, ready]); // eslint-disable-line

  useEffect(() => {
    upsertMarker(mDrv, driverPosition, () => svgEl(SVG_CAR, 38, 26), 'center');
  }, [driverPosition, ready]); // eslint-disable-line

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (!selfPosition) {
      if (mSelf.current) { mSelf.current.remove(); mSelf.current = null; }
      return;
    }
    const el = document.createElement('div');
    el.innerHTML = '<div class="driver-dot"><div class="driver-dot-ring"></div></div>';
    el.style.cssText = 'width:14px;height:14px';
    const lngLat = [selfPosition.lon, selfPosition.lat];
    if (mSelf.current) mSelf.current.setLngLat(lngLat);
    else mSelf.current = new mapboxgl.Marker({ element: el, anchor: 'center' }).setLngLat(lngLat).addTo(map);
  }, [selfPosition, ready]); // eslint-disable-line

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (!pulseCenter) {
      if (mPulse.current) { mPulse.current.remove(); mPulse.current = null; }
      return;
    }
    const el = document.createElement('div');
    el.innerHTML = '<div class="search-pulse"><div class="search-ring r1"></div><div class="search-ring r2"></div><div class="search-ring r3"></div></div>';
    const lngLat = [pulseCenter.lon, pulseCenter.lat];
    if (mPulse.current) mPulse.current.setLngLat(lngLat);
    else mPulse.current = new mapboxgl.Marker({ element: el, anchor: 'center' }).setLngLat(lngLat).addTo(map);
  }, [pulseCenter, ready]); // eslint-disable-line

  // ── Route ─────────────────────────────────────────────────────────────────
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const pts = routePoints ?? (pointA && pointB
      ? [[pointA.lat, pointA.lon], [pointB.lat, pointB.lon]]
      : null);
    const geojson = pts ? lineGeoJSON(pts) : EMPTY_GEOJSON;
    const src = map.getSource('route');
    if (src) src.setData(geojson);
  }, [routePoints, pointA, pointB, ready]); // eslint-disable-line

  return <div ref={elRef} style={{ width: '100%', height: '100%' }} />;
}

// ── Public component ──────────────────────────────────────────────────────────

/**
 * Props:
 *   center         [lat, lon]
 *   pointA         { lat, lon } | null
 *   pointB         { lat, lon } | null
 *   driverPosition { lat, lon } | null
 *   selfPosition   { lat, lon } | null
 *   routePoints    [[lat,lon],[lat,lon]] | null
 *   pulseCenter    { lat, lon } | null
 *   selectionMode  'a'|'b'|null
 *   onMapClick     ({ lat, lon }) => void
 *   onGeolocate    () => void | null
 *   geoLoading     bool
 *   lang           string — language code (e.g. 'ru', 'en', 'zh')
 *   initialZoom    bool
 */
export default function Map({
  center         = [55.7558, 37.6173],
  pointA         = null,
  pointB         = null,
  driverPosition = null,
  selfPosition   = null,
  routePoints    = null,
  pulseCenter    = null,
  selectionMode  = null,
  onMapClick     = null,
  lang           = 'en',
  initialZoom    = false,
} = {}) {
  const safeCenter = (Array.isArray(center) && center.length >= 2) ? center : [55.7558, 37.6173];

  return (
    <div style={{ position: 'absolute', inset: 0, cursor: selectionMode ? 'crosshair' : 'grab' }}>

      {MAPBOX_TOKEN ? (
        /* ── Mapbox GL — with language support ─────────────────────────────── */
        <MapboxView
          center={safeCenter}
          pointA={pointA}
          pointB={pointB}
          driverPosition={driverPosition}
          selfPosition={selfPosition}
          routePoints={routePoints}
          pulseCenter={pulseCenter}
          selectionMode={selectionMode}
          onMapClick={onMapClick}
          lang={lang}
          initialZoom={initialZoom}
        />
      ) : (
        /* ── CartoDB fallback via react-leaflet ────────────────────────────── */
        <MapContainer
          center={safeCenter}
          zoom={initialZoom ? 10 : 14}
          zoomControl={false}
          style={{ width: '100%', height: '100%' }}
        >
          <TileLayer
            url="https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
            attribution='© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> © <a href="https://carto.com/">CARTO</a>'
          />
          {initialZoom && <MapZoomIn target={safeCenter} />}
          <MapController center={safeCenter} skipFirst={initialZoom} />
          <ClickCatcher selectionMode={selectionMode} onMapClick={onMapClick} />

          {pointA       && <Marker position={[pointA.lat, pointA.lon]}                   icon={ICON_A}      />}
          {pointB       && <Marker position={[pointB.lat, pointB.lon]}                   icon={ICON_B}      />}
          {driverPosition && <Marker position={[driverPosition.lat, driverPosition.lon]} icon={ICON_DRIVER} />}
          {selfPosition && <Marker position={[selfPosition.lat, selfPosition.lon]}       icon={ICON_SELF}   />}
          {pulseCenter  && <Marker position={[pulseCenter.lat, pulseCenter.lon]}         icon={ICON_PULSE}  />}

          {(routePoints ?? (pointA && pointB ? [[pointA.lat, pointA.lon], [pointB.lat, pointB.lon]] : null)) && (
            <Polyline
              positions={routePoints ?? [[pointA.lat, pointA.lon], [pointB.lat, pointB.lon]]}
              pathOptions={{ color: '#4f8ef7', weight: 3.5, opacity: 0.8, dashArray: '8 6' }}
            />
          )}
        </MapContainer>
      )}

      {/* Selection mode hint */}
      {selectionMode && (
        <div style={s.hint}>
          {selectionMode === 'a' ? t('map_hint_a', lang) : t('map_hint_b', lang)}
        </div>
      )}

    </div>
  );
}

const s = {
  hint: {
    position: 'absolute', top: 72, left: '50%',
    transform: 'translateX(-50%)',
    background: 'rgba(255,255,255,0.96)',
    borderRadius: 24, padding: '8px 20px',
    fontSize: 13, fontWeight: 500, color: '#1A1A1A',
    pointerEvents: 'none', whiteSpace: 'nowrap', zIndex: 800,
    boxShadow: '0 2px 12px rgba(0,0,0,0.14)',
  },
};
