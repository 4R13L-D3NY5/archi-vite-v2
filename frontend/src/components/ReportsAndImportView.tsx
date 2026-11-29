import { useMemo, useRef, useState } from 'react'
import { FileDown, FileSpreadsheet, Upload } from 'lucide-react'
import { api, DocumentItem, WorkflowStateItem } from '../api/client'

interface ReportsAndImportViewProps {
  token: string
  canEdit: boolean
  documents: DocumentItem[]
  states: WorkflowStateItem[]
  onUpdated: () => Promise<void>
  onNotify: (msg: string) => void
  onError: (msg: string) => void
}

export function ReportsAndImportView({
  token,
  canEdit,
  documents,
  states,
  onUpdated,
  onNotify,
  onError,
}: ReportsAndImportViewProps) {
  const [filterSource, setFilterSource] = useState<'all' | 'local' | 'google_drive' | 'external_dms'>('all')
  const [filterState, setFilterState] = useState('all')
  const fileRef = useRef<HTMLInputElement>(null)

  const filtered = useMemo(
    () =>
      documents.filter((d) => {
        if (filterSource !== 'all' && d.source !== filterSource) return false
        if (filterState !== 'all' && d.state_id !== filterState) return false
        return true
      }),
    [documents, filterSource, filterState]
  )

  async function handleImport(file: File | undefined) {
    if (!file) return
    try {
      const res = await api.importStructure(token, file)
      await onUpdated()
      onNotify(`Importadas ${res.created_folders} carpeta(s) desde "${file.name}".`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al importar archivo')
    } finally {
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  function exportCsv() {
    const header = ['id', 'titulo', 'mime_type', 'bytes', 'origen', 'creado']
    const rows = filtered.map((d) => [
      d.id,
      `"${d.title.replace(/"/g, '""')}"`,
      d.mime_type,
      String(d.size_bytes),
      d.source,
      d.created_at,
    ])
    const csv = [header.join(','), ...rows.map((r) => r.join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'reporte_archivite_v2.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
        <FileSpreadsheet size={22} color="#10b981" /> Importación Excel/CSV y Reportes
      </h2>

      {canEdit && (
        <div className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
          <div>
            <div style={{ fontWeight: 600 }}>Importar Estructura Jerárquica (.xlsx / .csv)</div>
            <div style={{ fontSize: 12, color: '#8f9cae' }}>
              Columnas esperadas: <code>nombre, padre, retencion_meses, ubicacion_fisica</code>
            </div>
          </div>
          <div>
            <input ref={fileRef} type="file" accept=".xlsx,.csv" style={{ display: 'none' }} onChange={(e) => handleImport(e.target.files?.[0])} />
            <button type="button" className="btn-primary" style={{ padding: '9px 14px', display: 'flex', alignItems: 'center', gap: 6 }} onClick={() => fileRef.current?.click()}>
              <Upload size={15} /> Subir Excel / CSV
            </button>
          </div>
        </div>
      )}

      <div className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 14 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <select className="input-dark" style={{ width: 180 }} value={filterSource} onChange={(e) => setFilterSource(e.target.value as typeof filterSource)}>
              <option value="all">Todos los orígenes</option>
              <option value="local">Local</option>
              <option value="google_drive">Google Drive</option>
              <option value="external_dms">DMS Externo</option>
            </select>
            <select className="input-dark" style={{ width: 180 }} value={filterState} onChange={(e) => setFilterState(e.target.value)}>
              <option value="all">Todos los estados</option>
              {states.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </div>
          <button type="button" className="btn-ghost" style={{ padding: '8px 14px', display: 'flex', alignItems: 'center', gap: 6 }} onClick={exportCsv}>
            <FileDown size={15} /> Exportar CSV ({filtered.length})
          </button>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
            <thead>
              <tr style={{ textAlign: 'left', color: '#8f9cae', borderBottom: '1px solid rgba(255,255,255,0.08)' }}>
                <th style={{ padding: 10 }}>Documento</th>
                <th style={{ padding: 10 }}>Tipo</th>
                <th style={{ padding: 10 }}>Tamaño</th>
                <th style={{ padding: 10 }}>Origen</th>
                <th style={{ padding: 10 }}>Fecha</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((d) => (
                <tr key={d.id} style={{ borderBottom: '1px solid rgba(255,255,255,0.04)' }}>
                  <td style={{ padding: 10, fontWeight: 500 }}>{d.title}</td>
                  <td style={{ padding: 10, color: '#94a3b8' }}>{d.mime_type}</td>
                  <td style={{ padding: 10 }}>{d.size_bytes} B</td>
                  <td style={{ padding: 10 }}>{d.source}</td>
                  <td style={{ padding: 10, color: '#94a3b8' }}>{new Date(d.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
