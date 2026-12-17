// Piezas de interfaz compartidas por todas las pantallas.
export const RISK_COLOR = {
  Bajo: 'var(--riesgo-bajo)',
  Moderado: 'var(--riesgo-moderado)',
  Alto: 'var(--riesgo-alto)',
  Extremo: 'var(--riesgo-extremo)',
  'Sin datos': 'var(--riesgo-sin)',
};

export const SEVERITY_COLOR = {
  Baja: 'var(--riesgo-bajo)',
  Media: 'var(--riesgo-moderado)',
  Alta: 'var(--riesgo-alto)',
  Crítica: 'var(--riesgo-extremo)',
};

export const STATUS_COLOR = {
  Activo: 'var(--riesgo-bajo)',
  Mantenimiento: 'var(--riesgo-moderado)',
  Inactivo: 'var(--riesgo-sin)',
  Válida: 'var(--riesgo-bajo)',
  Inconsistente: 'var(--riesgo-moderado)',
  Descartada: 'var(--riesgo-extremo)',
  Pendiente: 'var(--riesgo-alto)',
  Confirmada: 'var(--riesgo-extremo)',
  Confirmado: 'var(--riesgo-alto)',
  'En atención': 'var(--riesgo-moderado)',
  Controlado: 'var(--laguna)',
  Liquidado: 'var(--riesgo-bajo)',
  Cerrado: 'var(--riesgo-sin)',
};

export function Chip({ children, color }) {
  return (
    <span className="chip" style={{ '--dot': color || STATUS_COLOR[children] || SEVERITY_COLOR[children] }}>
      {children}
    </span>
  );
}

export function Panel({ title, hint, actions, children, className = '' }) {
  return (
    <section className={`panel ${className}`}>
      {(title || actions) && (
        <div className="panel-head">
          <div>
            {title && <h2>{title}</h2>}
            {hint && <p>{hint}</p>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export function PageHead({ title, description, children }) {
  return (
    <header className="page-head">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {children && <div className="row">{children}</div>}
    </header>
  );
}

export function Note({ kind = 'info', children }) {
  if (!children) return null;
  return (
    <div className={`note ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      {children}
    </div>
  );
}

export function Field({ label, hint, children, htmlFor }) {
  return (
    <div className="field">
      <label htmlFor={htmlFor}>{label}</label>
      {children}
      {hint && <small>{hint}</small>}
    </div>
  );
}

export function Empty({ children }) {
  return <div className="empty">{children}</div>;
}

export function Dialog({ title, onClose, children }) {
  return (
    <div className="backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="dialog" role="dialog" aria-modal="true" aria-label={title}>
        <div className="panel-head" style={{ marginBottom: 0 }}>
          <h2>{title}</h2>
          <button className="btn quiet small" onClick={onClose}>Cerrar</button>
        </div>
        {children}
      </div>
    </div>
  );
}
