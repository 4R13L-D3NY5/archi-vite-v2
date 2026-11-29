import { FormEvent, useState } from 'react'
import { Cloud, RefreshCw } from 'lucide-react'
import { api, IntegrationItem } from '../api/client'

interface IntegrationsViewProps {
  token: string
  integrations: IntegrationItem[]
  onUpdated: () => Promise<void>
  onNotify: (msg: string) => void
  onError: (msg: string) => void
}

export function IntegrationsView({
  token,
  integrations,
  onUpdated,
  onNotify,
  onError,
}: IntegrationsViewProps) {
  const [driveToken, setDriveToken] = useState('')
  const [webdavUrl, setWebdavUrl] = useState('')
  const [webdavToken, setWebdavToken] = useState('')
  const [syncing, setSyncing] = useState<string | null>(null)

  async function handleConnectDrive(e: FormEvent) {
    e.preventDefault()
    try {
      await api.connectIntegration(token, 'google_drive', { access_token: driveToken })
      setDriveToken('')
      await onUpdated()
      onNotify('Google Drive conectado correctamente.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al conectar Google Drive')
    }
  }

  async function handleConnectWebdav(e: FormEvent) {
    e.preventDefault()
    try {
      await api.connectIntegration(token, 'external_dms', {
        access_token: webdavToken,
        base_url: webdavUrl,
      })
      setWebdavToken('')
      await onUpdated()
      onNotify('DMS externo WebDAV conectado correctamente.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al conectar WebDAV')
    }
  }

  async function handleSync(provider: 'google_drive' | 'external_dms') {
    setSyncing(provider)
    try {
      const res = await api.syncIntegration(token, provider)
      await onUpdated()
      onNotify(`Sincronizados ${res.synced_count} documento(s) desde ${provider}.`)
    } catch (err) {
      onError(err instanceof Error ? err.message : `Error al sincronizar ${provider}`)
    } finally {
      setSyncing(null)
    }
  }

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <div>
        <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
          <Cloud size={22} color="#38bdf8" /> Conectores Externos (Google Drive & DMS)
        </h2>
        <p style={{ margin: '4px 0 0', color: '#8f9cae', fontSize: 14 }}>
          Conectá proveedores externos sobre el puerto hexagonal <code>DmsProviderPort</code> y sincronizá documentos de forma incremental.
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
        <form onSubmit={handleConnectDrive} className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 12 }}>
          <div style={{ fontWeight: 600, fontSize: 16 }}>Google Drive (API v3)</div>
          <input
            className="input-dark"
            placeholder="OAuth2 Access Token"
            value={driveToken}
            onChange={(e) => setDriveToken(e.target.value)}
            required
          />
          <button type="submit" className="btn-primary" style={{ padding: '10px 14px' }}>
            Guardar Conector Drive
          </button>
        </form>

        <form onSubmit={handleConnectWebdav} className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 12 }}>
          <div style={{ fontWeight: 600, fontSize: 16 }}>Nextcloud / WebDAV DMS</div>
          <input
            className="input-dark"
            placeholder="https://cloud.empresa.com/remote.php/dav/files/usuario"
            value={webdavUrl}
            onChange={(e) => setWebdavUrl(e.target.value)}
            required
          />
          <input
            className="input-dark"
            placeholder="Bearer Token"
            value={webdavToken}
            onChange={(e) => setWebdavToken(e.target.value)}
            required
          />
          <button type="submit" className="btn-primary" style={{ padding: '10px 14px' }}>
            Guardar Conector WebDAV
          </button>
        </form>
      </div>

      <div className="glass-panel" style={{ padding: 20, borderRadius: 14 }}>
        <h3 style={{ margin: '0 0 14px', fontSize: 16 }}>Integraciones Activas ({integrations.length})</h3>
        <div style={{ display: 'grid', gap: 10 }}>
          {integrations.map((item) => (
            <div key={item.id} className="glass-card" style={{ padding: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
              <div>
                <div style={{ fontWeight: 600 }}>{item.provider}</div>
                <div style={{ fontSize: 12, color: '#8f9cae' }}>
                  Cursor: {item.sync_cursor || 'inicial'} {item.base_url ? `• ${item.base_url}` : ''}
                </div>
              </div>
              <button
                type="button"
                disabled={syncing === item.provider}
                onClick={() => handleSync(item.provider)}
                className="btn-ghost"
                style={{ padding: '8px 14px', display: 'flex', alignItems: 'center', gap: 6 }}
              >
                <RefreshCw size={14} />
                {syncing === item.provider ? 'Sincronizando...' : 'Sincronizar Ahora'}
              </button>
            </div>
          ))}
          {integrations.length === 0 && (
            <div style={{ color: '#8f9cae', fontSize: 13 }}>No hay conectores configurados todavía.</div>
          )}
        </div>
      </div>
    </div>
  )
}
