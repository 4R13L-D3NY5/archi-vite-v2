import { FormEvent, useMemo, useRef, useState } from 'react'
import Tree, { CustomNodeElementProps, RawNodeDatum } from 'react-d3-tree'
import {
  Copy,
  Eye,
  FileCode,
  FileText,
  Folder as FolderIcon,
  FolderPlus,
  GitBranch,
  List,
  MapPin,
  QrCode,
  Save,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import { api, DocumentItem, FolderItem, SavedViewItem, WorkflowItem, WorkflowStateItem } from '../api/client'

interface HierarchyViewProps {
  token: string
  tenantSlug: string
  folders: FolderItem[]
  documents: DocumentItem[]
  workflows: WorkflowItem[]
  workflowStates: WorkflowStateItem[]
  savedViews: SavedViewItem[]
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
        attributes: {
          tipo: f.is_physical_location ? 'Física' : 'Lógica',
          id: f.id,
          abbr: f.abbreviation || '',
          ret: f.retention_months ? `${f.retention_months}m` : '',
        },
        children: mapChildren(f.id),
      }))
    const childDocs = documents
      .filter((d) => d.folder_id === parentId)
      .map((d) => ({
        name: d.title,
        attributes: { tipo: d.source, id: d.id, abbr: '', ret: '' },
      }))
    return [...childFolders, ...childDocs]
  }

  return {
    name: tenantSlug || 'Workspace',
    attributes: { tipo: 'Raíz', id: 'root', abbr: '', ret: '' },
    children: mapChildren(null),
  }
}

export function HierarchyView({
  token,
  tenantSlug,
  folders,
  documents,
  workflows,
  workflowStates,
  savedViews,
  canEdit,
  onUpdated,
  onPreview,
  onNotify,
  onError,
}: HierarchyViewProps) {
  const [selectedFolderId, setSelectedFolderId] = useState<string | null>(null)
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null)
  const [viewMode, setViewMode] = useState<'graph' | 'linux' | 'compact'>(
    () => (localStorage.getItem('default_tree_view') as 'graph' | 'linux' | 'compact') || 'graph'
  )
  const [collapsedNodes, setCollapsedNodes] = useState<Record<string, boolean>>({})

  const [newFolderName, setNewFolderName] = useState('')
  const [newFolderAbbr, setNewFolderAbbr] = useState('')
  const [newFolderPhysical, setNewFolderPhysical] = useState(false)
  const [newFolderRetention, setNewFolderRetention] = useState('')

  const [docSearch, setDocSearch] = useState('')
  const [sourceFilter, setSourceFilter] = useState<'all' | 'local' | 'google_drive' | 'external_dms'>('all')
  const [qrDoc, setQrDoc] = useState<DocumentItem | null>(null)
  const [indexingId, setIndexingId] = useState<string | null>(null)
  const [viewName, setViewName] = useState('')
  const [activeSavedViewId, setActiveSavedViewId] = useState('')
  const fileInputRef = useRef<HTMLInputElement>(null)

  const treeData = useMemo(
    () => buildD3Tree(tenantSlug, folders, documents),
    [tenantSlug, folders, documents]
  )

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

  function changeViewMode(mode: 'graph' | 'linux' | 'compact') {
    setViewMode(mode)
    localStorage.setItem('default_tree_view', mode)
  }

  async function handleSaveView() {
    const trimmed = viewName.trim()
    if (!trimmed) return
    try {
      const cfg = JSON.stringify({
        viewMode,
        selectedFolderId,
        collapsedNodes,
        docSearch,
        sourceFilter,
      })
      const created = await api.createSavedView(token, trimmed, cfg)
      setViewName('')
      setActiveSavedViewId(created.id)
      await onUpdated()
      onNotify(`Vista "${created.name}" guardada en PostgreSQL.`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al guardar vista')
    }
  }

  function handleApplySavedView(viewId: string) {
    setActiveSavedViewId(viewId)
    const found = savedViews.find((v) => v.id === viewId)
    if (!found) return
    try {
      const cfg = JSON.parse(found.config_json)
      if (cfg.viewMode) setViewMode(cfg.viewMode)
      setSelectedFolderId(cfg.selectedFolderId ?? null)
      setCollapsedNodes(cfg.collapsedNodes ?? {})
      setDocSearch(cfg.docSearch ?? '')
      setSourceFilter(cfg.sourceFilter ?? 'all')
      onNotify(`Vista "${found.name}" restaurada.`)
    } catch {
      onError('Configuración de vista inválida.')
    }
  }

  async function handleDeleteSavedView() {
    if (!activeSavedViewId) return
    try {
      await api.deleteSavedView(token, activeSavedViewId)
      setActiveSavedViewId('')
      await onUpdated()
      onNotify('Vista eliminada.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al eliminar vista')
    }
  }

  async function handleCreateFolder(e: FormEvent) {
    e.preventDefault()
    if (!newFolderName.trim()) return
    try {
      const created = await api.createFolder(token, {
        name: newFolderName.trim(),
        parent_id: selectedFolderId,
        abbreviation: newFolderAbbr.trim() || null,
        is_physical_location: newFolderPhysical,
        retention_months: newFolderRetention ? Number(newFolderRetention) : null,
      })
      setNewFolderName('')
      setNewFolderAbbr('')
      setNewFolderPhysical(false)
      setNewFolderRetention('')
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

  const renderCustomNode = ({ nodeDatum, toggleNode }: CustomNodeElementProps) => {
    const nodeId = nodeDatum.attributes?.id as string | undefined
    const tipo = nodeDatum.attributes?.tipo as string | undefined
    const abbr = nodeDatum.attributes?.abbr as string | undefined
    const ret = nodeDatum.attributes?.ret as string | undefined
    const isPhysical = tipo === 'Física'
    const isFolder = tipo === 'Lógica' || isPhysical || tipo === 'Raíz'
    const isSelected =
      ((tipo === 'Lógica' || isPhysical) && nodeId === selectedFolderId) ||
      (!isFolder && nodeId === selectedDoc?.id)
    const borderColor = isSelected
      ? '#c084fc'
      : isPhysical
        ? 'rgba(245,158,11,0.55)'
        : isFolder
          ? 'rgba(168,85,247,0.45)'
          : 'rgba(56,189,248,0.45)'

    return (
      <g>
        <foreignObject width={238} height={76} x={-119} y={-38}>
          <div
            onClick={() => {
              if (tipo === 'Raíz') {
                setSelectedFolderId(null)
              } else if ((tipo === 'Lógica' || isPhysical) && nodeId) {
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
              {isPhysical ? (
                <MapPin size={15} color="#f59e0b" style={{ flexShrink: 0 }} />
              ) : isFolder ? (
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
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
              <span
                style={{
                  fontSize: 10,
                  padding: '2px 7px',
                  borderRadius: 999,
                  background: isPhysical
                    ? 'rgba(245,158,11,0.16)'
                    : isFolder
                      ? 'rgba(168,85,247,0.16)'
                      : 'rgba(56,189,248,0.16)',
                  color: isPhysical ? '#fcd34d' : isFolder ? '#d8b4fe' : '#7dd3fc',
                  fontWeight: 600,
                }}
              >
                {tipo}
                {abbr ? ` • ${abbr}` : ''}
                {ret ? ` • ${ret}` : ''}
              </span>
              {nodeDatum.children && nodeDatum.children.length > 0 && (
                <span style={{ fontSize: 10, color: '#8f9cae' }}>{nodeDatum.children.length}</span>
              )}
            </div>
          </div>
        </foreignObject>
      </g>
    )
  }

  function renderLinuxBranch(parentId: string | null, prefix: string) {
    const childFolders = folders.filter((f) => f.parent_id === parentId)
    const childDocs = documents.filter((d) => d.folder_id === parentId)
    const total = childFolders.length + childDocs.length
    let idx = 0

    return (
      <div>
        {childFolders.map((folder) => {
          idx += 1
          const isLast = idx === total
          const branchChar = isLast ? '└── ' : '├── '
          const nextPrefix = prefix + (isLast ? '    ' : '│   ')
          const isCollapsed = !!collapsedNodes[folder.id]

          return (
            <div key={folder.id}>
              <div
                onClick={() => {
                  setSelectedFolderId(folder.id)
                  setCollapsedNodes((prev) => ({ ...prev, [folder.id]: !prev[folder.id] }))
                }}
                style={{
                  cursor: 'pointer',
                  padding: '3px 6px',
                  borderRadius: 4,
                  background: selectedFolderId === folder.id ? 'rgba(168,85,247,0.18)' : 'transparent',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                }}
              >
                <span style={{ color: '#64748b', whiteSpace: 'pre' }}>{prefix + branchChar}</span>
                {folder.is_physical_location ? (
                  <MapPin size={13} color="#f59e0b" />
                ) : (
                  <FolderIcon size={13} color="#c084fc" />
                )}
                <span style={{ color: folder.is_physical_location ? '#fcd34d' : '#e2e8f0', fontWeight: 600 }}>
                  {folder.name}/
                </span>
                {folder.abbreviation && (
                  <span style={{ fontSize: 11, color: '#94a3b8' }}>[{folder.abbreviation}]</span>
                )}
                {folder.retention_months && (
                  <span style={{ fontSize: 11, color: '#f59e0b' }}>({folder.retention_months}m)</span>
                )}
              </div>
              {!isCollapsed && renderLinuxBranch(folder.id, nextPrefix)}
            </div>
          )
        })}
        {childDocs.map((doc) => {
          idx += 1
          const isLast = idx === total
          const branchChar = isLast ? '└── ' : '├── '
          return (
            <div
              key={doc.id}
              onClick={() => setSelectedDoc(doc)}
              onDoubleClick={() => onPreview(doc)}
              style={{
                cursor: 'pointer',
                padding: '3px 6px',
                borderRadius: 4,
                background: selectedDoc?.id === doc.id ? 'rgba(56,189,248,0.18)' : 'transparent',
                display: 'flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <span style={{ color: '#64748b', whiteSpace: 'pre' }}>{prefix + branchChar}</span>
              <FileText size={13} color="#38bdf8" />
              <span style={{ color: '#cbd5e1' }}>{doc.title}</span>
              <span style={{ fontSize: 11, color: '#64748b' }}>({doc.size_bytes}B • {doc.source})</span>
            </div>
          )
        })}
      </div>
    )
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '255px 1fr 290px', gap: 16, height: 'calc(100vh - 96px)' }}>
      {/* Left: Logical/Physical Folder Hierarchy */}
      <div className="glass-panel" style={{ borderRadius: 14, padding: 14, display: 'flex', flexDirection: 'column', gap: 10, overflow: 'hidden' }}>
        <div style={{ fontWeight: 600, fontSize: 14 }}>Estructura Lógica / Física</div>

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
              style={{ padding: '8px 10px', textAlign: 'left', fontSize: 13, display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}
            >
              <span style={{ display: 'flex', alignItems: 'center', gap: 7, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {folder.is_physical_location ? <MapPin size={14} color="#f59e0b" /> : <FolderIcon size={14} />}
                {folder.name}
              </span>
              {folder.abbreviation && (
                <span style={{ fontSize: 10, opacity: 0.75 }}>{folder.abbreviation}</span>
              )}
            </button>
          ))}
        </div>

        {canEdit && (
          <form onSubmit={handleCreateFolder} style={{ display: 'grid', gap: 7, borderTop: '1px solid rgba(255,255,255,0.08)', paddingTop: 10 }}>
            <input
              className="input-dark"
              style={{ padding: '7px 10px', fontSize: 12 }}
              placeholder="Nombre de carpeta..."
              value={newFolderName}
              onChange={(e) => setNewFolderName(e.target.value)}
            />
            <div style={{ display: 'flex', gap: 6 }}>
              <input
                className="input-dark"
                style={{ padding: '6px 8px', fontSize: 12 }}
                placeholder="Código (ej. LEG)"
                value={newFolderAbbr}
                onChange={(e) => setNewFolderAbbr(e.target.value)}
              />
              <input
                className="input-dark"
                type="number"
                min={1}
                style={{ padding: '6px 8px', fontSize: 12, width: 92 }}
                placeholder="Meses"
                value={newFolderRetention}
                onChange={(e) => setNewFolderRetention(e.target.value)}
              />
            </div>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#cbd5e1', cursor: 'pointer' }}>
              <input type="checkbox" checked={newFolderPhysical} onChange={(e) => setNewFolderPhysical(e.target.checked)} />
              Es Ubicación Física (Estante/Caja)
            </label>
            <button type="submit" className="btn-ghost" style={{ padding: '7px 10px', fontSize: 12, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
              <FolderPlus size={14} /> Crear en {selectedFolder ? selectedFolder.name : 'Raíz'}
            </button>
          </form>
        )}
      </div>

      {/* Center: D3 Graph / Linux Console / Compact List */}
      <div className="glass-panel" style={{ borderRadius: 14, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        <div style={{ padding: '12px 16px', borderBottom: '1px solid rgba(255,255,255,0.07)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', gap: 6 }}>
            <button type="button" onClick={() => changeViewMode('graph')} className={viewMode === 'graph' ? 'btn-primary' : 'btn-ghost'} style={{ padding: '7px 12px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
              <GitBranch size={14} /> Árbol Gráfico
            </button>
            <button type="button" onClick={() => changeViewMode('linux')} className={viewMode === 'linux' ? 'btn-primary' : 'btn-ghost'} style={{ padding: '7px 12px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
              <FileCode size={14} /> Consola Linux
            </button>
            <button type="button" onClick={() => changeViewMode('compact')} className={viewMode === 'compact' ? 'btn-primary' : 'btn-ghost'} style={{ padding: '7px 12px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
              <List size={14} /> Lista ({visibleDocs.length})
            </button>
          </div>

          <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
            <select
              className="input-dark"
              style={{ width: 155, padding: '6px 8px', fontSize: 12 }}
              value={activeSavedViewId}
              onChange={(e) => handleApplySavedView(e.target.value)}
            >
              <option value="">Recuperar vista...</option>
              {savedViews.map((v) => (
                <option key={v.id} value={v.id}>{v.name}</option>
              ))}
            </select>
            {activeSavedViewId && (
              <button type="button" className="btn-ghost" title="Eliminar vista" style={{ padding: '6px 8px' }} onClick={handleDeleteSavedView}>
                <Trash2 size={13} color="#f87171" />
              </button>
            )}
            <input
              className="input-dark"
              style={{ width: 125, padding: '6px 8px', fontSize: 12 }}
              placeholder="Nombre vista..."
              value={viewName}
              onChange={(e) => setViewName(e.target.value)}
            />
            <button type="button" className="btn-ghost" style={{ padding: '6px 10px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 5 }} onClick={handleSaveView}>
              <Save size={13} /> Guardar
            </button>
          </div>

          {canEdit && (
            <div>
              <input ref={fileInputRef} type="file" style={{ display: 'none' }} onChange={(e) => handleFileSelected(e.target.files?.[0])} />
              <button type="button" className="btn-primary" style={{ padding: '8px 14px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }} onClick={() => fileInputRef.current?.click()}>
                <Upload size={14} /> Subir Documento
              </button>
            </div>
          )}
        </div>

        <div style={{ flex: 1, overflow: 'auto', position: 'relative' }}>
          {viewMode === 'graph' && (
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
          )}

          {viewMode === 'linux' && (
            <div style={{ padding: 20, fontFamily: "'Fira Code', monospace", fontSize: 13, lineHeight: 1.65 }}>
              <div style={{ color: '#c084fc', fontWeight: 700, marginBottom: 6 }}>
                /{tenantSlug}/ (doble clic en archivo para vista previa)
              </div>
              {renderLinuxBranch(null, '')}
            </div>
          )}

          {viewMode === 'compact' && (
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
                    <button type="button" className="btn-ghost" style={{ padding: '6px 10px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 5 }} onClick={(e) => { e.stopPropagation(); onPreview(doc) }}>
                      <Eye size={14} /> Ver
                    </button>
                    {canEdit && (
                      <button type="button" className="btn-ghost" disabled={indexingId === doc.id} style={{ padding: '6px 10px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 5 }} onClick={(e) => { e.stopPropagation(); handleIndexNow(doc) }}>
                        <Sparkles size={14} /> {indexingId === doc.id ? '...' : 'IA'}
                      </button>
                    )}
                  </div>
                </div>
              ))}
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
            {selectedDoc.physical_location && (
              <div style={{ fontSize: 12, color: '#fcd34d' }}>Ubicación Física: {selectedDoc.physical_location}</div>
            )}
            {selectedDoc.retention_months && (
              <div style={{ fontSize: 12, color: '#f59e0b' }}>Retención: {selectedDoc.retention_months} meses</div>
            )}
            {selectedDoc.ai_metadata && (
              <div style={{ padding: 10, borderRadius: 10, background: 'rgba(168,85,247,0.1)', border: '1px solid rgba(168,85,247,0.3)', display: 'grid', gap: 5 }}>
                <div style={{ fontSize: 11, fontWeight: 700, color: '#d8b4fe' }}>
                  METADATOS IA ({selectedDoc.ai_metadata.provider || 'local'})
                </div>
                {selectedDoc.ai_metadata.category && (
                  <div style={{ fontSize: 12 }}>
                    Categoría: <strong>{selectedDoc.ai_metadata.category}</strong>
                  </div>
                )}
                {selectedDoc.ai_metadata.summary && (
                  <div style={{ fontSize: 11, color: '#cbd5e1', lineHeight: 1.4 }}>
                    {selectedDoc.ai_metadata.summary}
                  </div>
                )}
                {selectedDoc.ai_metadata.amounts && selectedDoc.ai_metadata.amounts.length > 0 && (
                  <div style={{ fontSize: 11, color: '#6ee7b7' }}>
                    Montos: {selectedDoc.ai_metadata.amounts.join(', ')}
                  </div>
                )}
              </div>
            )}
            {selectedDoc.signed_at && (
              <div style={{ padding: 9, borderRadius: 8, background: 'rgba(16,185,129,0.14)', border: '1px solid rgba(16,185,129,0.4)', fontSize: 11, color: '#6ee7b7' }}>
                <div style={{ fontWeight: 700, display: 'flex', alignItems: 'center', gap: 5 }}>
                  <ShieldCheck size={13} /> PDF Firmado Digitalmente
                </div>
                <div style={{ wordBreak: 'break-all', opacity: 0.85, marginTop: 3 }}>
                  SHA-256: {selectedDoc.content_sha256?.slice(0, 24)}…
                </div>
              </div>
            )}
            <div style={{ fontSize: 12, color: '#8f9cae' }}>
              Subido: {new Date(selectedDoc.created_at).toLocaleString()}
            </div>
            {workflowStates.length > 0 && canEdit && (
              <div>
                <label style={{ display: 'block', fontSize: 11, color: '#8f9cae', marginBottom: 4 }}>Estado Workflow</label>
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
                  {workflows
                    .filter((w) => w.is_active)
                    .map((wf) => (
                      <optgroup key={wf.id} label={wf.name}>
                        {workflowStates
                          .filter((s) => s.workflow_id === wf.id)
                          .map((s) => (
                            <option key={s.id} value={s.id}>
                              {s.sequence}. {s.name}
                            </option>
                          ))}
                      </optgroup>
                    ))}
                </select>
              </div>
            )}
            <button type="button" className="btn-primary" style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }} onClick={() => onPreview(selectedDoc)}>
              <Eye size={15} /> Abrir Vista Previa
            </button>
            <button type="button" className="btn-ghost" style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }} onClick={() => setQrDoc(selectedDoc)}>
              <QrCode size={15} /> Código QR / Compartir
            </button>
            {canEdit && (
              <button type="button" className="btn-ghost" disabled={indexingId === selectedDoc.id} style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }} onClick={() => handleIndexNow(selectedDoc)}>
                <Sparkles size={15} /> Indexar para IA
              </button>
            )}
            {canEdit && selectedDoc.mime_type === 'application/pdf' && (
              <button
                type="button"
                className="btn-ghost"
                style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6, borderColor: 'rgba(16,185,129,0.45)', color: '#6ee7b7' }}
                onClick={async () => {
                  try {
                    const updated = await api.signDocument(token, selectedDoc.id)
                    setSelectedDoc(updated)
                    await onUpdated()
                    onNotify(`"${updated.title}" firmado criptográficamente (PAdES).`)
                  } catch (err) {
                    onError(err instanceof Error ? err.message : 'Error al firmar PDF')
                  }
                }}
              >
                <ShieldCheck size={15} /> Firmar PDF (PAdES)
              </button>
            )}
          </div>
        ) : selectedFolder ? (
          <div style={{ display: 'grid', gap: 8 }}>
            <div style={{ fontWeight: 600, fontSize: 15 }}>{selectedFolder.name}</div>
            <div style={{ fontSize: 12, color: selectedFolder.is_physical_location ? '#fcd34d' : '#c084fc' }}>
              {selectedFolder.is_physical_location ? 'Ubicación Física' : 'Carpeta Lógica'}
            </div>
            {selectedFolder.abbreviation && (
              <div style={{ fontSize: 12, color: '#8f9cae' }}>Código: {selectedFolder.abbreviation}</div>
            )}
            {selectedFolder.retention_months && (
              <div style={{ fontSize: 12, color: '#f59e0b' }}>Retención: {selectedFolder.retention_months} meses</div>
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
              <button type="button" className="btn-ghost" style={{ padding: '4px 8px' }} onClick={() => setQrDoc(null)}><X size={15} /></button>
            </div>
            <div style={{ fontSize: 14, fontWeight: 600 }}>{qrDoc.title}</div>
            <div style={{ padding: 14, background: '#fff', borderRadius: 12, margin: '0 auto' }}>
              <img src={`https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${encodeURIComponent(`${window.location.origin}/?doc=${qrDoc.id}`)}`} alt="QR" width={160} height={160} />
            </div>
            <button type="button" className="btn-primary" style={{ padding: '9px 12px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }} onClick={() => { navigator.clipboard.writeText(`${window.location.origin}/?doc=${qrDoc.id}`); onNotify('Enlace copiado al portapapeles.') }}>
              <Copy size={14} /> Copiar Enlace Directo
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
