import { useMemo, useState } from 'react';
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../auth.jsx';
import { Field, Note } from '../components/ui.jsx';
import { homeFor } from '../routes.jsx';
import './login.css';

const REASONS = {
  inactividad: 'Su sesión se cerró después de 15 minutos sin actividad. Ingrese de nuevo para continuar.',
  sesion: 'Su sesión terminó. Ingrese de nuevo para continuar.',
};

// Curvas de nivel generadas: una montaña de páramo dibujada como mapa topográfico.
function Contours() {
  const paths = useMemo(() => {
    const out = [];
    for (let i = 0; i < 16; i += 1) {
      const r = 40 + i * 26;
      const pts = [];
      for (let a = 0; a <= 360; a += 10) {
        const rad = (a * Math.PI) / 180;
        const wobble = 1 + 0.12 * Math.sin(3 * rad + i * 0.6) + 0.07 * Math.cos(5 * rad - i);
        pts.push([360 + Math.cos(rad) * r * wobble * 1.25, 330 + Math.sin(rad) * r * wobble]);
      }
      out.push(`M${pts.map((p) => p.map((v) => v.toFixed(1)).join(',')).join('L')}Z`);
    }
    return out;
  }, []);
  return (
    <svg className="contours" viewBox="0 0 720 720" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {paths.map((d, i) => (
        <path key={d} d={d} style={{ animationDelay: `${i * 70}ms` }} className={i % 4 === 0 ? 'index' : ''} />
      ))}
      <circle className="ember" cx="402" cy="300" r="7" />
      <circle className="ember-ring" cx="402" cy="300" r="7" />
    </svg>
  );
}

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={homeFor(user.role)} replace />;

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const logged = await login(email.trim(), password);
      navigate(homeFor(logged.role), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <div className="login-map">
        <Contours />
        <div className="login-map-text">
          <p className="login-product">Red de sensores del páramo</p>
          <h1>BioRescate AI</h1>
          <p>Vigilancia temprana de incendios en los páramos de Caldas y Risaralda.</p>
        </div>
      </div>

      <form className="login-form" onSubmit={handleSubmit} noValidate>
        <div>
          <h2>Ingresar</h2>
          <p className="muted">Use la cuenta que le asignó el administrador. Lo que puede ver depende de su rol.</p>
        </div>
        <Note kind="info">{REASONS[params.get('motivo')]}</Note>
        <Field label="Correo" htmlFor="email">
          <input id="email" type="email" autoComplete="username" value={email}
                 onChange={(e) => setEmail(e.target.value)} required />
        </Field>
        <Field label="Contraseña" htmlFor="password">
          <input id="password" type="password" autoComplete="current-password" value={password}
                 onChange={(e) => setPassword(e.target.value)} required />
        </Field>
        <Note kind="error">{error}</Note>
        <button className="btn" type="submit" disabled={busy || !email || !password}>
          {busy ? 'Ingresando…' : 'Ingresar'}
        </button>
        <p className="login-foot muted">La sesión se cierra sola tras 15 minutos sin uso.</p>
      </form>
    </div>
  );
}
