// HU-45: avisa a los 25 minutos sin interacción y cierra la sesión a los 30.
// Solo cuentan las acciones de la persona (mouse, teclado, toque); las consultas automáticas no.
import { useEffect, useRef, useState } from 'react';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import { Dialog } from './ui.jsx';

const EVENTS = ['pointerdown', 'keydown', 'wheel', 'touchstart', 'mousemove'];
const PING_EVERY_MS = 60 * 1000; // con actividad, avisa al servidor como máximo una vez por minuto
const WARN_BEFORE_MIN = 5;

const pad = (n) => String(n).padStart(2, '0');

export default function IdleGuard() {
  const { idleMinutes } = useAuth();
  const lastActivity = useRef(Date.now());
  const lastPing = useRef(Date.now());
  const lastCheck = useRef(0);
  const [remaining, setRemaining] = useState(null); // segundos para el cierre, o null si no hay aviso

  useEffect(() => {
    const limitMs = idleMinutes * 60 * 1000;
    const warnMs = limitMs - WARN_BEFORE_MIN * 60 * 1000;

    const onActivity = () => {
      lastActivity.current = Date.now();
      if (Date.now() - lastPing.current > PING_EVERY_MS) {
        lastPing.current = Date.now();
        api('/auth/me').catch(() => {});
      }
    };
    EVENTS.forEach((e) => window.addEventListener(e, onActivity, { passive: true }));

    const timer = setInterval(() => {
      const idle = Date.now() - lastActivity.current;
      if (idle >= limitMs && Date.now() - lastCheck.current > 10000) {
        lastCheck.current = Date.now();
        // El servidor decide: si ya pasaron los 30 minutos responde SESSION_IDLE_TIMEOUT,
        // lo deja en la auditoría y api() lleva a la pantalla de ingreso.
        api('/auth/me', { background: true }).catch(() => {});
      }
      setRemaining(idle >= warnMs ? Math.max(0, Math.ceil((limitMs - idle) / 1000)) : null);
    }, 1000);

    return () => {
      EVENTS.forEach((e) => window.removeEventListener(e, onActivity));
      clearInterval(timer);
    };
  }, [idleMinutes]);

  if (remaining === null) return null;

  function stay() {
    lastActivity.current = Date.now();
    lastPing.current = Date.now();
    api('/auth/me').catch(() => {});
    setRemaining(null);
  }

  return (
    <Dialog title="¿Sigue ahí?" onClose={stay}>
      <p>
        Por seguridad, la sesión se cerrará por inactividad en{' '}
        <b>{pad(Math.floor(remaining / 60))}:{pad(remaining % 60)}</b>.
      </p>
      <div className="row">
        <button className="btn" onClick={stay}>Seguir conectado</button>
      </div>
    </Dialog>
  );
}
