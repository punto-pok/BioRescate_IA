// HU-13: mapa dinámico con perímetro y zonas críticas, con capas que se pueden ocultar.
import { useCallback, useEffect, useState } from 'react';
import { CircleMarker, GeoJSON, MapContainer, Popup, TileLayer } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { api, formatDateTime, timeAgo } from '../api.js';
import { useAuth } from '../auth.jsx';
import { Chip, Note, PageHead, RISK_COLOR, SEVERITY_COLOR } from '../components/ui.jsx';
import './map.css';

const LAYERS = [
  { id: 'zones', label: 'Zonas por nivel de riesgo' },
  { id: 'perimeters', label: 'Perímetro estimado del fuego' },
  { id: 'alerts', label: 'Alertas activas' },
  { id: 'incidents', label: 'Incidentes en curso' },
  { id: 'sensors', label: 'Sensores', staffOnly: true },
];
const REFRESH_MS = 10000;
// Leaflet pinta en SVG/canvas: necesita los colores en hexadecimal.
const SEVERITY_HEX = { Baja: '#5f8f5a', Media: '#d6a21e', Alta: '#e0702a', Crítica: '#b3261e' };

const toLatLng = (f) => [f.geometry.coordinates[1], f.geometry.coordinates[0]];

export default function MapPage() {
  const { user } = useAuth();
  const isCitizen = user.role === 'Ciudadano';
  const available = LAYERS.filter((l) => !(l.staffOnly && isCitizen));
  const [active, setActive] = useState(() => available.map((l) => l.id));
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    if (active.length === 0) {
      setData({ features: [], generatedAt: new Date().toISOString() });
      return;
    }
    api(`/map/overview?layers=${active.join(',')}`, { background: true })
      .then((d) => {
        setData(d);
        setError('');
      })
      .catch((e) => setError(e.message));
  }, [active]);

  useEffect(() => {
    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => clearInterval(timer);
  }, [load]);

  const toggle = (id) => setActive((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]));
  const byLayer = (layer) => (data?.features || []).filter((f) => f.properties.layer === layer);
  const polygons = (layer) => ({ type: 'FeatureCollection', features: byLayer(layer) });

  return (
    <>
      <PageHead
        title="Mapa del páramo"
        description="Zonas, alertas, incidentes y el perímetro estimado del fuego. Se actualiza cada 10 segundos."
      />
      <Note kind="error">{error}</Note>
      <div className="map-layout">
        <aside className="map-side panel">
          <h2>Capas</h2>
          {available.map((l) => (
            <label key={l.id} className="layer-toggle">
              <input type="checkbox" checked={active.includes(l.id)} onChange={() => toggle(l.id)} />
              {l.label}
            </label>
          ))}
          <h3 className="map-side-title">Nivel de riesgo</h3>
          <ul className="map-legend">
            {['Bajo', 'Moderado', 'Alto', 'Extremo'].map((lvl) => (
              <li key={lvl}><span style={{ background: RISK_COLOR[lvl] }} />{lvl}</li>
            ))}
          </ul>
          <p className="muted map-updated">Actualizado {data ? timeAgo(data.generatedAt) : '…'}</p>
        </aside>

        <div className="map-frame">
          <MapContainer center={[4.88, -75.37]} zoom={10} scrollWheelZoom className="map">
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {active.includes('zones') && (
              <GeoJSON
                key={`z-${data?.generatedAt}`}
                data={polygons('zones')}
                style={(f) => ({ color: RISK_COLOR[f.properties.riskLevel], weight: 2, fillOpacity: 0.18 })}
                onEachFeature={(f, layer) =>
                  layer.bindPopup(`<b>${f.properties.zoneName}</b><br>Riesgo ${f.properties.riskLevel}` +
                    (f.properties.riskScore !== null ? ` (${f.properties.riskScore}/100)` : ''))
                }
              />
            )}
            {active.includes('perimeters') && (
              <GeoJSON
                key={`p-${data?.generatedAt}`}
                data={polygons('perimeters')}
                style={() => ({ color: '#b3261e', weight: 2, dashArray: '6 4', fillColor: '#e0702a', fillOpacity: 0.35 })}
                onEachFeature={(f, layer) =>
                  layer.bindPopup(`<b>${f.properties.code}</b> · perímetro estimado<br>Radio ${f.properties.radiusKm} km`)
                }
              />
            )}
            {byLayer('sensors').map((f) => (
              <CircleMarker key={f.id} center={toLatLng(f)} radius={7}
                pathOptions={{ color: '#1f3b33', weight: 2, fillColor: f.properties.delayed ? '#9aa7a1' : '#8fa88a', fillOpacity: 1 }}>
                <Popup>
                  <b>{f.properties.code}</b> · {f.properties.name}<br />
                  {f.properties.lastReading ? (
                    <>
                      {f.properties.lastReading.temperatureC}°C · {f.properties.lastReading.humidityPct}% · humo{' '}
                      {f.properties.lastReading.smokePpm} ppm<br />
                      Última lectura {timeAgo(f.properties.lastReading.recordedAt)}
                    </>
                  ) : 'Sin lecturas recientes'}
                  {f.properties.delayed && <><br /><b>Con retraso:</b> no reporta a tiempo.</>}
                </Popup>
              </CircleMarker>
            ))}
            {byLayer('alerts').map((f) => (
              <CircleMarker key={f.id} center={toLatLng(f)} radius={f.properties.status === 'Pendiente' ? 11 : 8}
                pathOptions={{ color: '#fff', weight: 2, fillColor: SEVERITY_HEX[f.properties.severity], fillOpacity: 0.95 }}>
                <Popup>
                  <b>{f.properties.code}</b> · {f.properties.source}<br />
                  {f.properties.zoneName}<br />
                  Severidad {f.properties.severity} · {f.properties.status}<br />
                  {formatDateTime(f.properties.detectedAt)}
                </Popup>
              </CircleMarker>
            ))}
            {byLayer('incidents').map((f) => (
              <CircleMarker key={f.id} center={toLatLng(f)} radius={6}
                pathOptions={{ color: '#b3261e', weight: 3, fillColor: '#fff', fillOpacity: 1 }}>
                <Popup><b>{f.properties.code}</b><br />{f.properties.title}<br />Estado: {f.properties.status}</Popup>
              </CircleMarker>
            ))}
          </MapContainer>
        </div>
      </div>
      <div className="row">
        {byLayer('alerts').slice(0, 6).map((f) => (
          <Chip key={f.id} color={SEVERITY_COLOR[f.properties.severity]}>
            {`${f.properties.code} · ${f.properties.zoneName}`}
          </Chip>
        ))}
      </div>
    </>
  );
}
