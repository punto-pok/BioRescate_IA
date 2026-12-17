// HU-08: reportar un incendio con ubicación y fotografía opcional.
import { useEffect, useState } from 'react';
import { api } from '../api.js';
import { Field, Note, PageHead, Panel } from '../components/ui.jsx';

const MAX_PHOTO = 2 * 1024 * 1024;
const QUEUE_KEY = 'biorescate_reportes_pendientes';

const readQueue = () => JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]');
const writeQueue = (q) => localStorage.setItem(QUEUE_KEY, JSON.stringify(q));

export default function ReportPage() {
  const [form, setForm] = useState({ latitude: '', longitude: '', description: '', severity: 'Media' });
  const [photo, setPhoto] = useState(null);
  const [message, setMessage] = useState({ kind: 'ok', text: '' });
  const [busy, setBusy] = useState(false);
  const [queued, setQueued] = useState(readQueue().length);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  // Sin conexión: el reporte se guarda y se envía solo al volver la red.
  useEffect(() => {
    async function flush() {
      const queue = readQueue();
      const left = [];
      for (const body of queue) {
        try {
          await api('/alerts/manual', { method: 'POST', body });
        } catch {
          left.push(body);
        }
      }
      writeQueue(left);
      setQueued(left.length);
      if (queue.length && left.length < queue.length) {
        setMessage({ kind: 'ok', text: `Se enviaron ${queue.length - left.length} reportes guardados sin conexión.` });
      }
    }
    window.addEventListener('online', flush);
    if (navigator.onLine) flush();
    return () => window.removeEventListener('online', flush);
  }, []);

  function useMyLocation() {
    if (!navigator.geolocation) {
      setMessage({ kind: 'error', text: 'Este navegador no permite obtener la ubicación. Escriba las coordenadas.' });
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => setForm((f) => ({ ...f, latitude: pos.coords.latitude.toFixed(5), longitude: pos.coords.longitude.toFixed(5) })),
      () => setMessage({ kind: 'error', text: 'No se pudo obtener la ubicación. Escriba las coordenadas a mano.' })
    );
  }

  function pickPhoto(e) {
    const file = e.target.files?.[0];
    if (!file) return setPhoto(null);
    if (file.size > MAX_PHOTO) {
      e.target.value = '';
      setPhoto(null);
      setMessage({ kind: 'error', text: 'La foto pesa más de 2 MB. Elija una más liviana.' });
      return;
    }
    const reader = new FileReader();
    reader.onload = () => setPhoto(reader.result);
    reader.readAsDataURL(file);
  }

  async function submit(e) {
    e.preventDefault();
    setMessage({ kind: 'ok', text: '' });
    const body = {
      latitude: Number(form.latitude), longitude: Number(form.longitude),
      description: form.description, severity: form.severity, ...(photo ? { photo } : {}),
    };
    if (!form.latitude || !form.longitude) {
      setMessage({ kind: 'error', text: 'Indique la ubicación del incendio.' });
      return;
    }
    if (!navigator.onLine) {
      const queue = [...readQueue(), body];
      writeQueue(queue);
      setQueued(queue.length);
      setMessage({ kind: 'ok', text: 'Sin conexión: el reporte quedó guardado y se enviará al recuperar la red.' });
      return;
    }
    setBusy(true);
    try {
      const { item } = await api('/alerts/manual', { method: 'POST', body });
      setMessage({ kind: 'ok', text: `Reporte enviado: ${item.code} (${item.zoneName}). El coordinador lo revisará.` });
      setForm({ latitude: '', longitude: '', description: '', severity: 'Media' });
      setPhoto(null);
    } catch (err) {
      setMessage({ kind: 'error', text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHead title="Reportar un incendio" description="Si ve humo o fuego en el páramo, avise aquí. Su reporte llega de inmediato al centro de alertas." />
      <Note kind={message.kind}>{message.text}</Note>
      {queued > 0 && <Note kind="info">Hay {queued} reporte(s) guardados esperando conexión.</Note>}
      <Panel>
        <form onSubmit={submit} className="form-grid" noValidate>
          <Field label="Latitud" htmlFor="rlat"><input id="rlat" inputMode="decimal" value={form.latitude} onChange={set('latitude')} /></Field>
          <Field label="Longitud" htmlFor="rlng"><input id="rlng" inputMode="decimal" value={form.longitude} onChange={set('longitude')} /></Field>
          <div className="field" style={{ justifyContent: 'flex-end' }}>
            <button type="button" className="btn ghost" onClick={useMyLocation}>Usar mi ubicación</button>
          </div>
          <div style={{ gridColumn: '1 / -1' }}>
            <Field label="¿Qué está viendo?" htmlFor="rdesc" hint="Mínimo 10 caracteres. Ej: humo blanco detrás de la laguna, se mueve hacia el norte.">
              <textarea id="rdesc" value={form.description} onChange={set('description')} />
            </Field>
          </div>
          <Field label="Gravedad que percibe" htmlFor="rsev">
            <select id="rsev" value={form.severity} onChange={set('severity')}>
              {['Baja', 'Media', 'Alta', 'Crítica'].map((s) => <option key={s}>{s}</option>)}
            </select>
          </Field>
          <Field label="Fotografía (opcional)" htmlFor="rphoto" hint="JPG, PNG o WEBP de hasta 2 MB.">
            <input id="rphoto" type="file" accept="image/jpeg,image/png,image/webp" onChange={pickPhoto} />
          </Field>
          {photo && <img src={photo} alt="Vista previa de la foto" style={{ maxHeight: 160, borderRadius: 8 }} />}
          <div style={{ gridColumn: '1 / -1' }}>
            <button className="btn danger" type="submit" disabled={busy}>{busy ? 'Enviando…' : 'Enviar reporte'}</button>
          </div>
        </form>
      </Panel>
    </>
  );
}
