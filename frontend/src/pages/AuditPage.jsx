// HU-29: consulta de la bitácora inmutable de auditoría (solo lectura).
import { useEffect, useState } from 'react';
import { api, formatDateTime } from '../api.js';
import { Empty, Note, PageHead, Panel } from '../components/ui.jsx';

const ACTIONS = [
  'AUTH_LOGIN', 'AUTH_LOGIN_FAILED', 'AUTH_LOGOUT', 'AUTH_SESSION_TIMEOUT', 'USER_CREATED', 'USER_UPDATED',
  'SENSOR_CREATED', 'SENSOR_UPDATED', 'SENSOR_DEACTIVATED', 'SENSOR_MAINTENANCE', 'SENSOR_ACTIVATED',
  'SENSOR_KEY_ROTATED', 'SENSOR_ANOMALY_STREAK', 'ALERT_GENERATED', 'ALERT_ESCALATED', 'ALERT_MANUAL_REPORTED',
  'ALERT_CONFIRMED', 'ALERT_DISCARDED', 'INCIDENT_OPENED', 'INCIDENT_STATUS_CHANGED', 'INCIDENT_NOTE_ADDED',
  'INCIDENT_CLOSED',
];

export default function AuditPage() {
  const [action, setAction] = useState('');
  const [user, setUser] = useState('');
  const [items, setItems] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const params = new URLSearchParams({ limit: '200' });
    if (action) params.set('action', action);
    if (user) params.set('user', user);
    const t = setTimeout(() => api(`/audit?${params}`).then((d) => setItems(d.items)).catch((e) => setError(e.message)), 250);
    return () => clearTimeout(t);
  }, [action, user]);

  return (
    <>
      <PageHead title="Auditoría" description="Registro de las acciones críticas: quién, con qué rol, desde qué IP y cuándo. Nadie puede editarlo ni borrarlo.">
        <select className="input" value={action} onChange={(e) => setAction(e.target.value)} aria-label="Filtrar por acción">
          <option value="">Todas las acciones</option>
          {ACTIONS.map((a) => <option key={a}>{a}</option>)}
        </select>
        <input className="input" placeholder="Filtrar por correo" value={user} onChange={(e) => setUser(e.target.value)} aria-label="Filtrar por correo" />
      </PageHead>
      <Note kind="error">{error}</Note>
      <Panel>
        {!items ? <p className="muted">Cargando…</p> : items.length === 0 ? <Empty>No hay registros con estos filtros.</Empty> : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Fecha</th><th>Usuario</th><th>Acción</th><th>Objeto</th><th>IP</th><th>Detalle</th></tr></thead>
              <tbody>
                {items.map((a) => (
                  <tr key={a.id}>
                    <td>{formatDateTime(a.createdAt)}</td>
                    <td>{a.userEmail || 'Sistema'}<br /><span className="muted">{a.userRole}</span></td>
                    <td><b>{a.action}</b></td>
                    <td>{a.entityType ? `${a.entityType} ${a.entityId ?? ''}` : '—'}</td>
                    <td>{a.ipAddress || '—'}</td>
                    <td><code style={{ fontSize: '0.75rem', wordBreak: 'break-word' }}>{JSON.stringify(a.details)}</code></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </>
  );
}
