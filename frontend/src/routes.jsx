// Registro de pantallas: cada entrada crea la ruta y su acceso en el menú lateral.

export const STAFF = ['Administrador', 'Coordinador', 'Analista', 'Brigadista', 'Operador de dron'];
export const EVERYONE = [...STAFF, 'Ciudadano'];

export const ROUTES = [
];

// El Ciudadano no tiene panel: su página de inicio es la primera ruta que tenga permitida.
export const homeFor = (role) => ROUTES.find((r) => r.roles.includes(role))?.path ?? '/';
