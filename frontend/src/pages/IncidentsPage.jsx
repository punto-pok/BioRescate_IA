// HU-26: ciclo de vida del incidente (confirmado, en atención, controlado, liquidado, cerrado) y su bitácora.
import { useEffect, useState } from 'react';
import { api, formatDateTime, timeAgo } from '../api.js';
import { useAuth } from '../auth.jsx';
import { Chip, Empty, Field, Note, PageHead, Panel, SEVERITY_COLOR } from '../components/ui.jsx';
import './incidents.css';

// Secuencia del flujo de la emergencia; se puede volver a "En atención" si el fuego se reactiva.
const NEXT = { Confirmado: ['En atención'], 'En atención': ['Controlado'], Controlado: ['Liquidado', 'En atención'], Liquidado: ['En atención'] };

function Detail({ id, onChanged }) {
  const { can } = useAuth();
  const command = can('Administrador', 'Coordinador');
  const field = can('Administrador', 'Coordinador', 'Brigadista', 'Rescatista');
  const [item, setItem] = useState(null);
  const [text, setText] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setItem(null);
    api(`/incidents/${id}`).then((d) => setItem(d.item));
  }, [id]);

  async function run(path, body, ok) {
    setError('');
    try {
      const d = await api(`/incidents/${id}/${path}`, { method: 'POST', body });
      setItem(d.item);
      setText('');
      onChanged(ok);
    } catch (err) {
      setError(err.message);
    }
  }

  if (!item) return <Panel><p className="muted">Cargando expediente…</p></Panel>;
  const closed = item.status === 'Cerrado';

  return (
    <Panel title={`${item.code} · ${item.title}`} hint={`${item.zoneName} · abierto ${formatDateTime(item.openedAt)}`}
      actions={<div className="row"><Chip color={SEVERITY_COLOR[item.severity]}>{item.severity}</Chip><Chip>{item.status}</Chip></div>}>
      <ol className="timeline">
        {item.entries.map((e) => (
          <li key={e.id} data-type={e.type}>
            <div className="timeline-meta"><b>{e.type.toLowerCase()}</b> · {e.authorName} · {formatDateTime(e.createdAt)}</div>
            <p>{e.message}</p>
          </li>
        ))}
      </ol>

      {!closed && field && (
        <div className="incident-actions">
          <Field label="Nueva anotación" htmlFor="note" hint="Para cambiar el estado o cerrar, el texto se usa como nota o resumen.">
            <textarea id="note" value={text} onChange={(e) => setText(e.target.value)} />
          </Field>
          <Note kind="error">{error}</Note>
          <div className="row">
            <button className="btn" onClick={() => run('entries', { message: text }, 'Anotación agregada a la bitácora.')}>Agregar a la bitácora</button>
            {command && NEXT[item.status].map((s) => (
              <button key={s} className="btn ghost" onClick={() => run('status', { status: s, note: text || `Cambio a ${s}.` }, `Estado cambiado a ${s}.`)}>
                Pasar a {s.toLowerCase()}
              </button>
            ))}
            {command && item.status === 'Liquidado' && (
              <button className="btn danger" onClick={() => run('close', { summary: text }, 'Incidente cerrado.')}>Cerrar incidente</button>
            )}
          </div>
          {command && item.status !== 'Liquidado' && <p className="muted small-print">Para cerrarlo, primero páselo a “liquidado”.</p>}
        </div>
      )}
      {closed && <Note kind="info">Cerrado {formatDateTime(item.closedAt)}. {item.closingSummary}</Note>}
    </Panel>
  );
}

export default function IncidentsPage() {
  const [status, setStatus] = useState('');
  const [items, setItems] = useState(null);
  const [selected, setSelected] = useState(null);
  const [message, setMessage] = useState('');

  const load = () => api(`/incidents${status ? `?status=${encodeURIComponent(status)}` : ''}`).then((d) => setItems(d.items));
  useEffect(() => { load(); }, [status]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <>
      <PageHead title="Incidentes" description="Expedientes abiertos al confirmar una alerta, con todo lo que ha pasado en orden cronológico.">
        <select className="input" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filtrar por estado">
          <option value="">Todos</option>
          {['Confirmado', 'En atención', 'Controlado', 'Liquidado', 'Cerrado'].map((s) => <option key={s}>{s}</option>)}
        </select>
      </PageHead>
      <Note kind="ok">{message}</Note>
      <div className="incidents-layout">
        <Panel>
          {!items ? <p className="muted">Cargando…</p> : items.length === 0 ? (
            <Empty>No hay incidentes. Se abren al confirmar una alerta en el centro de alertas.</Empty>
          ) : (
            <ul className="incident-list">
              {items.map((i) => (
                <li key={i.id}>
                  <button className={selected === i.id ? 'selected' : ''} onClick={() => setSelected(i.id)}>
                    <b>{i.code}</b> <Chip>{i.status}</Chip>
                    <span>{i.title}</span>
                    <small className="muted">{timeAgo(i.openedAt)}</small>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Panel>
        {selected ? (
          <Detail id={selected} onChanged={(m) => { setMessage(m); load(); }} />
        ) : (
          <Panel><Empty>Elija un incidente para ver su bitácora.</Empty></Panel>
        )}
      </div>
    </>
  );
}
