import { FormEvent, useState } from 'react'
import { ShieldCheck, UserPlus, Users } from 'lucide-react'
import { api, AuditLogItem, UserItem } from '../api/client'

interface UsersAuditViewProps {
  token: string
  isAdmin: boolean
  users: UserItem[]
  auditLogs: AuditLogItem[]
  onUpdated: () => Promise<void>
  onNotify: (msg: string) => void
  onError: (msg: string) => void
}

export function UsersAuditView({
  token,
  isAdmin,
  users,
  auditLogs,
  onUpdated,
  onNotify,
  onError,
}: UsersAuditViewProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<'admin' | 'editor' | 'viewer'>('editor')
  const [logFilter, setLogFilter] = useState('')

  async function handleCreateUser(e: FormEvent) {
    e.preventDefault()
    try {
      await api.createUser(token, { email, password, role })
      setEmail('')
      setPassword('')
      await onUpdated()
      onNotify('Usuario creado en el workspace.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al crear usuario')
    }
  }

  const filteredLogs = auditLogs.filter(
    (l) =>
      l.action.toLowerCase().includes(logFilter.toLowerCase()) ||
      l.resource_type.toLowerCase().includes(logFilter.toLowerCase())
  )

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
        <Users size={22} color="#a855f7" /> Equipo, Roles RBAC y Auditoría
      </h2>

      {isAdmin ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
          <form onSubmit={handleCreateUser} className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 12 }}>
            <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 8 }}>
              <UserPlus size={16} color="#a855f7" /> Invitar / Crear Usuario
            </div>
            <input
              className="input-dark"
              type="email"
              placeholder="usuario@empresa.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <input
              className="input-dark"
              type="password"
              placeholder="Contraseña (mín. 8 caracteres)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            <select
              className="input-dark"
              value={role}
              onChange={(e) => setRole(e.target.value as 'admin' | 'editor' | 'viewer')}
            >
              <option value="editor">EDITOR (subir, crear carpetas, sincronizar)</option>
              <option value="viewer">VIEWER (solo lectura y búsqueda)</option>
              <option value="admin">ADMIN (control total y auditoría)</option>
            </select>
            <button type="submit" className="btn-primary" style={{ padding: '10px 14px' }}>
              Crear Usuario
            </button>
          </form>

          <div className="glass-panel" style={{ padding: 20, borderRadius: 14 }}>
            <div style={{ fontWeight: 600, marginBottom: 12 }}>Miembros del Workspace ({users.length})</div>
            <div style={{ display: 'grid', gap: 8 }}>
              {users.map((u) => (
                <div key={u.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '10px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.03)', fontSize: 13 }}>
                  <span>{u.email}</span>
                  <span style={{ color: '#c084fc', fontWeight: 600 }}>{u.role.toUpperCase()}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      ) : (
        <div className="glass-panel" style={{ padding: 16, borderRadius: 12, color: '#94a3b8' }}>
          Solo usuarios con rol <strong>ADMIN</strong> pueden gestionar miembros y consultar el log de auditoría.
        </div>
      )}

      {isAdmin && (
        <div className="glass-panel" style={{ padding: 20, borderRadius: 14 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, marginBottom: 14, flexWrap: 'wrap' }}>
            <div style={{ fontWeight: 600, display: 'flex', alignItems: 'center', gap: 8 }}>
              <ShieldCheck size={16} color="#10b981" /> Bitácora de Auditoría ({filteredLogs.length})
            </div>
            <input
              className="input-dark"
              style={{ maxWidth: 260 }}
              placeholder="Filtrar por acción o recurso..."
              value={logFilter}
              onChange={(e) => setLogFilter(e.target.value)}
            />
          </div>
          <div style={{ display: 'grid', gap: 8, maxHeight: 320, overflowY: 'auto' }}>
            {filteredLogs.map((log) => (
              <div key={log.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '9px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.025)', fontSize: 13 }}>
                <span>
                  <strong>{log.action}</strong> • {log.resource_type} ({log.resource_id.slice(0, 8)}…)
                </span>
                <span style={{ color: '#8f9cae' }}>{new Date(log.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
