// HU-28: gestión de usuarios, roles y permisos (solo Administrador).
import { useEffect, useState } from 'react';
import { api, timeAgo } from '../api.js';
import { useAuth } from '../auth.jsx';
import { Chip, Field, Note, PageHead, Panel } from '../components/ui.jsx';

const EMPTY = { fullName: '', email: '', role: 'Brigadista', password: '' };

export default function UsersPage() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [form, setForm] = useState(EMPTY);
  const [message, setMessage] = useState({ kind: 'ok', text: '' });
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const load = () => api('/users').then((d) => setUsers(d.items));
  useEffect(() => {
    load();
    api('/users/roles').then((d) => setRoles(d.items));
  }, []);

  async function create(e) {
    e.preventDefault();
    try {
      const { item } = await api('/users', { method: 'POST', body: form });
      setMessage({ kind: 'ok', text: `Usuario ${item.email} creado con rol ${item.role}.` });
      setForm(EMPTY);
      load();
    } catch (err) {
      setMessage({ kind: 'error', text: err.message });
    }
  }

  async function update(u, body, text) {
    try {
      await api(`/users/${u.id}`, { method: 'PATCH', body });
      setMessage({ kind: 'ok', text });
      load();
    } catch (err) {
      setMessage({ kind: 'error', text: err.message });
    }
  }

  return (
    <>
      <PageHead title="Usuarios y roles" description="Cada rol ve solo las pantallas y acciones que le corresponden. Los cambios quedan en la auditoría." />
      <Note kind={message.kind}>{message.text}</Note>
      <Panel title="Nueva cuenta">
        <form className="form-grid" onSubmit={create} noValidate>
          <Field label="Nombre completo" htmlFor="ufn"><input id="ufn" value={form.fullName} onChange={set('fullName')} /></Field>
          <Field label="Correo" htmlFor="uem"><input id="uem" type="email" value={form.email} onChange={set('email')} /></Field>
          <Field label="Rol" htmlFor="uro">
            <select id="uro" value={form.role} onChange={set('role')}>{roles.map((r) => <option key={r}>{r}</option>)}</select>
          </Field>
          <Field label="Contraseña inicial" htmlFor="upw" hint="Mínimo 8 caracteres.">
            <input id="upw" type="password" autoComplete="new-password" value={form.password} onChange={set('password')} />
          </Field>
          <div className="field" style={{ justifyContent: 'flex-end' }}><button className="btn" type="submit">Crear cuenta</button></div>
        </form>
      </Panel>
      <Panel>
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Persona</th><th>Rol</th><th>Estado</th><th>Último ingreso</th><th /></tr></thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id}>
                  <td><b>{u.fullName}</b><br /><span className="muted">{u.email}</span></td>
                  <td>
                    <select className="input" value={u.role} disabled={u.id === me.id} aria-label={`Rol de ${u.fullName}`}
                      onChange={(e) => update(u, { role: e.target.value }, `${u.fullName} ahora es ${e.target.value}.`)}>
                      {roles.map((r) => <option key={r}>{r}</option>)}
                    </select>
                  </td>
                  <td><Chip color={u.isActive ? 'var(--riesgo-bajo)' : 'var(--riesgo-sin)'}>{u.isActive ? 'Activa' : 'Desactivada'}</Chip></td>
                  <td>{u.lastLoginAt ? timeAgo(u.lastLoginAt) : 'Nunca'}</td>
                  <td>
                    {u.id !== me.id && (
                      <button className="btn small quiet" onClick={() => update(u, { isActive: !u.isActive }, `Cuenta de ${u.fullName} ${u.isActive ? 'desactivada' : 'activada'}.`)}>
                        {u.isActive ? 'Desactivar' : 'Activar'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </>
  );
}
