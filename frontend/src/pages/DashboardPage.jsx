// Panel principal: estado general del monitoreo (alertas, incidentes y zonas críticas).
import { useEffect, useState } from 'react';
import { api, timeAgo } from '../api.js';
import { Chip, Empty, Note, PageHead, Panel, RISK_COLOR, SEVERITY_COLOR } from '../components/ui.jsx';
import './dashboard.css';

const QUALITY = ['Válida', 'Inconsistente', 'Descartada'];
const SEVERITIES = ['Crítica', 'Alta', 'Media', 'Baja'];

function Bar({ parts }) {
  const total = parts.reduce((s, p) => s + p.value, 0);
  if (!total) return <div className="bar empty-bar" />;
  return (
    <div className="bar" role="img" aria-label={parts.map((p) => `${p.label}: ${p.value}`).join(', ')}>
      {parts.filter((p) => p.value).map((p) => (
        <span key={p.label} style={{ flexGrow: p.value, background: p.color }} title={`${p.label}: ${p.value}`} />
      ))}
    </div>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let alive = true;
    const load = () =>
      api('/dashboard', { background: true })
        .then((d) => alive && (setData(d), setError('')))
        .catch((e) => alive && setError(e.message));
    load();
    const timer = setInterval(load, 15000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  if (error && !data) return <Note kind="error">{error}</Note>;
  if (!data) return <p className="muted">Cargando el tablero…</p>;

  const pending = data.alerts.byStatus.Pendiente || 0;
  const openIncidents = ['Confirmado', 'En atención', 'Controlado', 'Liquidado'].reduce((s, k) => s + (data.incidents.byStatus[k] || 0), 0);
  const readings = QUALITY.map((q) => ({ label: q, value: data.readings24h[q] || 0 }));
  const readingTotal = readings.reduce((s, r) => s + r.value, 0);

  return (
    <>
      <PageHead
        title="Panel del páramo"
        description="Lo que está pasando ahora en las zonas vigiladas. Se actualiza cada 15 segundos."
      />

      <div className="dash-top">
        <div className={`dash-alert ${pending ? 'hot' : ''}`}>
          <span className="dash-figure">{pending}</span>
          <div>
            <h2>{pending === 1 ? 'Alerta por revisar' : 'Alertas por revisar'}</h2>
            <div className="row">
              {SEVERITIES.filter((s) => data.alerts.pendingBySeverity[s]).map((s) => (
                <Chip key={s} color={SEVERITY_COLOR[s]}>{`${data.alerts.pendingBySeverity[s]} ${s}`}</Chip>
              ))}
              {!pending && <span className="muted">Nada pendiente.</span>}
            </div>
          </div>
        </div>
        <div className="dash-stat">
          <span className="dash-figure">{openIncidents}</span>
          <p>incidentes en curso</p>
        </div>
        <div className="dash-stat">
          <span className="dash-figure">{data.sensors.byStatus.Activo || 0}<small>/{data.sensors.total}</small></span>
          <p>sensores activos</p>
        </div>
        <div className="dash-stat">
          <span className="dash-figure">{data.alerts.last24h}</span>
          <p>alertas en 24 h</p>
        </div>
      </div>

      {data.sensors.needsReview > 0 && (
        <Note kind="error">
          {data.sensors.needsReview === 1 ? 'Un sensor envía' : `${data.sensors.needsReview} sensores envían`} lecturas
          anómalas seguidas y necesita revisión del administrador.
        </Note>
      )}

      <div className="grid-2">
        <Panel title="Riesgo por zona" hint="Índice calculado con la lectura válida más reciente de cada sensor.">
          <ul className="zone-list">
            {data.zones.map((z) => (
              <li key={z.zoneCode}>
                <div>
                  <b>{z.zoneName}</b>
                  <small className="muted">{z.reportingSensors} de {z.activeSensors} sensores reportando</small>
                </div>
                <div className="zone-meter" aria-hidden="true">
                  <span style={{ width: `${z.riskScore ?? 0}%`, background: RISK_COLOR[z.riskLevel] }} />
                </div>
                <Chip color={RISK_COLOR[z.riskLevel]}>{z.riskLevel}</Chip>
              </li>
            ))}
          </ul>
        </Panel>

        <Panel title="Calidad de las lecturas" hint={`${readingTotal} lecturas recibidas en las últimas 24 horas.`}>
          <Bar parts={readings.map((r) => ({ ...r, color: { Válida: 'var(--riesgo-bajo)', Inconsistente: 'var(--riesgo-moderado)', Descartada: 'var(--riesgo-extremo)' }[r.label] }))} />
          <dl className="legend">
            {readings.map((r) => (
              <div key={r.label}>
                <dt><Chip>{r.label}</Chip></dt>
                <dd>{r.value}</dd>
              </div>
            ))}
          </dl>
          <p className="muted small-print">Solo las lecturas válidas llegan al motor de detección.</p>
        </Panel>
      </div>

      <Panel title="Últimas alertas">
        {data.latestAlerts.length === 0 ? (
          <Empty>Todavía no hay alertas. Aparecerán aquí en cuanto un sensor detecte un posible foco.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr><th>Código</th><th>Origen</th><th>Zona</th><th>Severidad</th><th>Estado</th><th>Detectada</th></tr>
              </thead>
              <tbody>
                {data.latestAlerts.map((a) => (
                  <tr key={a.id}>
                    <td><b>{a.code}</b></td>
                    <td>{a.source === 'Automática' ? `Sensor ${a.sensorCode}` : `Reporte de ${a.reporterName}`}</td>
                    <td>{a.zoneName}</td>
                    <td><Chip color={SEVERITY_COLOR[a.severity]}>{a.severity}</Chip></td>
                    <td><Chip>{a.status}</Chip></td>
                    <td>{timeAgo(a.detectedAt)}</td>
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
