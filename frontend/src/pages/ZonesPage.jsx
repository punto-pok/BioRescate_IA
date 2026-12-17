// HU-30: configurar umbrales de detección, intervalo de reporte y alertas de cada zona.
import { useEffect, useState } from 'react';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import { Field, Note, PageHead, Panel } from '../components/ui.jsx';
import './zones.css';

const VARIABLES = [
  { key: 'temp', label: 'Temperatura', unit: '°C', hint: 'Alerta cuando sube por encima del valor.' },
  { key: 'humidity', label: 'Humedad relativa', unit: '%', hint: 'Alerta cuando baja por debajo del valor.' },
  { key: 'smoke', label: 'Humo', unit: 'ppm', hint: 'Alerta cuando sube por encima del valor.' },
];

function toForm(zone) {
  const t = zone.thresholds;
  const intervals = [...new Set(zone.sensors.map((s) => s.reportIntervalSec))];
  return {
    tempWarn: t.tempWarn, tempCrit: t.tempCrit, humidityWarn: t.humidityWarn, humidityCrit: t.humidityCrit,
    smokeWarn: t.smokeWarn, smokeCrit: t.smokeCrit, cooldownMinutes: zone.cooldownMinutes,
    autoAlerts: zone.autoAlerts, reportIntervalSec: intervals.length === 1 ? intervals[0] : '',
  };
}

function ZoneForm({ zone, editable, onSaved }) {
  const [form, setForm] = useState(() => toForm(zone));
  const [error, setError] = useState('');
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError('');
    const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, k === 'autoAlerts' ? v : Number(v)]));
    if (form.reportIntervalSec === '') delete body.reportIntervalSec;
    try {
      const { item } = await api(`/zones/${zone.code}/config`, { method: 'PUT', body });
      onSaved(item);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form onSubmit={submit} noValidate>
      <fieldset disabled={!editable} className="zone-fieldset">
        <table className="table thresholds">
          <thead><tr><th>Variable</th><th>Advertencia</th><th>Crítico</th></tr></thead>
          <tbody>
            {VARIABLES.map((v) => (
              <tr key={v.key}>
                <td><b>{v.label}</b><br /><span className="muted">{v.hint}</span></td>
                <td><span className="unit-input"><input className="input" inputMode="decimal" aria-label={`${v.label}: advertencia`}
                  value={form[`${v.key}Warn`]} onChange={set(`${v.key}Warn`)} /><span>{v.unit}</span></span></td>
                <td><span className="unit-input"><input className="input" inputMode="decimal" aria-label={`${v.label}: crítico`}
                  value={form[`${v.key}Crit`]} onChange={set(`${v.key}Crit`)} /><span>{v.unit}</span></span></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="form-grid">
          <Field label="Reporte de los sensores cada (s)" htmlFor={`int-${zone.code}`}
            hint={`Entre 10 y 3600. Se aplica a los ${zone.sensors.length} sensores de la zona.`}>
            <input id={`int-${zone.code}`} inputMode="numeric" value={form.reportIntervalSec} onChange={set('reportIntervalSec')} placeholder="Sin cambio" />
          </Field>
          <Field label="Agrupar lecturas en la misma alerta durante (min)" htmlFor={`cd-${zone.code}`} hint="Entre 5 y 240.">
            <input id={`cd-${zone.code}`} inputMode="numeric" value={form.cooldownMinutes} onChange={set('cooldownMinutes')} />
          </Field>
          <label className="zone-switch">
            <input type="checkbox" checked={form.autoAlerts} onChange={set('autoAlerts')} />
            Generar alertas automáticas en esta zona
          </label>
        </div>
      </fieldset>
      <Note kind="error">{error}</Note>
      {editable && <button className="btn" type="submit">Guardar configuración</button>}
    </form>
  );
}

export default function ZonesPage() {
  const { can } = useAuth();
  const editable = can('Administrador', 'Analista');
  const [zones, setZones] = useState(null);
  const [message, setMessage] = useState('');

  useEffect(() => {
    api('/zones').then((d) => setZones(d.items));
  }, []);

  function saved(item) {
    setZones((cur) => cur.map((z) => (z.code === item.code ? item : z)));
    setMessage(`Configuración de ${item.name} guardada. Rige desde la próxima lectura.`);
  }

  return (
    <>
      <PageHead title="Umbrales y alertas" description="Valores que disparan una alerta en cada zona y cada cuánto reportan sus sensores. Los cambios quedan en la auditoría." />
      <Note kind="ok">{message}</Note>
      {!editable && <Note kind="info">Puede consultar la configuración. Solo el Administrador o el Analista ambiental pueden cambiarla.</Note>}
      {!zones ? <p className="muted">Cargando…</p> : zones.map((z) => (
        <Panel key={z.code} title={z.name} hint={`${z.sensors.map((s) => s.code).join(', ') || 'Sin sensores'}`}>
          <ZoneForm zone={z} editable={editable} onSaved={saved} />
        </Panel>
      ))}
    </>
  );
}
