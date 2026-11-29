import { AlertTriangle, CheckCircle2, Clock } from 'lucide-react'
import { DocumentItem, FolderItem } from '../api/client'

interface RetentionAlertsViewProps {
  folders: FolderItem[]
  documents: DocumentItem[]
}

export function RetentionAlertsView({ folders, documents }: RetentionAlertsViewProps) {
  const foldersWithRetention = folders.filter((f) => (f.retention_months ?? 0) > 0)
  const docsWithRetention = documents.filter((d) => (d.retention_months ?? 0) > 0)

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <div>
        <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
          <AlertTriangle size={22} color="#ef4444" /> Alertas de Retención Documental
        </h2>
        <p style={{ margin: '4px 0 0', color: '#8f9cae', fontSize: 14 }}>
          Control de plazos de conservación y transferencia documental por carpeta y archivo.
        </p>
      </div>

      <div className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 12 }}>
        <div style={{ fontWeight: 600 }}>Políticas Activas ({foldersWithRetention.length + docsWithRetention.length})</div>
        {foldersWithRetention.map((f) => (
          <div key={f.id} className="glass-card" style={{ padding: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <Clock size={16} color="#f59e0b" />
              <div>
                <div style={{ fontWeight: 600 }}>{f.name}</div>
                <div style={{ fontSize: 12, color: '#8f9cae' }}>
                  Carpeta {f.is_physical_location ? '• Ubicación Física' : ''}
                </div>
              </div>
            </div>
            <span style={{ fontSize: 12, padding: '4px 10px', borderRadius: 999, background: 'rgba(245,158,11,0.15)', color: '#fcd34d' }}>
              Retención: {f.retention_months} meses
            </span>
          </div>
        ))}
        {foldersWithRetention.length === 0 && docsWithRetention.length === 0 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#10b981', fontSize: 14 }}>
            <CheckCircle2 size={18} /> Sin vencimientos pendientes. Podés asignar meses de retención desde Importación CSV/Excel o en carpetas.
          </div>
        )}
      </div>
    </div>
  )
}
