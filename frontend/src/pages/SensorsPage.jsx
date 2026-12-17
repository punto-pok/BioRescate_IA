// HU-01 (inventario de sensores), HU-02 (lecturas recibidas y retraso) y HU-05 (calidad de cada lectura).
import { useEffect, useState } from 'react';
import { api, formatDateTime, timeAgo } from '../api.js';
import { useAuth } from '../auth.jsx';
import { Chip, Dialog, Empty, Field, Note, PageHead, Panel } from '../components/ui.jsx';

const TYPES = ['Multiparámetro', 'Temperatura', 'Humedad', 'Humo', 'Viento'];
const EMPTY_FORM = { code: '', name: '', sensorType: 'Multiparámetro', zoneCode: '', latitude: '', longitude: '', altitudeM: '', reportIntervalSec: 60 };

function SensorForm({ zones, initial, onSaved, onCancel }) {
  const editing = Boolean(initial);
  const [form, setForm] = useState(initial || { ...EMPTY_FORM, zoneCode: zones[0]?.code || '' });
  const [error, setError] = useState('');
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError('');
    const body = {
      name: form.name, sensorType: form.sensorType, zoneCode: form.zoneCode,
      latitude: Number(form.latitude), longitude: Number(form.longitude),
      altitudeM: form.altitudeM === '' || form.altitudeM === null ? null : Number(form.altitudeM),
      reportIntervalSec: Number(form.reportIntervalSec),
    };
    try {
      const data = editing
        ? await api(`/sensors/${initial.id}`, { method: 'PATCH', body })
        : await api('/sensors', { method: 'POST', body: { ...body, code: form.code } });
      onSaved(data);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form onSubmit={submit} className="form-grid" noValidate>
      {!editing && (
        <Field label="Código" htmlFor="code" hint="Letras, números y guiones. Ej: BIO-BRI-02">
          <input id="code" value={form.code} onChange={set('code')} required />
        </Field>
      )}
      <Field label="Nombre" htmlFor="name"><input id="name" value={form.name} onChange={set('name')} required /></Field>
      <Field label="Tipo" htmlFor="type">
        <select id="type" value={form.sensorType} onChange={set('sensorType')}>{TYPES.map((t) => <option key={t}>{t}</option>)}</select>
      </Field>
      <Field label="Zona" htmlFor="zone">
        <select id="zone" value={form.zoneCode} onChange={set('zoneCode')}>
          {zones.map((z) => <option key={z.code} value={z.code}>{z.name}</option>)}
        </select>
      </Field>
      <Field label="Latitud" htmlFor="lat" hint="Entre -90 y 90"><input id="lat" inputMode="decimal" value={form.latitude} onChange={set('latitude')} /></Field>
      <Field label="Longitud" htmlFor="lng" hint="Entre -180 y 180"><input id="lng" inputMode="decimal" value={form.longitude} onChange={set('longitude')} /></Field>
      <Field label="Altitud (m)" htmlFor="alt"><input id="alt" inputMode="numeric" value={form.altitudeM ?? ''} onChange={set('altitudeM')} /></Field>
      <Field label="Reporta cada (s)" htmlFor="int" hint="Entre 10 y 3600"><input id="int" inputMode="numeric" value={form.reportIntervalSec} onChange={set('reportIntervalSec')} /></Field>
      <div style={{ gridColumn: '1 / -1' }} className="row">
        <Note kind="error">{error}</Note>
        <button className="btn" type="submit">{editing ? 'Guardar cambios' : 'Registrar sensor'}</button>
        <button className="btn quiet" type="button" onClick={onCancel}>Cancelar</button>
      </div>
    </form>
  );
}

function Readings({ sensor, onClose }) {
  const [quality, setQuality] = useState('');
  const [items, setItems] = useState(null);
  useEffect(() => {
    api(`/sensors/${sensor.id}/readings?limit=30${quality ? `&quality=${encodeURIComponent(quality)}` : ''}`)
      .then((d) => setItems(d.items));
  }, [sensor.id, quality]);

  return (
    <Dialog title={`Lecturas de ${sensor.code}`} onClose={onClose}>
      <div className="row">
        {['', 'Válida', 'Inconsistente', 'Descartada'].map((q) => (
          <button key={q} className={`btn small ${quality === q ? '' : 'quiet'}`} onClick={() => setQuality(q)}>{q || 'Todas'}</button>
        ))}
      </div>
      {!items ? <p className="muted">Cargando…</p> : items.length === 0 ? <Empty>Sin lecturas con este filtro.</Empty> : (
        <table className="table">
          <thead><tr><th>Hora</th><th>Temp.</th><th>Hum.</th><th>Humo</th><th>Calidad</th></tr></thead>
          <tbody>
            {items.map((r) => (
              <tr key={r.id}>
                <td>{formatDateTime(r.recordedAt)}</td>
                <td>{r.temperatureC ?? '—'}°C</td>
                <td>{r.humidityPct ?? '—'}%</td>
                <td>{r.smokePpm ?? '—'}</td>
                <td>
                  <Chip>{r.quality}</Chip>
                  {r.issues.map((i) => <small key={i.rule + i.field} className="muted" style={{ display: 'block' }}>{i.message}</small>)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Dialog>
  );
}

export default function SensorsPage() {
  const { can } = useAuth();
  const isAdmin = can('Administrador');
  const [sensors, setSensors] = useState(null);
  const [zones, setZones] = useState([]);
  const [mode, setMode] = useState(null); // null | 'new' | sensor (editar)
  const [readingsOf, setReadingsOf] = useState(null);
  const [newKey, setNewKey] = useState(null);
  const [message, setMessage] = useState({ kind: 'ok', text: '' });

  const load = () => api('/sensors', { background: true }).then((d) => setSensors(d.items));
  useEffect(() => {
    load();
    api('/sensors/zones').then((d) => setZones(d.items));
    const timer = setInterval(load, 15000);
    return () => clearInterval(timer);
  }, []);

  async function changeStatus(sensor, action, label) {
    const reason = action === 'activate' ? 'Reactivación' : window.prompt(`Motivo para ${label} ${sensor.code} (mínimo 5 caracteres):`);
    if (reason === null) return;
    try {
      await api(`/sensors/${sensor.id}/${action}`, { method: 'POST', body: { reason } });
      setMessage({ kind: 'ok', text: `${sensor.code}: ${label} registrado.` });
      load();
    } catch (err) {
      setMessage({ kind: 'error', text: err.message });
    }
  }

  function saved(data) {
    setMode(null);
    if (data.ingestKey) setNewKey({ code: data.item.code, key: data.ingestKey });
    setMessage({ kind: 'ok', text: `Sensor ${data.item.code} guardado.` });
    load();
  }

  return (
    <>
      <PageHead title="Sensores" description="Inventario georreferenciado y calidad de las lecturas que envía cada estación.">
        {isAdmin && !mode && <button className="btn" onClick={() => setMode('new')}>Registrar sensor</button>}
      </PageHead>
      <Note kind={message.kind}>{message.text}</Note>
      {newKey && (
        <Note kind="info">
          Clave de ingesta de <b>{newKey.code}</b>: <code>{newKey.key}</code>. Cópiela ahora en el dispositivo: no se volverá a mostrar.{' '}
          <button className="btn small quiet" onClick={() => setNewKey(null)}>Ya la guardé</button>
        </Note>
      )}
      {mode && (
        <Panel title={mode === 'new' ? 'Nuevo sensor' : `Editar ${mode.code}`}>
          <SensorForm zones={zones} initial={mode === 'new' ? null : mode} onSaved={saved} onCancel={() => setMode(null)} />
        </Panel>
      )}
      <Panel>
        {!sensors ? <p className="muted">Cargando…</p> : sensors.length === 0 ? (
          <Empty>No hay sensores registrados. {isAdmin && 'Registre el primero con el botón de arriba.'}</Empty>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Sensor</th><th>Zona</th><th>Ubicación</th><th>Estado</th><th>Última lectura</th><th /></tr></thead>
              <tbody>
                {sensors.map((s) => (
                  <tr key={s.id}>
                    <td><b>{s.code}</b><br /><span className="muted">{s.name} · {s.sensorType}</span></td>
                    <td>{s.zoneName}</td>
                    <td>{s.latitude.toFixed(4)}, {s.longitude.toFixed(4)}{s.altitudeM ? <><br /><span className="muted">{s.altitudeM} m</span></> : null}</td>
                    <td>
                      <Chip>{s.status}</Chip>
                      {s.needsReview && <><br /><Chip color="var(--riesgo-extremo)">Revisar: lecturas anómalas</Chip></>}
                    </td>
                    <td>
                      {timeAgo(s.lastReadingAt)}
                      {s.delayed && <><br /><Chip color="var(--riesgo-moderado)">Con retraso</Chip></>}
                    </td>
                    <td>
                      <div className="row">
                        <button className="btn small ghost" onClick={() => setReadingsOf(s)}>Lecturas</button>
                        {isAdmin && <button className="btn small quiet" onClick={() => setMode(s)}>Editar</button>}
                        {isAdmin && s.status !== 'Activo' && <button className="btn small quiet" onClick={() => changeStatus(s, 'activate', 'reactivar')}>Reactivar</button>}
                        {isAdmin && s.status === 'Activo' && <button className="btn small quiet" onClick={() => changeStatus(s, 'maintenance', 'poner en mantenimiento')}>Mantenimiento</button>}
                        {isAdmin && s.status !== 'Inactivo' && <button className="btn small quiet" onClick={() => changeStatus(s, 'deactivate', 'desactivar')}>Desactivar</button>}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      {readingsOf && <Readings sensor={readingsOf} onClose={() => setReadingsOf(null)} />}
    </>
  );
}
