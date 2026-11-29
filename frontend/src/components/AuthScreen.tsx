import { FormEvent, useState } from 'react'
import { Layers, Lock, Sparkles } from 'lucide-react'
import { api, AuthResponse } from '../api/client'

interface AuthScreenProps {
  onSuccess: (session: AuthResponse, tenantSlug: string, email: string) => void
}

export function AuthScreen({ onSuccess }: AuthScreenProps) {
  const [mode, setMode] = useState<'login' | 'register'>('register')
  const [tenantName, setTenantName] = useState('Acme Corp')
  const [tenantSlug, setTenantSlug] = useState('acme')
  const [email, setEmail] = useState('admin@acme.com')
  const [password, setPassword] = useState('strong-password-123')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      const res =
        mode === 'register'
          ? await api.registerTenant({
              tenant_name: tenantName,
              tenant_slug: tenantSlug,
              admin_email: email,
              admin_password: password,
            })
          : await api.login({ tenant_slug: tenantSlug, email, password })
      onSuccess(res, tenantSlug, email)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ width: '100%', display: 'grid', placeItems: 'center', padding: 24 }}>
      <div className="glass-panel" style={{ width: '100%', maxWidth: 440, borderRadius: 18, padding: 32 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 8 }}>
          <div
            style={{
              width: 42,
              height: 42,
              borderRadius: 12,
              display: 'grid',
              placeItems: 'center',
              background: 'linear-gradient(135deg, #a855f7, #6366f1)',
              boxShadow: '0 0 20px rgba(168, 85, 247, 0.5)',
            }}
          >
            <Layers size={22} color="#fff" />
          </div>
          <div>
            <h1 style={{ margin: 0, fontSize: 22, fontWeight: 700 }}>Archi-vite v2</h1>
            <div style={{ fontSize: 12, color: '#94a3b8', display: 'flex', alignItems: 'center', gap: 4 }}>
              <Sparkles size={12} color="#a855f7" /> Commercial DMS • Multi-Tenant • AI RAG
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8, margin: '22px 0 18px', padding: 4, borderRadius: 10, background: 'rgba(255,255,255,0.03)' }}>
          <button
            type="button"
            onClick={() => setMode('register')}
            className={mode === 'register' ? 'btn-primary' : 'btn-ghost'}
            style={{ flex: 1, padding: '8px 12px', border: 'none' }}
          >
            Crear Workspace
          </button>
          <button
            type="button"
            onClick={() => setMode('login')}
            className={mode === 'login' ? 'btn-primary' : 'btn-ghost'}
            style={{ flex: 1, padding: '8px 12px', border: 'none' }}
          >
            Iniciar Sesión
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'grid', gap: 12 }}>
          {mode === 'register' && (
            <div>
              <label style={{ display: 'block', fontSize: 12, color: '#94a3b8', marginBottom: 4 }}>
                Organización
              </label>
              <input
                className="input-dark"
                value={tenantName}
                onChange={(e) => setTenantName(e.target.value)}
                placeholder="Acme Corp"
                required
              />
            </div>
          )}

          <div>
            <label style={{ display: 'block', fontSize: 12, color: '#94a3b8', marginBottom: 4 }}>
              Workspace Slug
            </label>
            <input
              className="input-dark"
              value={tenantSlug}
              onChange={(e) => setTenantSlug(e.target.value)}
              placeholder="acme"
              required
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 12, color: '#94a3b8', marginBottom: 4 }}>
              Email Corporativo
            </label>
            <input
              className="input-dark"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="admin@acme.com"
              required
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: 12, color: '#94a3b8', marginBottom: 4 }}>
              Contraseña
            </label>
            <input
              className="input-dark"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              required
            />
          </div>

          {error && (
            <div style={{ padding: 10, borderRadius: 8, background: 'rgba(239,68,68,0.15)', border: '1px solid rgba(239,68,68,0.4)', color: '#fca5a5', fontSize: 13 }}>
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="btn-primary"
            style={{ marginTop: 6, padding: '11px 16px', display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 8 }}
          >
            <Lock size={16} />
            {loading ? 'Procesando...' : mode === 'register' ? 'Crear Workspace y Entrar' : 'Ingresar'}
          </button>
        </form>
      </div>
    </div>
  )
}
