import { FormEvent, useState } from 'react'
import { Eye, Search, Sparkles } from 'lucide-react'
import { api, DocumentItem, SearchResponse } from '../api/client'

interface SemanticSearchViewProps {
  token: string
  documents: DocumentItem[]
  onPreviewDocument: (doc: DocumentItem) => void
}

export function SemanticSearchView({
  token,
  documents,
  onPreviewDocument,
}: SemanticSearchViewProps) {
  const [query, setQuery] = useState('')
  const [result, setResult] = useState<SearchResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleSearch(e: FormEvent) {
    e.preventDefault()
    if (!query.trim()) return
    setLoading(true)
    setError(null)
    try {
      const res = await api.semanticSearch(token, query, 8)
      setResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Search failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <div>
        <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
          <Sparkles size={22} color="#a855f7" /> Búsqueda Semántica IA (pgvector RAG)
        </h2>
        <p style={{ margin: '4px 0 0', color: '#8f9cae', fontSize: 14 }}>
          Consultá por concepto o contenido dentro de todos los documentos indexados de tu organización.
        </p>
      </div>

      <form onSubmit={handleSearch} className="glass-panel" style={{ padding: 14, borderRadius: 12, display: 'flex', gap: 10 }}>
        <input
          className="input-dark"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ej: cláusula de confidencialidad, arquitectura hexagonal, factura 2026..."
        />
        <button type="submit" disabled={loading} className="btn-primary" style={{ padding: '10px 20px', display: 'flex', alignItems: 'center', gap: 8, whiteSpace: 'nowrap' }}>
          <Search size={16} /> {loading ? 'Buscando...' : 'Buscar con IA'}
        </button>
      </form>

      {error && (
        <div style={{ padding: 12, borderRadius: 8, background: 'rgba(239,68,68,0.15)', color: '#fca5a5' }}>
          {error}
        </div>
      )}

      {result && (
        <div style={{ display: 'grid', gap: 14 }}>
          <div className="glass-panel" style={{ padding: 16, borderRadius: 12, borderColor: 'rgba(168,85,247,0.4)' }}>
            <div style={{ fontSize: 12, color: '#c084fc', fontWeight: 600, marginBottom: 4 }}>
              SÍNTESIS RAG
            </div>
            <div style={{ fontSize: 14 }}>{result.summary}</div>
          </div>

          {result.results.map((match) => {
            const doc = documents.find((d) => d.id === match.document_id)
            return (
              <div key={`${match.document_id}-${match.chunk_index}`} className="glass-card" style={{ padding: 16 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                  <div style={{ fontWeight: 600, color: '#e2e8f0' }}>
                    {match.document_title}{' '}
                    <span style={{ fontSize: 12, color: '#a855f7', marginLeft: 8 }}>
                      Similitud {(match.score * 100).toFixed(1)}% • Fragmento #{match.chunk_index}
                    </span>
                  </div>
                  {doc && (
                    <button
                      type="button"
                      className="btn-ghost"
                      style={{ padding: '6px 10px', fontSize: 12, display: 'flex', alignItems: 'center', gap: 6 }}
                      onClick={() => onPreviewDocument(doc)}
                    >
                      <Eye size={14} /> Ver Documento
                    </button>
                  )}
                </div>
                <p style={{ margin: 0, fontSize: 14, color: '#cbd5e1', lineHeight: 1.55 }}>
                  {match.content}
                </p>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
