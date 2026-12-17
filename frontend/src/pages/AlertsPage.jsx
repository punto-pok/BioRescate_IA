// HU-07 (aviso visual y sonoro de alertas) y HU-09 (confirmar o descartar con motivo).
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, formatDateTime, timeAgo } from '../api.js';
import { useAuth } from '../auth.jsx';
import { Chip, Dialog, Empty, Field, Note, PageHead, Panel, SEVERITY_COLOR } from '../components/ui.jsx';
import './alerts.css';

const REFRESH_MS = 10000;

// Tono corto generado con Web Audio (sin archivos externos).
function beep() {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    [0, 0.25].forEach((delay) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.frequency.value = 880;
      gain.gain.setValueAtTime(0.0001, ctx.currentTime + delay);
      gain.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + delay + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + delay + 0.2);
      osc.connect(gain).connect(ctx.destination);
      osc.start(ctx.currentTime + delay);
      osc.stop(ctx.currentTime + delay + 0.22);
    });
  } catch {
    /* el navegador bloqueó el audio: queda el aviso visual */
  }
}

function ReviewDialog({ alertId, canReview, onClose, onDone }) {
  const [alert, setAlert] = useState(null);
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api(`/alerts/${alertId}`).then((d) => setAlert(d.item)).catch((e) => setError(e.message));
  }, [alertId]);

  async function decide(decision) {
    if (reason.trim().length < 10) {
      setError('Escriba el motivo de la decisión (mínimo 10 caracteres) antes de guardar.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const data = await api(`/alerts/${alertId}/${decision}`, { method: 'POST', body: { reason } });
      onDone(data);
    } catch (err) {
      setError(err.status === 409 ? 'Esta alerta ya fue revisada por otra persona.' : err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog title={alert ? `Revisar ${alert.code}` : 'Revisar alerta'} onClose={onClose}>
      {!alert ? <p className="muted">Cargando…</p> : (
        <>
          <div className="review-facts">
            <div><small>Origen</small>{alert.source === 'Automática' ? `Sensor ${alert.sensorCode}` : `Reporte de ${alert.reporterName}`}</div>
            <div><small>Zona</small>{alert.zoneName}</div>
            <div><small>Severidad</small><Chip color={SEVERITY_COLOR[alert.severity]}>{alert.severity}</Chip></div>
            <div><small>Detectada</small>{formatDateTime(alert.detectedAt)}</div>
            <div><small>Ubicación</small>{alert.latitude.toFixed(4)}, {alert.longitude.toFixed(4)}</div>
            {alert.riskScore !== null && <div><small>Índice de riesgo</small>{alert.riskScore} / 100</div>}
          </div>
          <p>{alert.description}</p>
          {alert.photo && <img className="review-photo" src={alert.photo} alt={`Fotografía del reporte ${alert.code}`} />}
          {alert.status !== 'Pendiente' ? (
            <Note kind="info">
              {alert.status} por {alert.reviewerName}: “{alert.reviewReason}”.
              {alert.incidentCode && <> Se abrió el incidente <Link to="/incidentes">{alert.incidentCode}</Link>.</>}
            </Note>
          ) : canReview ? (
            <>
              <Field label="Motivo de la decisión" htmlFor="reason" hint="Obligatorio. Queda guardado en la auditoría.">
                <textarea id="reason" value={reason} onChange={(e) => setReason(e.target.value)} />
              </Field>
              <Note kind="error">{error}</Note>
              <div className="row">
                <button className="btn danger" disabled={busy} onClick={() => decide('confirm')}>Confirmar y abrir incidente</button>
                <button className="btn ghost" disabled={busy} onClick={() => decide('discard')}>Descartar alerta</button>
              </div>
            </>
          ) : (
            <Note kind="info">Solo el Coordinador o el Administrador pueden confirmar o descartar alertas.</Note>
          )}
        </>
      )}
    </Dialog>
  );
}

export default function AlertsPage() {
  const { can } = useAuth();
  const canReview = can('Administrador', 'Coordinador');
  const [status, setStatus] = useState('Pendiente');
  const [alerts, setAlerts] = useState(null);
  const [fresh, setFresh] = useState([]);
  const [reviewing, setReviewing] = useState(null);
  const [result, setResult] = useState('');
  const seen = useRef(null);

  useEffect(() => {
    let alive = true;
    const load = () =>
      api(`/alerts${status ? `?status=${status}` : ''}`, { background: true }).then((d) => {
        if (!alive) return;
        setAlerts(d.items);
        // Aviso de alertas pendientes nuevas desde la última consulta
        const pending = d.items.filter((a) => a.status === 'Pendiente');
        if (seen.current) {
          const nuevas = pending.filter((a) => !seen.current.has(`${a.id}:${a.severity}`));
          if (nuevas.length) {
            setFresh(nuevas);
            beep();
          }
        }
        seen.current = new Set(pending.map((a) => `${a.id}:${a.severity}`));
      });
    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [status]);

  function done({ alert, incident }) {
    setReviewing(null);
    setResult(incident
      ? `${alert.code} confirmada. Se abrió el incidente ${incident.code}.`
      : `${alert.code} descartada.`);
    setAlerts((cur) => cur.filter((a) => a.id !== alert.id || status === ''));
  }

  return (
    <>
      <PageHead title="Centro de alertas" description="Alertas automáticas de los sensores y reportes de campo. Se revisa cada 10 segundos.">
        <select className="input" value={status} onChange={(e) => { seen.current = null; setStatus(e.target.value); }} aria-label="Filtrar por estado">
          <option value="Pendiente">Pendientes</option>
          <option value="Confirmada">Confirmadas</option>
          <option value="Descartada">Descartadas</option>
          <option value="">Todas</option>
        </select>
      </PageHead>

      {fresh.length > 0 && (
        <div className="siren" role="alert">
          <div>
            <h2>{fresh.length === 1 ? 'Nueva alerta' : `${fresh.length} alertas nuevas`}</h2>
            <p>{fresh.map((a) => `${a.code} · ${a.severity} · ${a.zoneName}`).join('   ')}</p>
          </div>
          <button className="btn quiet" onClick={() => setFresh([])}>Entendido</button>
        </div>
      )}
      <Note kind="ok">{result}</Note>

      <Panel>
        {!alerts ? <p className="muted">Cargando…</p> : alerts.length === 0 ? (
          <Empty>No hay alertas en esta vista. Las nuevas aparecerán aquí con un aviso sonoro.</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Alerta</th><th>Origen</th><th>Zona</th><th>Severidad</th><th>Estado</th><th>Detectada</th></tr></thead>
              <tbody>
                {alerts.map((a) => (
                  <tr key={a.id} className="clickable" onClick={() => setReviewing(a.id)} tabIndex={0}
                      onKeyDown={(e) => e.key === 'Enter' && setReviewing(a.id)}>
                    <td><b>{a.code}</b>{a.groupedReadings > 1 && <><br /><span className="muted">{a.groupedReadings} lecturas agrupadas</span></>}</td>
                    <td>{a.source === 'Automática' ? `Sensor ${a.sensorCode}` : `Reporte de ${a.reporterName}`}{a.hasPhoto && ' · con foto'}</td>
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
      {reviewing && <ReviewDialog alertId={reviewing} canReview={canReview} onClose={() => setReviewing(null)} onDone={done} />}
    </>
  );
}
