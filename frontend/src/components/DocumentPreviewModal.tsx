import { useEffect, useState } from 'react'
import { Download, X } from 'lucide-react'
import { api, DocumentItem } from '../api/client'

interface DocumentPreviewModalProps {
  token: string
  document: DocumentItem | null
  onClose: () => void
}

export function DocumentPreviewModal({
  token,
  document,
  onClose,
}: DocumentPreviewModalProps) {
  const [objectUrl, setObjectUrl] = useState<string | null>(null)
  const [textPreview, setTextPreview] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!document) return
    let revokedUrl: string | null = null
    setError(null)
    setObjectUrl(null)
    setTextPreview(null)

    api
      .fetchDocumentBlob(token, document.id)
      .then(async (blob) => {
        if (document.mime_type.startsWith('text/') || document.mime_type === 'application/json') {
          setTextPreview(await blob.text())
        }
        const url = URL.createObjectURL(blob)
        revokedUrl = url
        setObjectUrl(url)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Preview error'))

    return () => {
      if (revokedUrl) URL.revokeObjectURL(revokedUrl)
    }
  }, [token, document])

  if (!document) return null

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 50,
        background: 'rgba(4, 6, 12, 0.82)',
        backdropFilter: 'blur(8px)',
        display: 'grid',
        placeItems: 'center',
        padding: 24,
      }}
    >
      <div
        className="glass-panel"
        style={{
          width: '100%',
          maxWidth: 900,
          height: '82vh',
          borderRadius: 16,
          display: 'flex',
          flexDirection: 'column',
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            padding: '14px 20px',
            borderBottom: '1px solid rgba(255,255,255,0.08)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <div>
            <div style={{ fontWeight: 600 }}>{document.title}</div>
            <div style={{ fontSize: 12, color: '#8f9cae' }}>
              {document.mime_type} • {document.size_bytes} bytes
            </div>
          </div>
          <div style={{ display: 'flex', gap: 10 }}>
            {objectUrl && (
              <a
                href={objectUrl}
                download={document.title}
                className="btn-primary"
                style={{
                  padding: '7px 12px',
                  textDecoration: 'none',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  fontSize: 13,
                }}
              >
                <Download size={14} /> Descargar
              </a>
            )}
            <button
              type="button"
              onClick={onClose}
              className="btn-ghost"
              style={{ padding: '7px 10px' }}
            >
              <X size={16} />
            </button>
          </div>
        </div>

        <div style={{ flex: 1, overflow: 'auto', padding: 16 }}>
          {error && <div style={{ color: '#fca5a5' }}>{error}</div>}
          {!error && !objectUrl && <div style={{ color: '#8f9cae' }}>Cargando vista previa...</div>}
          {textPreview !== null && (
            <pre
              style={{
                margin: 0,
                whiteSpace: 'pre-wrap',
                fontFamily: 'monospace',
                fontSize: 13,
                color: '#e2e8f0',
                background: 'rgba(0,0,0,0.3)',
                padding: 16,
                borderRadius: 10,
              }}
            >
              {textPreview}
            </pre>
          )}
          {objectUrl && document.mime_type === 'application/pdf' && (
            <iframe
              title={document.title}
              src={objectUrl}
              style={{ width: '100%', height: '100%', border: 'none', borderRadius: 8 }}
            />
          )}
          {objectUrl && document.mime_type.startsWith('image/') && (
            <img
              src={objectUrl}
              alt={document.title}
              style={{ maxWidth: '100%', maxHeight: '100%', display: 'block', margin: '0 auto', borderRadius: 8 }}
            />
          )}
        </div>
      </div>
    </div>
  )
}
