import { FormEvent, useState } from 'react'
import { Cloud, RefreshCw, Send, Webhook } from 'lucide-react'
import { api, IntegrationItem, WebhookDeliveryItem, WebhookSubscriptionItem } from '../api/client'

interface IntegrationsViewProps {
  token: string
  isAdmin: boolean
  integrations: IntegrationItem[]
  webhooks: WebhookSubscriptionItem[]
  deliveries: WebhookDeliveryItem[]
  onUpdated: () => Promise<void>
  onNotify: (msg: string) => void
  onError: (msg: string) => void
}

export function IntegrationsView({
  token,
  isAdmin,
  integrations,
  webhooks,
  deliveries,
  onUpdated,
  onNotify,
  onError,
}: IntegrationsViewProps) {
  const [driveToken, setDriveToken] = useState('')
  const [spSite, setSpSite] = useState('')
  const [spToken, setSpToken] = useState('')
  const [webdavUrl, setWebdavUrl] = useState('')
  const [webdavToken, setWebdavToken] = useState('')
  const [syncing, setSyncing] = useState<string | null>(null)

  const [whUrl, setWhUrl] = useState('')
  const [whSecret, setWhSecret] = useState('')
  const [whEvents, setWhEvents] = useState('document.uploaded, document.state_changed')

  async function handleConnectDrive(e: FormEvent) {
    e.preventDefault()
    try {
      await api.connectIntegration(token, 'google_drive', { access_token: driveToken })
      setDriveToken('')
      await onUpdated()
      onNotify('Google Drive conectado (token cifrado en reposo).')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al conectar Google Drive')
    }
  }

  async function handleConnectSharePoint(e: FormEvent) {
    e.preventDefault()
    try {
      await api.connectIntegration(token, 'sharepoint', {
        access_token: spToken,
        base_url: spSite || undefined,
      })
      setSpToken('')
      await onUpdated()
      onNotify('Microsoft SharePoint / OneDrive conectado.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al conectar SharePoint')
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
      onNotify('DMS externo WebDAV conectado.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al conectar WebDAV')
    }
  }

  async function handleSync(provider: 'google_drive' | 'sharepoint' | 'external_dms') {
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

  async function handleCreateWebhook(e: FormEvent) {
    e.preventDefault()
    try {
      const events = whEvents
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean)
      await api.createWebhook(token, { url: whUrl, secret: whSecret, events })
      setWhUrl('')
      setWhSecret('')
      await onUpdated()
      onNotify('Webhook HMAC-SHA256 registrado.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al registrar webhook')
    }
  }

  async function handleTestWebhook() {
    try {
      const res = await api.triggerTestWebhook(token, 'document.uploaded')
      await onUpdated()
      onNotify(`Evento de prueba enviado a ${res.length} webhook(s).`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al disparar webhook')
    }
  }

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <div>
        <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
          <Cloud size={22} color="#38bdf8" /> Conectores Externos y Webhooks Empresariales
        </h2>
        <p style={{ margin: '4px 0 0', color: '#8f9cae', fontSize: 14 }}>
          Google Drive, Microsoft SharePoint/OneDrive, WebDAV (tokens cifrados con Fernet) y Webhooks salientes HMAC-SHA256.
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 16 }}>
        <form onSubmit={handleConnectDrive} className="glass-panel" style={{ padding: 18, borderRadius: 14, display: 'grid', gap: 10 }}>
          <strong>Google Drive (API v3)</strong>
          <input className="input-dark" placeholder="OAuth2 Access Token" value={driveToken} onChange={(e) => setDriveToken(e.target.value)} required />
          <button type="submit" className="btn-primary" style={{ padding: '9px 14px' }}>Guardar Drive</button>
        </form>

        <form onSubmit={handleConnectSharePoint} className="glass-panel" style={{ padding: 18, borderRadius: 14, display: 'grid', gap: 10 }}>
          <strong>Microsoft SharePoint / OneDrive</strong>
          <input className="input-dark" placeholder="Site ID (vacío = OneDrive personal)" value={spSite} onChange={(e) => setSpSite(e.target.value)} />
          <input className="input-dark" placeholder="Microsoft Graph Access Token" value={spToken} onChange={(e) => setSpToken(e.target.value)} required />
          <button type="submit" className="btn-primary" style={{ padding: '9px 14px' }}>Guardar SharePoint</button>
        </form>

        <form onSubmit={handleConnectWebdav} className="glass-panel" style={{ padding: 18, borderRadius: 14, display: 'grid', gap: 10 }}>
          <strong>Nextcloud / WebDAV DMS</strong>
          <input className="input-dark" placeholder="https://cloud.empresa.com/remote.php/dav/files/user" value={webdavUrl} onChange={(e) => setWebdavUrl(e.target.value)} required />
          <input className="input-dark" placeholder="Bearer Token" value={webdavToken} onChange={(e) => setWebdavToken(e.target.value)} required />
          <button type="submit" className="btn-primary" style={{ padding: '9px 14px' }}>Guardar WebDAV</button>
        </form>
      </div>

      <div className="glass-panel" style={{ padding: 20, borderRadius: 14 }}>
        <h3 style={{ margin: '0 0 12px', fontSize: 16 }}>Integraciones Activas ({integrations.length})</h3>
        <div style={{ display: 'grid', gap: 10 }}>
          {integrations.map((item) => (
            <div key={item.id} className="glass-card" style={{ padding: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
              <div>
                <div style={{ fontWeight: 600 }}>{item.provider}</div>
                <div style={{ fontSize: 12, color: '#8f9cae' }}>
                  Cursor: {item.sync_cursor || 'inicial'} {item.base_url ? `• ${item.base_url}` : ''}
                </div>
              </div>
              <button type="button" disabled={syncing === item.provider} onClick={() => handleSync(item.provider)} className="btn-ghost" style={{ padding: '8px 14px', display: 'flex', alignItems: 'center', gap: 6 }}>
                <RefreshCw size={14} /> {syncing === item.provider ? 'Sincronizando...' : 'Sincronizar Ahora'}
              </button>
            </div>
          ))}
          {integrations.length === 0 && <div style={{ color: '#8f9cae', fontSize: 13 }}>Sin conectores configurados todavía.</div>}
        </div>
      </div>

      {isAdmin && (
        <div className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 14 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
              <Webhook size={18} color="#a855f7" /> Webhooks Salientes (n8n, Odoo, Slack)
            </div>
            {webhooks.length > 0 && (
              <button type="button" className="btn-ghost" style={{ padding: '7px 12px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 6 }} onClick={handleTestWebhook}>
                <Send size={13} /> Disparar Evento de Prueba
              </button>
            )}
          </div>

          <form onSubmit={handleCreateWebhook} style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1.5fr auto', gap: 8 }}>
            <input className="input-dark" placeholder="https://n8n.empresa.com/webhook/archivite" value={whUrl} onChange={(e) => setWhUrl(e.target.value)} required />
            <input className="input-dark" placeholder="HMAC Secret" value={whSecret} onChange={(e) => setWhSecret(e.target.value)} required />
            <input className="input-dark" placeholder="Eventos (* o separados por coma)" value={whEvents} onChange={(e) => setWhEvents(e.target.value)} />
            <button type="submit" className="btn-primary" style={{ padding: '9px 14px' }}>Agregar</button>
          </form>

          {webhooks.map((w) => (
            <div key={w.id} style={{ padding: '8px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.03)', fontSize: 13, display: 'flex', justifyContent: 'space-between' }}>
              <span><strong>{w.url}</strong></span>
              <span style={{ color: '#c084fc' }}>{w.events.join(', ')}</span>
            </div>
          ))}

          {deliveries.length > 0 && (
            <div style={{ display: 'grid', gap: 6 }}>
              <div style={{ fontSize: 12, color: '#8f9cae' }}>Últimas entregas ({deliveries.length})</div>
              {deliveries.slice(0, 5).map((d) => (
                <div key={d.id} style={{ padding: '6px 10px', borderRadius: 6, background: 'rgba(255,255,255,0.02)', fontSize: 12, display: 'flex', justifyContent: 'space-between' }}>
                  <span>{d.event} • HTTP {d.status_code}</span>
                  <span style={{ color: d.success ? '#6ee7b7' : '#fca5a5' }}>{d.success ? 'OK' : 'FALLÓ'}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
