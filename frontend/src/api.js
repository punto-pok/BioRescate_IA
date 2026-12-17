// Cliente de la API: agrega el token y maneja la sesión cerrada por inactividad (HU-45).
// background: true marca las consultas automáticas, que no cuentan como actividad del usuario.
const TOKEN_KEY = 'biorescate_token';

export const getToken = () => sessionStorage.getItem(TOKEN_KEY);
export const setToken = (token) =>
  token ? sessionStorage.setItem(TOKEN_KEY, token) : sessionStorage.removeItem(TOKEN_KEY);

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

const SESSION_CODES = ['SESSION_IDLE_TIMEOUT', 'SESSION_ENDED', 'SESSION_EXPIRED'];

export async function api(path, { method = 'GET', body, headers, background = false } = {}) {
  const token = getToken();
  const response = await fetch(`/api${path}`, {
    method,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(background ? { 'X-Background': '1' } : {}),
      ...headers,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));

  if (response.status === 401 && SESSION_CODES.includes(data.code)) {
    setToken(null);
    sessionStorage.removeItem('biorescate_user');
    sessionStorage.removeItem('biorescate_idle');
    const motivo = data.code === 'SESSION_IDLE_TIMEOUT' ? 'inactividad' : 'sesion';
    if (!window.location.pathname.startsWith('/ingresar')) {
      window.location.assign(`/ingresar?motivo=${motivo}`);
    }
  }
  if (!response.ok) {
    throw new ApiError(data.error || `Error ${response.status}`, response.status, data.code);
  }
  return data;
}

export function timeAgo(iso) {
  if (!iso) return 'sin datos';
  const seconds = Math.round((Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return 'hace un momento';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `hace ${minutes} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `hace ${hours} h`;
  return new Date(iso).toLocaleDateString('es-CO', { day: 'numeric', month: 'short' });
}

export const formatDateTime = (iso) =>
  iso ? new Date(iso).toLocaleString('es-CO', { dateStyle: 'medium', timeStyle: 'short' }) : '—';
