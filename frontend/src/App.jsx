import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './auth.jsx';
import Shell from './components/Shell.jsx';
import { Empty } from './components/ui.jsx';
import LoginPage from './pages/LoginPage.jsx';
import { ROUTES, homeFor } from './routes.jsx';

// Protege cada pantalla: sin sesión va al ingreso; sin permiso, a la pantalla de inicio de su rol.
function Guard({ roles, children }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/ingresar" replace />;
  if (!roles.includes(user.role)) {
    const home = homeFor(user.role);
    const allowed = ROUTES.some((r) => r.path === home && r.roles.includes(user.role));
    return allowed ? (
      <Navigate to={home} replace />
    ) : (
      <Shell><Empty>Su rol todavía no tiene pantallas habilitadas.</Empty></Shell>
    );
  }
  return <Shell>{children}</Shell>;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/ingresar" element={<LoginPage />} />
          {ROUTES.map(({ path, roles, element }) => (
            <Route key={path} path={path} element={<Guard roles={roles}>{element}</Guard>} />
          ))}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
