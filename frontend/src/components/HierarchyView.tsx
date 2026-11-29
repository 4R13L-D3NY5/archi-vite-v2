import { FormEvent, useMemo, useRef, useState } from 'react'
import Tree, { CustomNodeElementProps, RawNodeDatum } from 'react-d3-tree'
import {
  Copy,
  Eye,
  FileText,
  Folder as FolderIcon,
  FolderPlus,
  GitBranch,
  List,
  QrCode,
  Search,
  Sparkles,
  Upload,
  X,
} from 'lucide-react'
import { api, DocumentItem, FolderItem, WorkflowStateItem } from '../api/client'

interface HierarchyViewProps {
  token: string
  tenantSlug: string
  folders: FolderItem[]
  documents: DocumentItem[]
  workflowStates: WorkflowStateItem[]
  canEdit: boolean
  onUpdated: () => Promise<void>
  onPreview: (doc: DocumentItem) => void
  onNotify: (msg: string) => void
  onError: (msg: string) => void
}

function buildD3Tree(
  tenantSlug: string,
  folders: FolderItem[],
  documents: DocumentItem[]
): RawNodeDatum {
  const mapChildren = (parentId: string | null): RawNodeDatum[] => {
    const childFolders = folders
      .filter((f) => f.parent_id === parentId)
      .map((f) => ({
        name: f.name,
        attributes: { tipo: 'Carpeta', id: f.id },
        children: mapChildren(f.id),
      }))
    const childDocs = documents
      .filter((d) => d.folder_id === parentId)
      .map((d) => ({
        name: d.title,
        attributes: { tipo: d.source, id: d.id },
      }))
    return [...childFolders, ...childDocs]
  }

  return {
    name: tenantSlug || 'Workspace',
    attributes: { tipo: 'Raíz', id: 'root' },
    children: mapChildren(null),
  }
}

export function HierarchyView({
  token,
  tenantSlug,
  folders,
  documents,
  workflowStates,
  canEdit,
  onUpdated,
  onPreview,
  onNotify,
  onError,
}: HierarchyViewProps) {
  const [selectedFolderId, setSelectedFolderId] = useState<string | null>(null)
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null)
  const [viewMode, setViewMode] = useState<'graph' | 'compact'>('graph')
  const [newFolderName, setNewFolderName] = useState('')
  const [docSearch, setDocSearch] = useState('')
  const [sourceFilter, setSourceFilter] = useState<'all' | 'local' | 'google_drive' | 'external_dms'>('all')
  const [qrDoc, setQrDoc] = useState<DocumentItem | null>(null)
  const [indexingId, setIndexingId] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const treeData = useMemo(
    () => buildD3Tree(tenantSlug, folders, documents),
    [tenantSlug, folders, documents]
  )

  const renderCustomNode = ({ nodeDatum, toggleNode }: CustomNodeElementProps) => {
    const nodeId = nodeDatum.attributes?.id as string | undefined
    const tipo = nodeDatum.attributes?.tipo as string | undefined
    const isFolder = tipo === 'Carpeta' || tipo === 'Raíz'
    const isSelected =
      (tipo === 'Carpeta' && nodeId === selectedFolderId) ||
      (!isFolder && nodeId === selectedDoc?.id)
    const borderColor = isSelected ? '#c084fc' : isFolder ? 'rgba(168,85,247,0.45)' : 'rgba(56,189,248,0.45)'

    return (
      <g>
        <foreignObject width={230} height={74} x={-115} y={-37}>
          <div
            onClick={() => {
              if (tipo === 'Raíz') {
                setSelectedFolderId(null)
              } else if (tipo === 'Carpeta' && nodeId) {
                setSelectedFolderId(nodeId)
                toggleNode()
              } else if (nodeId) {
                const found = documents.find((d) => d.id === nodeId)
                if (found) setSelectedDoc(found)
              }
            }}
            style={{
              width: '100%',
              height: '100%',
              padding: '10px 13px',
              borderRadius: 12,
              background: '#0a0d17',
              border: `1.5px solid ${borderColor}`,
              boxShadow: isSelected ? '0 0 18px rgba(168, 85, 247, 0.45)' : '0 4px 12px rgba(0,0,0,0.4)',
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'space-between',
              cursor: 'pointer',
              userSelect: 'none',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, overflow: 'hidden' }}>
              {isFolder ? (
                <FolderIcon size={15} color="#c084fc" style={{ flexShrink: 0 }} />
              ) : (
                <FileText size={15} color="#38bdf8" style={{ flexShrink: 0 }} />
              )}
              <span
                style={{
                  color: '#f8fafc',
                  fontSize: 13,
                  fontWeight: 600,
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                }}
              >
                {nodeDatum.name}
              </span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span
                style={{
                  fontSize: 10,
                  padding: '2px 7px',
                  borderRadius: 999,
                  background: isFolder ? 'rgba(168,85,247,0.16)' : 'rgba(56,189,248,0.16)',
                  color: isFolder ? '#d8b4fe' : '#7dd3fc',
                  fontWeight: 600,
                }}
              >
                {tipo || 'Nodo'}
              </span>
              {nodeDatum.children && nodeDatum.children.length > 0 && (
                <span style={{ fontSize: 10, color: '#8f9cae' }}>
                  {nodeDatum.children.length} hijos
                </span>
              )}
            </div>
          </div>
        </foreignObject>
      </g>
    )
  }

  const visibleDocs = useMemo(
    () =>
      documents.filter((d) => {
        if (selectedFolderId !== null && d.folder_id !== selectedFolderId) return false
        if (sourceFilter !== 'all' && d.source !== sourceFilter) return false
        if (docSearch.trim() && !d.title.toLowerCase().includes(docSearch.toLowerCase())) {
          return false
        }
        return true
      }),
    [documents, selectedFolderId, sourceFilter, docSearch]
  )

  const selectedFolder = folders.find((f) => f.id === selectedFolderId) || null

  async function handleCreateFolder(e: FormEvent) {
    e.preventDefault()
    if (!newFolderName.trim()) return
    try {
      const created = await api.createFolder(token, newFolderName.trim(), selectedFolderId)
      setNewFolderName('')
      setSelectedFolderId(created.id)
      await onUpdated()
      onNotify(`Carpeta "${created.name}" creada.`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al crear carpeta')
    }
  }

  async function handleFileSelected(file: File | undefined) {
    if (!file) return
    try {
      await api.uploadDocument(token, file, selectedFolderId)
      await onUpdated()
      onNotify(`"${file.name}" subido y encolado para indexación IA.`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al subir archivo')
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  async function handleIndexNow(doc: DocumentItem) {
    setIndexingId(doc.id)
    try {
      const res = await api.indexDocument(token, doc.id)
      onNotify(`"${doc.title}" indexado (${res.chunks_indexed} fragmentos en pgvector).`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al indexar')
    } finally {
      setIndexingId(null)
    }
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '240px 1fr 290px', gap: 16, height: 'calc(100vh - 96px)' }}>
      {/* Left: Folder Hierarchy */}
      <div className="glass-panel" style={{ borderRadius: 14, padding: 14, display: 'flex', flexDirection: 'column', gap: 12, overflow: 'hidden' }}>
        <div style={{ fontWeight: 600, fontSize: 14 }}>Estructura de Carpetas</div>

        <button
          type="button"
          onClick={() => setSelectedFolderId(null)}
          className={selectedFolderId === null ? 'btn-primary' : 'btn-ghost'}
          style={{ padding: '8px 10px', textAlign: 'left', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}
        >
          <FolderIcon size={15} /> Todos ({documents.length})
        </button>

        <div style={{ flex: 1, overflowY: 'auto', display: 'grid', gap: 6, alignContent: 'start' }}>
          {folders.map((folder) => (
            <button
              key={folder.id}
              type="button"
              onClick={() => setSelectedFolderId(folder.id)}
              className={selectedFolderId === folder.id ? 'btn-primary' : 'btn-ghost'}
              style={{ padding: '8px 10px', textAlign: 'left', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}
            >
              <FolderIcon size={14} /> {folder.name}
            </button>
          ))}
          {folders.length === 0 && (
            <div style={{ fontSize: 12, color: '#8f9cae' }}>Sin carpetas aún.</div>
          )}
        </div>

        {canEdit && (
          <form onSubmit={handleCreateFolder} style={{ display: 'grid', gap: 8, borderTop: '1px solid rgba(255,255,255,0.08)', paddingTop: 10 }}>
            <input
              className="input-dark"
              style={{ padding: '7px 10px', fontSize: 13 }}
              placeholder="Nueva carpeta..."
              value={newFolderName}
              onChange={(e) => setNewFolderName(e.target.value)}
            />
            <button type="submit" className="btn-ghost" style={{ padding: '7px 10px', fontSize: 12, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
              <FolderPlus size={14} /> Crear en {selectedFolder ? selectedFolder.name : 'Raíz'}
            </button>
          </form>
        )}
      </div>

      {/* Center: Interactive D3 Tree or Compact Document Explorer */}
      <div className="glass-panel" style={{ borderRadius: 14, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        <div style={{ padding: '12px 16px', borderBottom: '1px solid rgba(255,255,255,0.07)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              type="button"
              onClick={() => setViewMode('graph')}
              className={viewMode === 'graph' ? 'btn-primary' : 'btn-ghost'}
              style={{ padding: '7px 12px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}
            >
              <GitBranch size={14} /> Árbol Gráfico
            </button>
            <button
              type="button"
              onClick={() => setViewMode('compact')}
              className={viewMode === 'compact' ? 'btn-primary' : 'btn-ghost'}
              style={{ padding: '7px 12px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}
            >
              <List size={14} /> Lista ({visibleDocs.length})
            </button>
          </div>

          {canEdit && (
            <div>
              <input
                ref={fileInputRef}
                type="file"
                style={{ display: 'none' }}
                onChange={(e) => handleFileSelected(e.target.files?.[0])}
              />
              <button
                type="button"
                className="btn-primary"
                style={{ padding: '8px 14px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}
                onClick={() => fileInputRef.current?.click()}
              >
                <Upload size={14} /> Subir Documento
              </button>
            </div>
          )}
        </div>

        <div style={{ flex: 1, overflow: 'auto', position: 'relative' }}>
          {viewMode === 'graph' ? (
            <div className="rd3t-tree-container" style={{ width: '100%', height: '100%' }}>
              <Tree
                data={treeData}
                orientation="horizontal"
                translate={{ x: 150, y: 240 }}
                pathFunc="step"
                nodeSize={{ x: 270, y: 96 }}
                separation={{ siblings: 1.1, nonSiblings: 1.3 }}
                renderCustomNodeElement={renderCustomNode}
              />
            </div>
          ) : (
            <div style={{ padding: 16, display: 'grid', gap: 10 }}>
              <div style={{ display: 'flex', gap: 10, marginBottom: 6, flexWrap: 'wrap' }}>
                <div style={{ flex: 1, minWidth: 180, position: 'relative' }}>
                  <Search size={14} style={{ position: 'absolute', left: 10, top: 12, color: '#8f9cae' }} />
                  <input
                    className="input-dark"
                    style={{ paddingLeft: 32, paddingTop: 8, paddingBottom: 8, fontSize: 13 }}
                    placeholder="Filtrar documentos por nombre..."
                    value={docSearch}
                    onChange={(e) => setDocSearch(e.target.value)}
                  />
                </div>
                <select
                  className="input-dark"
                  style={{ width: 170, paddingTop: 8, paddingBottom: 8, fontSize: 13 }}
                  value={sourceFilter}
                  onChange={(e) => setSourceFilter(e.target.value as typeof sourceFilter)}
                >
                  <option value="all">Todos los orígenes</option>
                  <option value="local">Local</option>
                  <option value="google_drive">Google Drive</option>
                  <option value="external_dms">DMS Externo</option>
                </select>
              </div>
              {visibleDocs.map((doc) => (
                <div
                  key={doc.id}
                  onClick={() => setSelectedDoc(doc)}
                  className="glass-card"
                  style={{
                    padding: 14,
                    cursor: 'pointer',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    borderColor: selectedDoc?.id === doc.id ? '#a855f7' : undefined,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                    <FileText size={18} color="#a855f7" />
                    <div>
                      <div style={{ fontWeight: 600, fontSize: 14 }}>{doc.title}</div>
                      <div style={{ fontSize: 12, color: '#8f9cae' }}>
                        {doc.mime_type} • {doc.size_bytes} bytes • {doc.source}
                      </div>
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button
                      type="button"
                      className="btn-ghost"
                      style={{ padding: '6px 10px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 5 }}
                      onClick={(e) => {
                        e.stopPropagation()
                        onPreview(doc)
                      }}
                    >
                      <Eye size={14} /> Ver
                    </button>
                    {canEdit && (
                      <button
                        type="button"
                        className="btn-ghost"
                        disabled={indexingId === doc.id}
                        style={{ padding: '6px 10px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 5 }}
                        onClick={(e) => {
                          e.stopPropagation()
                          handleIndexNow(doc)
                        }}
                      >
                        <Sparkles size={14} /> {indexingId === doc.id ? '...' : 'IA'}
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {visibleDocs.length === 0 && (
                <div style={{ color: '#8f9cae', fontSize: 14 }}>
                  No hay documentos en esta carpeta. Usá "Subir Documento" arriba a la derecha.
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Right: Inspector Panel */}
      <div className="glass-panel" style={{ borderRadius: 14, padding: 16, display: 'flex', flexDirection: 'column', gap: 12, overflowY: 'auto' }}>
        <div style={{ fontWeight: 600, fontSize: 14 }}>Inspector</div>
        {selectedDoc ? (
          <div style={{ display: 'grid', gap: 10 }}>
            <div style={{ fontWeight: 600, fontSize: 16, wordBreak: 'break-word' }}>{selectedDoc.title}</div>
            <div style={{ fontSize: 12, color: '#8f9cae' }}>Tipo: {selectedDoc.mime_type}</div>
            <div style={{ fontSize: 12, color: '#8f9cae' }}>Tamaño: {selectedDoc.size_bytes} bytes</div>
            <div style={{ fontSize: 12, color: '#8f9cae' }}>Origen: {selectedDoc.source}</div>
            <div style={{ fontSize: 12, color: '#8f9cae' }}>
              Subido: {new Date(selectedDoc.created_at).toLocaleString()}
            </div>
            {workflowStates.length > 0 && canEdit && (
              <div>
                <label style={{ display: 'block', fontSize: 11, color: '#8f9cae', marginBottom: 4 }}>
                  Estado Workflow
                </label>
                <select
                  className="input-dark"
                  style={{ padding: '7px 10px', fontSize: 13 }}
                  value={selectedDoc.state_id || ''}
                  onChange={async (e) => {
                    if (!e.target.value) return
                    try {
                      const updated = await api.updateDocumentState(token, selectedDoc.id, e.target.value)
                      setSelectedDoc(updated)
                      await onUpdated()
                      onNotify('Estado de workflow actualizado.')
                    } catch (err) {
                      onError(err instanceof Error ? err.message : 'Error al cambiar estado')
                    }
                  }}
                >
                  <option value="">Sin estado...</option>
                  {workflowStates.map((s) => (
                    <option key={s.id} value={s.id}>{s.sequence}. {s.name}</option>
                  ))}
                </select>
              </div>
            )}
            <button
              type="button"
              className="btn-primary"
              style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}
              onClick={() => onPreview(selectedDoc)}
            >
              <Eye size={15} /> Abrir Vista Previa
            </button>
            <button
              type="button"
              className="btn-ghost"
              style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}
              onClick={() => setQrDoc(selectedDoc)}
            >
              <QrCode size={15} /> Código QR / Compartir
            </button>
            {canEdit && (
              <button
                type="button"
                className="btn-ghost"
                disabled={indexingId === selectedDoc.id}
                style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}
                onClick={() => handleIndexNow(selectedDoc)}
              >
                <Sparkles size={15} /> Indexar para IA
              </button>
            )}
          </div>
        ) : (
          <div style={{ fontSize: 13, color: '#8f9cae' }}>
            Hacé clic en un nodo del árbol o en un documento de la lista para ver sus metadatos, previsualizarlo o indexarlo en <code>pgvector</code>.
          </div>
        )}
      </div>

      {qrDoc && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 55, background: 'rgba(4,6,12,0.8)', display: 'grid', placeItems: 'center', padding: 20 }}>
          <div className="glass-panel" style={{ width: '100%', maxWidth: 380, borderRadius: 16, padding: 24, display: 'grid', gap: 14, textAlign: 'center' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <strong>Compartir / QR</strong>
              <button type="button" className="btn-ghost" style={{ padding: '4px 8px' }} onClick={() => setQrDoc(null)}>
                <X size={15} />
              </button>
            </div>
            <div style={{ fontSize: 14, fontWeight: 600 }}>{qrDoc.title}</div>
            <div style={{ padding: 14, background: '#fff', borderRadius: 12, margin: '0 auto' }}>
              <img
                src={`https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${encodeURIComponent(`${window.location.origin}/?doc=${qrDoc.id}`)}`}
                alt="QR"
                width={160}
                height={160}
              />
            </div>
            <button
              type="button"
              className="btn-primary"
              style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}
              onClick={() => {
                navigator.clipboard.writeText(`${window.location.origin}/?doc=${qrDoc.id}`)
                onNotify('Enlace copiado al portapapeles.')
              }}
            >
              <Copy size={14} /> Copiar Enlace Directo
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
