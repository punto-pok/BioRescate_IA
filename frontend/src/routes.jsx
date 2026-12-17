// Registro de pantallas: cada entrada crea la ruta y su acceso en el menú lateral.
import { LayoutDashboard, Map, Siren, Flame, RadioTower, ClipboardList, Users, ScrollText, SlidersHorizontal } from 'lucide-react';
import DashboardPage from './pages/DashboardPage.jsx';
import MapPage from './pages/MapPage.jsx';
import AlertsPage from './pages/AlertsPage.jsx';
import ReportPage from './pages/ReportPage.jsx';
import SensorsPage from './pages/SensorsPage.jsx';
import IncidentsPage from './pages/IncidentsPage.jsx';
import UsersPage from './pages/UsersPage.jsx';
import AuditPage from './pages/AuditPage.jsx';
import ZonesPage from './pages/ZonesPage.jsx';

export const STAFF = ['Administrador', 'Coordinador', 'Analista', 'Brigadista', 'Rescatista'];
export const EVERYONE = [...STAFF, 'Ciudadano'];
const REPORTERS = ['Administrador', 'Coordinador', 'Brigadista', 'Rescatista', 'Ciudadano'];
const ADMIN = ['Administrador'];
const ZONE_ROLES = ['Administrador', 'Coordinador', 'Analista'];

export const ROUTES = [
  { path: '/', label: 'Panel', icon: LayoutDashboard, roles: STAFF, element: <DashboardPage /> },
  { path: '/mapa', label: 'Mapa', icon: Map, roles: EVERYONE, element: <MapPage /> },
  { path: '/alertas', label: 'Alertas', icon: Siren, roles: STAFF, element: <AlertsPage /> },
  { path: '/reportar', label: 'Reportar incendio', icon: Flame, roles: REPORTERS, element: <ReportPage /> },
  { path: '/sensores', label: 'Sensores', icon: RadioTower, roles: STAFF, element: <SensorsPage /> },
  { path: '/incidentes', label: 'Incidentes', icon: ClipboardList, roles: STAFF, element: <IncidentsPage /> },
  { path: '/usuarios', label: 'Usuarios', icon: Users, roles: ADMIN, element: <UsersPage /> },
  { path: '/auditoria', label: 'Auditoría', icon: ScrollText, roles: ADMIN, element: <AuditPage /> },
  { path: '/umbrales', label: 'Umbrales', icon: SlidersHorizontal, roles: ZONE_ROLES, element: <ZonesPage /> },
];

// El Ciudadano no tiene panel: su página de inicio es la primera ruta que tenga permitida.
export const homeFor = (role) => ROUTES.find((r) => r.roles.includes(role))?.path ?? '/';
