import { useEffect, useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { LogOut } from 'lucide-react';
import { api } from '../api.js';
import { useAuth } from '../auth.jsx';
import { ROUTES } from '../routes.jsx';
import IdleGuard from './IdleGuard.jsx';
import { RISK_COLOR } from './ui.jsx';

function Mark() {
  return (
    <svg width="34" height="34" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="7" fill="#2c5246" />
      <path d="M6 23c4-1 6-6 10-6s6 5 10 6" fill="none" stroke="#9fb89a" strokeWidth="2" />
      <path d="M8 18c3-1 5-5 8-5s5 4 8 5" fill="none" stroke="#9fb89a" strokeWidth="1.6" opacity=".7" />
      <path d="M16 6c2 3 3 4.5 3 6.5a3 3 0 0 1-6 0C13 10.5 14 9 16 6z" fill="#e2562b" />
    </svg>
  );
}

// HU-13: el nivel de riesgo de cada zona, siempre visible sobre cualquier pantalla.
function RiskRibbon() {
  const [zones, setZones] = useState(null);
  useEffect(() => {
    let alive = true;
    const load = () => api('/zones/risk', { background: true }).then((d) => alive && setZones(d.items)).catch(() => {});
    load();
    const timer = setInterval(load, 15000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, []);

  if (!zones) return <div className="ribbon"><p className="ribbon-empty">Consultando el estado de las zonas…</p></div>;
  return (
    <div className="ribbon" aria-label="Riesgo de incendio por zona">
      {zones.map((z) => (
        <div key={z.zoneCode} className="ribbon-zone" style={{ '--nivel': RISK_COLOR[z.riskLevel] }}>
          <span className="nivel">{z.riskLevel}</span>
          <div>
            <b>{z.zoneName}</b>
            <small>
              {z.riskScore === null ? 'Sin lecturas recientes' : `Índice ${z.riskScore} de 100`} ·{' '}
              {z.reportingSensors}/{z.activeSensors} sensores reportando
            </small>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function Shell({ children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const items = ROUTES.filter((r) => r.roles.includes(user.role) && r.label);

  async function handleLogout() {
    await logout();
    navigate('/ingresar');
  }

  return (
    <div className="shell">
      <aside className="rail">
        <div className="rail-brand">
          <Mark />
          <div>
            <strong>BioRescate AI</strong>
            <span>Páramos de Caldas y Risaralda</span>
          </div>
        </div>
        <nav aria-label="Secciones">
          {items.map(({ path, label, icon: Icon }) => (
            <NavLink key={path} to={path} end={path === '/'}>
              <Icon size={18} aria-hidden="true" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="rail-user">
          <b>{user.fullName}</b>
          {user.role}
          <button onClick={handleLogout}>
            <LogOut size={16} aria-hidden="true" /> Cerrar sesión
          </button>
        </div>
      </aside>
      <div className="main">
        <RiskRibbon />
        <main className="content">{children}</main>
        <IdleGuard />
      </div>
    </div>
  );
}
