import { FormEvent, useEffect, useState } from 'react'
import { Activity, ArrowRight, Plus, Power } from 'lucide-react'
import { api, WorkflowItem, WorkflowStateItem, WorkflowTransitionItem } from '../api/client'

interface WorkflowViewProps {
  token: string
  isAdmin: boolean
  workflows: WorkflowItem[]
  states: WorkflowStateItem[]
  transitions: WorkflowTransitionItem[]
  onUpdated: () => Promise<void>
  onNotify: (msg: string) => void
  onError: (msg: string) => void
}

export function WorkflowView({
  token,
  isAdmin,
  workflows,
  states,
  transitions,
  onUpdated,
  onNotify,
  onError,
}: WorkflowViewProps) {
  const [selectedWfId, setSelectedWfId] = useState<string>('')
  const [wfName, setWfName] = useState('')
  const [wfDesc, setWfDesc] = useState('')

  const [name, setName] = useState('')
  const [color, setColor] = useState('#a855f7')
  const [sequence, setSequence] = useState(1)
  const [appliesTo, setAppliesTo] = useState('both')
  const [requiresSignature, setRequiresSignature] = useState(false)
  const [fromId, setFromId] = useState('')
  const [toId, setToId] = useState('')

  useEffect(() => {
    if (!selectedWfId && workflows.length > 0) {
      setSelectedWfId(workflows[0].id)
    }
  }, [workflows, selectedWfId])

  const selectedWf = workflows.find((w) => w.id === selectedWfId) || null
  const wfStates = states.filter((s) => s.workflow_id === selectedWfId)
  const wfTransitions = transitions.filter((t) => t.workflow_id === selectedWfId)

  async function handleCreateWorkflow(e: FormEvent) {
    e.preventDefault()
    try {
      const created = await api.createWorkflow(token, {
        name: wfName,
        description: wfDesc || undefined,
        is_active: true,
      })
      setWfName('')
      setWfDesc('')
      setSelectedWfId(created.id)
      await onUpdated()
      onNotify(`Flujo "${created.name}" creado y activado.`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al crear flujo')
    }
  }

  async function handleToggleActive(wf: WorkflowItem) {
    try {
      await api.toggleWorkflowActive(token, wf.id, !wf.is_active)
      await onUpdated()
      onNotify(`Flujo "${wf.name}" ${!wf.is_active ? 'activado' : 'desactivado'}.`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al actualizar flujo')
    }
  }

  async function handleAddState(e: FormEvent) {
    e.preventDefault()
    if (!selectedWfId) return
    try {
      await api.createWorkflowState(token, {
        workflow_id: selectedWfId,
        name,
        color,
        sequence,
        applies_to: appliesTo,
        requires_signature: requiresSignature,
      })
      setName('')
      setRequiresSignature(false)
      setSequence(wfStates.length + 2)
      await onUpdated()
      onNotify(`Estado "${name}" agregado al flujo.`)
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al crear estado')
    }
  }

  async function handleAddTransition(e: FormEvent) {
    e.preventDefault()
    if (!selectedWfId || !fromId || !toId) return
    try {
      await api.createWorkflowTransition(token, {
        workflow_id: selectedWfId,
        from_state_id: fromId,
        to_state_id: toId,
      })
      await onUpdated()
      onNotify('Transición agregada al flujo.')
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Error al crear transición')
    }
  }

  const stateName = (id: string) => wfStates.find((s) => s.id === id)?.name || id.slice(0, 8)

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <div>
        <h2 style={{ margin: 0, fontSize: 24, display: 'flex', alignItems: 'center', gap: 10 }}>
          <Activity size={22} color="#a855f7" /> Flujos de Trabajo Concurrentes
        </h2>
        <p style={{ margin: '4px 0 0', color: '#8f9cae', fontSize: 14 }}>
          Creá múltiples flujos independientes y mantené varios activos en paralelo según el tipo de archivo o área.
        </p>
      </div>

      {/* Workflows list + Create Workflow */}
      <div style={{ display: 'grid', gridTemplateColumns: isAdmin ? '1fr 320px' : '1fr', gap: 16 }}>
        <div className="glass-panel" style={{ padding: 18, borderRadius: 14, display: 'grid', gap: 10 }}>
          <div style={{ fontWeight: 600 }}>
            Flujos Configurados ({workflows.filter((w) => w.is_active).length} activos de {workflows.length})
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10 }}>
            {workflows.map((wf) => (
              <div
                key={wf.id}
                onClick={() => setSelectedWfId(wf.id)}
                className="glass-card"
                style={{
                  padding: 14,
                  cursor: 'pointer',
                  borderColor: selectedWfId === wf.id ? '#a855f7' : undefined,
                  display: 'grid',
                  gap: 8,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <strong style={{ fontSize: 14 }}>{wf.name}</strong>
                  <span
                    style={{
                      fontSize: 10,
                      padding: '2px 8px',
                      borderRadius: 999,
                      background: wf.is_active ? 'rgba(16,185,129,0.18)' : 'rgba(148,163,184,0.15)',
                      color: wf.is_active ? '#6ee7b7' : '#94a3b8',
                      fontWeight: 600,
                    }}
                  >
                    {wf.is_active ? 'ACTIVO' : 'INACTIVO'}
                  </span>
                </div>
                {wf.description && (
                  <div style={{ fontSize: 12, color: '#8f9cae' }}>{wf.description}</div>
                )}
                {isAdmin && (
                  <button
                    type="button"
                    className="btn-ghost"
                    style={{ padding: '5px 8px', fontSize: 11, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 5 }}
                    onClick={(e) => {
                      e.stopPropagation()
                      handleToggleActive(wf)
                    }}
                  >
                    <Power size={12} /> {wf.is_active ? 'Desactivar' : 'Activar'}
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {isAdmin && (
          <form onSubmit={handleCreateWorkflow} className="glass-panel" style={{ padding: 18, borderRadius: 14, display: 'grid', gap: 10, alignContent: 'start' }}>
            <strong>Nuevo Flujo de Estados</strong>
            <input className="input-dark" placeholder="Ej: Flujo RRHH" value={wfName} onChange={(e) => setWfName(e.target.value)} required />
            <input className="input-dark" placeholder="Descripción breve..." value={wfDesc} onChange={(e) => setWfDesc(e.target.value)} />
            <button type="submit" className="btn-primary" style={{ padding: '9px 14px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
              <Plus size={15} /> Crear Flujo Activo
            </button>
          </form>
        )}
      </div>

      {selectedWf && (
        <>
          {isAdmin && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 16 }}>
              <form onSubmit={handleAddState} className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 10 }}>
                <strong>Agregar Estado a "{selectedWf.name}"</strong>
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
                <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, color: '#cbd5e1', cursor: 'pointer' }}>
                  <input type="checkbox" checked={requiresSignature} onChange={(e) => setRequiresSignature(e.target.checked)} />
                  Requiere Firma Digital PDF (PAdES)
                </label>
                <button type="submit" className="btn-primary" style={{ padding: '9px 14px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
                  <Plus size={15} /> Crear Estado
                </button>
              </form>

              <form onSubmit={handleAddTransition} className="glass-panel" style={{ padding: 20, borderRadius: 14, display: 'grid', gap: 10 }}>
                <strong>Agregar Transición en "{selectedWf.name}"</strong>
                <select className="input-dark" value={fromId} onChange={(e) => setFromId(e.target.value)} required>
                  <option value="">Estado origen...</option>
                  {wfStates.map((s) => (
                    <option key={s.id} value={s.id}>{s.sequence}. {s.name}</option>
                  ))}
                </select>
                <select className="input-dark" value={toId} onChange={(e) => setToId(e.target.value)} required>
                  <option value="">Estado destino...</option>
                  {wfStates.map((s) => (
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
            <h3 style={{ margin: '0 0 12px', fontSize: 16 }}>Estados de "{selectedWf.name}" ({wfStates.length})</h3>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
              {wfStates.map((s) => (
                <div key={s.id} className="glass-card" style={{ padding: '12px 16px', minWidth: 160, borderColor: s.color }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
                    <span style={{ width: 10, height: 10, borderRadius: '50%', background: s.color }} />
                    {s.sequence}. {s.name}
                  </div>
                  <div style={{ fontSize: 12, color: '#8f9cae', marginTop: 4 }}>
                    Aplica a: {s.applies_to}
                    {s.requires_signature ? ' • Firma requerida' : ''}
                  </div>
                </div>
              ))}
            </div>

            <h3 style={{ margin: '20px 0 10px', fontSize: 16 }}>Transiciones ({wfTransitions.length})</h3>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
              {wfTransitions.map((t) => (
                <div key={t.id} style={{ padding: '8px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.03)', fontSize: 13, display: 'flex', alignItems: 'center', gap: 8 }}>
                  <strong>{stateName(t.from_state_id)}</strong>
                  <ArrowRight size={14} color="#a855f7" />
                  <strong>{stateName(t.to_state_id)}</strong>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  )
}
