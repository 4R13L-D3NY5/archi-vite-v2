import { useState } from 'react'
import { Database, HelpCircle, Save } from 'lucide-react'
import { api, BackupItem } from '../api/client'

interface BackupsAndGuideViewProps {
  token: string
  isAdmin: boolean
  backups: BackupItem[]
  onUpdated: () => Promise<void>
  onNotify: (msg: string) => void
  onError: (msg: string) => void
}

const GUIDE_SECTIONS = [
  ['jerarquias', 'Jerarquías y Ubicación Física', 'Creá carpetas con retención documental en meses, marcá ubicaciones físicas, explorá el árbol D3 interactivo y previsualizá PDFs/imágenes o generá códigos QR.'],
  ['workflow', 'Workflow de Estados', 'Definí estados secuenciales (ej. Borrador → Revisión → Aprobado) y transiciones permitidas para controlar el ciclo de vida documental.'],
  ['ia', 'IA Semántica (pgvector RAG)', 'Cada documento subido se procesa de forma asíncrona en Redis + Worker para extraer texto, generar embeddings y permitir búsqueda conceptual.'],
  ['dms', 'Google Drive y DMS Externos', 'Conectá cuentas por organización sobre DmsProviderPort y ejecutá sincronizaciones incrementales con cursor persistido en PostgreSQL.'],
] as const

export function BackupsAndGuideView({
  token,
  isAdmin,
  backups,
  onUpdated,
  onNotify,
  onError,
}: BackupsAndGuideViewProps) {
  const [backupType, setBackupType] = useState<'full' | 'incremental'>('full')
  const [guideTab, setGuideTab] = useState<string>('jerarquias')

  async function handleBackup() {
    try {
      const rec = await api.createBackup(token, backupType)
      await onUpdated()
      onNotify(`Backup ${rec.backup_type} generado (${rec.size_bytes} bytes).`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al generar backup')
    }
  }

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
        <Database size={22} color="#a855f7" /> Copias de Seguridad y Guía del Sistema
      </h2>

      {isAdmin && (
        <div className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 14 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <strong>Respaldo del Workspace (Snapshot JSON)</strong>
            <div style={{ display: 'flex', gap: 10 }}>
              <select className="input-dark" style={{ width: 160 }} value={backupType} onChange={(e) => setBackupType(e.target.value as 'full' | 'incremental')}>
                <option value="full">Total (Full)</option>
                <option value="incremental">Incremental</option>
              </select>
              <button type="button" className="btn-primary" style={{ padding: '8px 14px', display: 'flex', alignItems: 'center', gap: 6 }} onClick={handleBackup}>
                <Save size={15} /> Generar Backup
              </button>
            </div>
          </div>
          <div style={{ display: 'grid', gap: 8 }}>
            {backups.map((b) => (
              <div key={b.id} style={{ display: 'flex', justifyContent: 'space-between', padding: '9px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.03)', fontSize: 13 }}>
                <span><strong>{b.backup_type.toUpperCase()}</strong> • {b.status} • {b.size_bytes} bytes</span>
                <span style={{ color: '#8f9cae' }}>{new Date(b.created_at).toLocaleString()}</span>
              </div>
            ))}
            {backups.length === 0 && <div style={{ color: '#8f9cae', fontSize: 13 }}>No hay respaldos generados todavía.</div>}
          </div>
        </div>
      )}

      <div className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 14 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
          <HelpCircle size={18} color="#38bdf8" /> Guía Rápida de Archi-vite v2
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {GUIDE_SECTIONS.map(([id, title]) => (
            <button key={id} type="button" onClick={() => setGuideTab(id)} className={guideTab === id ? 'btn-primary' : 'btn-ghost'} style={{ padding: '7px 12px', fontSize: 13 }}>
              {title}
            </button>
          ))}
        </div>
        {GUIDE_SECTIONS.filter(([id]) => id === guideTab).map(([id, title, body]) => (
          <div key={id} className="glass-card" style={{ padding: 16 }}>
            <div style={{ fontWeight: 600, marginBottom: 6 }}>{title}</div>
            <p style={{ margin: 0, fontSize: 14, color: '#cbd5e1' }}>{body}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
