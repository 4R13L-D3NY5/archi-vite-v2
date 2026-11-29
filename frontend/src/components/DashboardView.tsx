import { Cloud, Database, FileText, Folder, ShieldCheck, Sparkles } from 'lucide-react'
import { AuditLogItem, DocumentItem, FolderItem, IntegrationItem } from '../api/client'

interface DashboardViewProps {
  documents: DocumentItem[]
  folders: FolderItem[]
  integrations: IntegrationItem[]
  auditLogs: AuditLogItem[]
  onNavigate: (tab: 'hierarchy' | 'search' | 'integrations' | 'team') => void
}

export function DashboardView({
  documents,
  folders,
  integrations,
  auditLogs,
  onNavigate,
}: DashboardViewProps) {
  const totalBytes = documents.reduce((acc, d) => acc + d.size_bytes, 0)
  const totalMb = (totalBytes / (1024 * 1024)).toFixed(2)
  const bySource = {
    local: documents.filter((d) => d.source === 'local').length,
    google_drive: documents.filter((d) => d.source === 'google_drive').length,
    external_dms: documents.filter((d) => d.source === 'external_dms').length,
  }

  const cards = [
    { label: 'Documentos Totales', value: documents.length, icon: FileText, color: '#a855f7' },
    { label: 'Carpetas Activas', value: folders.length, icon: Folder, color: '#6366f1' },
    { label: 'Conectores DMS', value: integrations.length, icon: Cloud, color: '#06b6d4' },
    { label: 'Almacenamiento (MB)', value: totalMb, icon: Database, color: '#10b981' },
  ]

  return (
    <div style={{ display: 'grid', gap: 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 24 }}>Panel Ejecutivo</h2>
          <p style={{ margin: '4px 0 0', color: '#8f9cae', fontSize: 14 }}>
            Estado del repositorio multi-tenant, integraciones externas e indexación IA.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button className="btn-ghost" style={{ padding: '9px 14px', display: 'flex', alignItems: 'center', gap: 6 }} onClick={() => onNavigate('hierarchy')}>
            <Folder size={16} /> Explorar Jerarquías
          </button>
          <button className="btn-primary" style={{ padding: '9px 14px', display: 'flex', alignItems: 'center', gap: 6 }} onClick={() => onNavigate('search')}>
            <Sparkles size={16} /> Búsqueda IA
          </button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 16 }}>
        {cards.map((c) => {
          const Icon = c.icon
          return (
            <div key={c.label} className="glass-card" style={{ padding: 20 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                <span style={{ fontSize: 13, color: '#8f9cae' }}>{c.label}</span>
                <Icon size={18} color={c.color} />
              </div>
              <div style={{ fontSize: 28, fontWeight: 700 }}>{c.value}</div>
            </div>
          )
        })}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 16 }}>
        <div className="glass-panel" style={{ borderRadius: 14, padding: 20 }}>
          <h3 style={{ margin: '0 0 14px', fontSize: 16 }}>Origen de Documentos</h3>
          <div style={{ display: 'grid', gap: 10 }}>
            {[
              ['Subida Local', bySource.local, '#a855f7'],
              ['Google Drive', bySource.google_drive, '#38bdf8'],
              ['DMS Externo (WebDAV)', bySource.external_dms, '#10b981'],
            ].map(([label, count, color]) => (
              <div key={String(label)} style={{ display: 'flex', justifyContent: 'space-between', padding: '10px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.03)' }}>
                <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <span style={{ width: 8, height: 8, borderRadius: '50%', background: String(color) }} />
                  {label}
                </span>
                <strong>{count}</strong>
              </div>
            ))}
          </div>
        </div>

        <div className="glass-panel" style={{ borderRadius: 14, padding: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <h3 style={{ margin: 0, fontSize: 16 }}>Actividad Reciente</h3>
            <ShieldCheck size={16} color="#a855f7" />
          </div>
          <div style={{ display: 'grid', gap: 8 }}>
            {auditLogs.slice(0, 5).map((log) => (
              <div key={log.id} style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, padding: '8px 10px', borderRadius: 8, background: 'rgba(255,255,255,0.025)' }}>
                <span><strong>{log.action}</strong> ({log.resource_type})</span>
                <span style={{ color: '#8f9cae' }}>{new Date(log.created_at).toLocaleTimeString()}</span>
              </div>
            ))}
            {auditLogs.length === 0 && (
              <div style={{ color: '#8f9cae', fontSize: 13 }}>Sin eventos de auditoría todavía.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
