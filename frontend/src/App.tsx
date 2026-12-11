import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Cloud,
  Database,
  FileSpreadsheet,
  GitBranch,
  Layers,
  LayoutDashboard,
  LogOut,
  Search,
  Settings,
  Users,
} from 'lucide-react'
import {
  api,
  AuditLogItem,
  AuthResponse,
  BackupItem,
  DocumentItem,
  FolderItem,
  IntegrationItem,
  SavedViewItem,
  UserItem,
  WebhookDeliveryItem,
  WebhookSubscriptionItem,
  WorkflowItem,
  WorkflowStateItem,
  WorkflowTransitionItem,
} from './api/client'
import { AuthScreen } from './components/AuthScreen'
import { BackupsAndGuideView } from './components/BackupsAndGuideView'
import { DashboardView } from './components/DashboardView'
import { DocumentPreviewModal } from './components/DocumentPreviewModal'
import { HierarchyView } from './components/HierarchyView'
import { IntegrationsView } from './components/IntegrationsView'
import { ReportsAndImportView } from './components/ReportsAndImportView'
import { RetentionAlertsView } from './components/RetentionAlertsView'
import { SemanticSearchView } from './components/SemanticSearchView'
import { FontKey, SettingsAndEncodingView, ThemeKey } from './components/SettingsAndEncodingView'
import { UsersAuditView } from './components/UsersAuditView'
import { WorkflowView } from './components/WorkflowView'

type NavTab =
  | 'dashboard'
  | 'hierarchy'
  | 'workflow'
  | 'alerts'
  | 'search'
  | 'integrations'
  | 'reports'
  | 'team'
  | 'backups'
  | 'settings'

const THEMES = {
  cyberpunk: { primary: '#a855f7', secondary: '#6366f1', bg: 'rgba(168, 85, 247, 0.15)' },
  emerald: { primary: '#10b981', secondary: '#06b6d4', bg: 'rgba(16, 185, 129, 0.15)' },
  ocean: { primary: '#38bdf8', secondary: '#3b82f6', bg: 'rgba(56, 189, 248, 0.15)' },
} as const

export default function App() {
  const [session, setSession] = useState<AuthResponse | null>(null)
  const [tenantSlug, setTenantSlug] = useState('acme')
  const [userEmail, setUserEmail] = useState('')
  const [tab, setTab] = useState<NavTab>('dashboard')
  const [theme, setTheme] = useState<ThemeKey>(
    () => (localStorage.getItem('pref_theme') as ThemeKey) || 'cyberpunk'
  )
  const [font, setFont] = useState<FontKey>(
    () => (localStorage.getItem('pref_font') as FontKey) || 'Outfit'
  )
  const [glowEnabled, setGlowEnabled] = useState(
    () => localStorage.getItem('pref_glow') !== 'false'
  )

  const [folders, setFolders] = useState<FolderItem[]>([])
  const [documents, setDocuments] = useState<DocumentItem[]>([])
  const [integrations, setIntegrations] = useState<IntegrationItem[]>([])
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([])
  const [users, setUsers] = useState<UserItem[]>([])
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([])
  const [wfStates, setWfStates] = useState<WorkflowStateItem[]>([])
  const [wfTransitions, setWfTransitions] = useState<WorkflowTransitionItem[]>([])
  const [backups, setBackups] = useState<BackupItem[]>([])
  const [savedViews, setSavedViews] = useState<SavedViewItem[]>([])
  const [webhooks, setWebhooks] = useState<WebhookSubscriptionItem[]>([])
  const [deliveries, setDeliveries] = useState<WebhookDeliveryItem[]>([])

  const [previewDoc, setPreviewDoc] = useState<DocumentItem | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const refreshAll = useCallback(async () => {
    if (!session) return
    const [f, d, ints, wfs, states, trans, views] = await Promise.all([
      api.listFolders(session.access_token),
      api.listDocuments(session.access_token),
      api.listIntegrations(session.access_token),
      api.listWorkflows(session.access_token),
      api.listWorkflowStates(session.access_token),
      api.listWorkflowTransitions(session.access_token),
      api.listSavedViews(session.access_token),
    ])
    setFolders(f)
    setDocuments(d)
    setIntegrations(ints)
    setWorkflows(wfs)
    setWfStates(states)
    setWfTransitions(trans)
    setSavedViews(views)
    if (session.role === 'admin') {
      const [logs, team, bks, whs, dels] = await Promise.all([
        api.listAuditLogs(session.access_token),
        api.listUsers(session.access_token),
        api.listBackups(session.access_token),
        api.listWebhooks(session.access_token),
        api.listWebhookDeliveries(session.access_token),
      ])
      setAuditLogs(logs)
      setUsers(team)
      setBackups(bks)
      setWebhooks(whs)
      setDeliveries(dels)
    }
  }, [session])

  useEffect(() => {
    const t = THEMES[theme]
    document.documentElement.style.setProperty('--primary-glow', t.primary)
    document.documentElement.style.setProperty('--secondary-glow', t.secondary)
    document.documentElement.style.setProperty('--primary-glow-bg', t.bg)
    document.documentElement.style.setProperty(
      '--glow-shadow-intensity',
      glowEnabled ? `${t.primary}4d` : 'transparent'
    )
    document.documentElement.style.fontFamily = `'${font}', system-ui, sans-serif`
    localStorage.setItem('pref_theme', theme)
    localStorage.setItem('pref_font', font)
    localStorage.setItem('pref_glow', String(glowEnabled))
  }, [theme, font, glowEnabled])

  useEffect(() => {
    if (session) {
      refreshAll().catch((err) =>
        setError(err instanceof Error ? err.message : 'Error loading workspace')
      )
    }
  }, [session, refreshAll])

  if (!session) {
    return (
      <AuthScreen
        onSuccess={(auth, slug, email) => {
          setSession(auth)
          setTenantSlug(slug)
          setUserEmail(email)
        }}
      />
    )
  }

  const canEdit = session.role === 'admin' || session.role === 'editor'

  return (
    <div style={{ display: 'flex', width: '100%', minHeight: '100vh' }}>
      <aside
        className="glass-panel"
        style={{
          width: 245,
          padding: 18,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
          borderRadius: 0,
          borderTop: 'none',
          borderBottom: 'none',
          borderLeft: 'none',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 4 }}>
          <div
            style={{
              width: 34,
              height: 34,
              borderRadius: 10,
              display: 'grid',
              placeItems: 'center',
              background: 'linear-gradient(135deg, #a855f7, #6366f1)',
            }}
          >
            <Layers size={18} color="#fff" />
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: 16 }}>Archi-vite v2</div>
            <div style={{ fontSize: 11, color: '#8f9cae' }}>@{tenantSlug}</div>
          </div>
        </div>

        <div
          style={{
            padding: '8px 10px',
            borderRadius: 8,
            background: 'rgba(255,255,255,0.03)',
            fontSize: 12,
            marginBottom: 10,
          }}
        >
          <div style={{ color: '#e2e8f0', overflow: 'hidden', textOverflow: 'ellipsis' }}>{userEmail}</div>
          <div style={{ color: '#c084fc', fontWeight: 600 }}>{session.role.toUpperCase()}</div>
        </div>

        {(
          [
            ['dashboard', 'Dashboard', LayoutDashboard],
            ['hierarchy', 'Jerarquías & Docs', GitBranch],
            ['workflow', 'Workflow', Activity],
            ['alerts', 'Alertas Retención', AlertTriangle],
            ['search', 'Búsqueda IA', Search],
            ['integrations', 'Drive & DMS', Cloud],
            ['reports', 'Importar & Reportes', FileSpreadsheet],
            ['team', 'Equipo & Auditoría', Users],
            ['backups', 'Backups & Guía', Database],
            ['settings', 'Preferencias & Cód.', Settings],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={tab === id ? 'btn-primary' : 'btn-ghost'}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              padding: '10px 12px',
              border: tab === id ? 'none' : '1px solid transparent',
              textAlign: 'left',
              fontSize: 14,
            }}
          >
            <Icon size={16} />
            {label}
          </button>
        ))}

        <div style={{ marginTop: 'auto', display: 'grid', gap: 8 }}>
          <button
            type="button"
            onClick={() => setSession(null)}
            className="btn-ghost"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '10px 12px',
              fontSize: 13,
            }}
          >
            <LogOut size={15} /> Cerrar Sesión
          </button>
        </div>
      </aside>

      <main style={{ flex: 1, padding: 24, overflowY: 'auto' }}>
        {notice && (
          <div
            style={{
              padding: '10px 14px',
              marginBottom: 14,
              borderRadius: 10,
              background: 'rgba(16, 185, 129, 0.16)',
              border: '1px solid rgba(16, 185, 129, 0.4)',
              color: '#a7f3d0',
              fontSize: 13,
              display: 'flex',
              justifyContent: 'space-between',
            }}
          >
            <span>{notice}</span>
            <button type="button" onClick={() => setNotice(null)} style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer' }}>×</button>
          </div>
        )}
        {error && (
          <div
            style={{
              padding: '10px 14px',
              marginBottom: 14,
              borderRadius: 10,
              background: 'rgba(239, 68, 68, 0.16)',
              border: '1px solid rgba(239, 68, 68, 0.4)',
              color: '#fecaca',
              fontSize: 13,
              display: 'flex',
              justifyContent: 'space-between',
            }}
          >
            <span>{error}</span>
            <button type="button" onClick={() => setError(null)} style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer' }}>×</button>
          </div>
        )}

        {tab === 'dashboard' && (
          <DashboardView
            documents={documents}
            folders={folders}
            integrations={integrations}
            auditLogs={auditLogs}
            onNavigate={setTab}
          />
        )}

        {tab === 'hierarchy' && (
          <HierarchyView
            token={session.access_token}
            tenantSlug={tenantSlug}
            folders={folders}
            documents={documents}
            workflows={workflows}
            workflowStates={wfStates}
            savedViews={savedViews}
            canEdit={canEdit}
            onUpdated={refreshAll}
            onPreview={setPreviewDoc}
            onNotify={(m) => {
              setError(null)
              setNotice(m)
            }}
            onError={(m) => {
              setNotice(null)
              setError(m)
            }}
          />
        )}

        {tab === 'workflow' && (
          <WorkflowView
            token={session.access_token}
            isAdmin={session.role === 'admin'}
            workflows={workflows}
            states={wfStates}
            transitions={wfTransitions}
            onUpdated={refreshAll}
            onNotify={(m) => {
              setError(null)
              setNotice(m)
            }}
            onError={(m) => {
              setNotice(null)
              setError(m)
            }}
          />
        )}

        {tab === 'alerts' && (
          <RetentionAlertsView folders={folders} documents={documents} />
        )}

        {tab === 'reports' && (
          <ReportsAndImportView
            token={session.access_token}
            canEdit={canEdit}
            documents={documents}
            states={wfStates}
            onUpdated={refreshAll}
            onNotify={(m) => {
              setError(null)
              setNotice(m)
            }}
            onError={(m) => {
              setNotice(null)
              setError(m)
            }}
          />
        )}

        {tab === 'backups' && (
          <BackupsAndGuideView
            token={session.access_token}
            isAdmin={session.role === 'admin'}
            backups={backups}
            onUpdated={refreshAll}
            onNotify={(m) => {
              setError(null)
              setNotice(m)
            }}
            onError={(m) => {
              setNotice(null)
              setError(m)
            }}
          />
        )}

        {tab === 'settings' && (
          <SettingsAndEncodingView
            theme={theme}
            font={font}
            glowEnabled={glowEnabled}
            onChangeTheme={setTheme}
            onChangeFont={setFont}
            onToggleGlow={setGlowEnabled}
            onNotify={(m) => {
              setError(null)
              setNotice(m)
            }}
          />
        )}

        {tab === 'search' && (
          <SemanticSearchView
            token={session.access_token}
            documents={documents}
            onPreviewDocument={setPreviewDoc}
          />
        )}

        {tab === 'integrations' && (
          <IntegrationsView
            token={session.access_token}
            isAdmin={session.role === 'admin'}
            integrations={integrations}
            webhooks={webhooks}
            deliveries={deliveries}
            onUpdated={refreshAll}
            onNotify={(m) => {
              setError(null)
              setNotice(m)
            }}
            onError={(m) => {
              setNotice(null)
              setError(m)
            }}
          />
        )}

        {tab === 'team' && (
          <UsersAuditView
            token={session.access_token}
            isAdmin={session.role === 'admin'}
            users={users}
            auditLogs={auditLogs}
            onUpdated={refreshAll}
            onNotify={(m) => {
              setError(null)
              setNotice(m)
            }}
            onError={(m) => {
              setNotice(null)
              setError(m)
            }}
          />
        )}
      </main>

      <DocumentPreviewModal
        token={session.access_token}
        document={previewDoc}
        onClose={() => setPreviewDoc(null)}
      />
    </div>
  )
}
