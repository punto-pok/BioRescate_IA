// Registro de pantallas: cada entrada crea la ruta y su acceso en el menú lateral.
import { LayoutDashboard, Map, Siren } from 'lucide-react';
import DashboardPage from './pages/DashboardPage.jsx';
import MapPage from './pages/MapPage.jsx';
import AlertsPage from './pages/AlertsPage.jsx';

export const STAFF = ['Administrador', 'Coordinador', 'Analista', 'Brigadista', 'Operador de dron'];
export const EVERYONE = [...STAFF, 'Ciudadano'];

export const ROUTES = [
  { path: '/', label: 'Panel', icon: LayoutDashboard, roles: STAFF, element: <DashboardPage /> },
  { path: '/mapa', label: 'Mapa', icon: Map, roles: EVERYONE, element: <MapPage /> },
  { path: '/alertas', label: 'Alertas', icon: Siren, roles: STAFF, element: <AlertsPage /> },
];

// El Ciudadano no tiene panel: su página de inicio es la primera ruta que tenga permitida.
export const homeFor = (role) => ROUTES.find((r) => r.roles.includes(role))?.path ?? '/';
