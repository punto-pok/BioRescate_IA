// Registro de pantallas: cada entrada crea la ruta y su acceso en el menú lateral.
import { LayoutDashboard, Map } from 'lucide-react';
import DashboardPage from './pages/DashboardPage.jsx';
import MapPage from './pages/MapPage.jsx';

export const STAFF = ['Administrador', 'Coordinador', 'Analista', 'Brigadista', 'Operador de dron'];
export const EVERYONE = [...STAFF, 'Ciudadano'];

export const ROUTES = [
  { path: '/', label: 'Panel', icon: LayoutDashboard, roles: STAFF, element: <DashboardPage /> },
  { path: '/mapa', label: 'Mapa', icon: Map, roles: EVERYONE, element: <MapPage /> },
];

// El Ciudadano no tiene panel: su página de inicio es la primera ruta que tenga permitida.
export const homeFor = (role) => ROUTES.find((r) => r.roles.includes(role))?.path ?? '/';
