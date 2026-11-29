import { FormEvent, useState } from 'react'
import { Activity, ArrowRight, Plus } from 'lucide-react'
import { api, WorkflowStateItem, WorkflowTransitionItem } from '../api/client'

interface WorkflowViewProps {
  token: string
  isAdmin: boolean
  states: WorkflowStateItem[]
  transitions: WorkflowTransitionItem[]
  onUpdated: () => Promise<void>
  onNotify: (msg: string) => void
  onError: (msg: string) => void
}

export function WorkflowView({
  token,
  isAdmin,
  states,
  transitions,
  onUpdated,
  onNotify,
  onError,
}: WorkflowViewProps) {
  const [name, setName] = useState('')
  const [color, setColor] = useState('#a855f7')
  const [sequence, setSequence] = useState(states.length + 1)
  const [appliesTo, setAppliesTo] = useState('both')
  const [fromId, setFromId] = useState('')
  const [toId, setToId] = useState('')

  async function handleAddState(e: FormEvent) {
    e.preventDefault()
    try {
      await api.createWorkflowState(token, { name, color, sequence, applies_to: appliesTo })
      setName('')
      await onUpdated()
      onNotify(`Estado "${name}" creado.`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al crear estado')
    }
  }

  async function handleAddTransition(e: FormEvent) {
    e.preventDefault()
    if (!fromId || !toId) return
    try {
      await api.createWorkflowTransition(token, { from_state_id: fromId, to_state_id: toId })
      await onUpdated()
      onNotify('Transición de workflow agregada.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al crear transición')
    }
  }

  const stateName = (id: string) => states.find((s) => s.id === id)?.name || id.slice(0, 8)

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <div>
        <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
          <Activity size={22} color="#a855f7" /> Workflow Documental (Estados y Transiciones)
        </h2>
        <p style={{ margin: '4px 0 0', color: '#8f9cae', fontSize: 14 }}>
          Configurá el ciclo de vida de los documentos y las transiciones válidas dentro de tu organización.
        </p>
      </div>

      {isAdmin && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 16 }}>
          <form onSubmit={handleAddState} className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 10 }}>
            <strong>Nuevo Estado</strong>
            <input className="input-dark" placeholder="Ej: En Revisión" value={name} onChange={(e) => setName(e.target.value)} required />
            <div style={{ display: 'flex', gap: 10 }}>
              <input type="color" value={color} onChange={(e) => setColor(e.target.value)} style={{ width: 48, height: 38, border: 'none', background: 'transparent' }} />
              <input className="input-dark" type="number" min={1} value={sequence} onChange={(e) => setSequence(Number(e.target.value))} />
              <select className="input-dark" value={appliesTo} onChange={(e) => setAppliesTo(e.target.value)}>
                <option value="both">Ambos</option>
                <option value="document">Documentos</option>
                <option value="category">Carpetas</option>
              </select>
            </div>
            <button type="submit" className="btn-primary" style={{ padding: '9px 14px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
              <Plus size={15} /> Crear Estado
            </button>
          </form>

          <form onSubmit={handleAddTransition} className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 10 }}>
            <strong>Nueva Transición Permitida</strong>
            <select className="input-dark" value={fromId} onChange={(e) => setFromId(e.target.value)} required>
              <option value="">Estado origen...</option>
              {states.map((s) => (
                <option key={s.id} value={s.id}>{s.sequence}. {s.name}</option>
              ))}
            </select>
            <select className="input-dark" value={toId} onChange={(e) => setToId(e.target.value)} required>
              <option value="">Estado destino...</option>
              {states.map((s) => (
                <option key={s.id} value={s.id}>{s.sequence}. {s.name}</option>
              ))}
            </select>
            <button type="submit" className="btn-primary" style={{ padding: '9px 14px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
              <ArrowRight size={15} /> Conectar Transición
            </button>
          </form>
        </div>
      )}

      <div className="glass-panel" style={{ padding: 20, borderRadius: 14 }}>
        <h3 style={{ margin: '0 0 12px', fontSize: 16 }}>Estados Configurados ({states.length})</h3>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
          {states.map((s) => (
            <div key={s.id} className="glass-card" style={{ padding: '12px 16px', minWidth: 160, borderColor: s.color }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
                <span style={{ width: 10, height: 10, borderRadius: '50%', background: s.color }} />
                {s.sequence}. {s.name}
              </div>
              <div style={{ fontSize: 12, color: '#8f9cae', marginTop: 4 }}>Aplica a: {s.applies_to}</div>
            </div>
          ))}
        </div>

        <h3 style={{ margin: '20px 0 10px', fontSize: 16 }}>Transiciones Activas ({transitions.length})</h3>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
          {transitions.map((t) => (
            <div key={t.id} style={{ padding: '8px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.03)', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
              <strong>{stateName(t.from_state_id)}</strong>
              <ArrowRight size={14} color="#a855f7" />
              <strong>{stateName(t.to_state_id)}</strong>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
