import { FormEvent, useMemo, useRef, useState } from 'react'
import Tree, { RawNodeDatum } from 'react-d3-tree'
import {
  Eye,
  FileText,
  Folder as FolderIcon,
  FolderPlus,
  GitBranch,
  List,
  Sparkles,
  Upload,
} from 'lucide-react'
import { api, DocumentItem, FolderItem } from '../api/client'

interface HierarchyViewProps {
  token: string
  tenantSlug: string
  folders: FolderItem[]
  documents: DocumentItem[]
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
  const [indexingId, setIndexingId] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const treeData = useMemo(
    () => buildD3Tree(tenantSlug, folders, documents),
    [tenantSlug, folders, documents]
  )

  const visibleDocs = useMemo(
    () =>
      selectedFolderId === null
        ? documents
        : documents.filter((d) => d.folder_id === selectedFolderId),
    [documents, selectedFolderId]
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
                translate={{ x: 110, y: 240 }}
                pathFunc="step"
                nodeSize={{ x: 220, y: 70 }}
                onNodeClick={(node) => {
                  const id = node.data.attributes?.id as string | undefined
                  const tipo = node.data.attributes?.tipo as string | undefined
                  if (tipo === 'Carpeta' && id) {
                    setSelectedFolderId(id)
                  } else if (id && id !== 'root') {
                    const found = documents.find((d) => d.id === id)
                    if (found) setSelectedDoc(found)
                  }
                }}
              />
            </div>
          ) : (
            <div style={{ padding: 16, display: 'grid', gap: 10 }}>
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
            <button
              type="button"
              className="btn-primary"
              style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}
              onClick={() => onPreview(selectedDoc)}
            >
              <Eye size={15} /> Abrir Vista Previa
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
    </div>
  )
}
