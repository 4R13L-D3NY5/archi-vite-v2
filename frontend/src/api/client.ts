export const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8001'

export interface AuthResponse {
  access_token: string
  token_type: string
  tenant_id: string
  user_id: string
  role: 'admin' | 'editor' | 'viewer'
}

export interface FolderItem {
  id: string
  tenant_id: string
  name: string
  parent_id: string | null
  abbreviation?: string | null
  is_physical_location?: boolean
  retention_months?: number | null
  state_id?: string | null
  created_at: string
}

export interface DocumentItem {
  id: string
  tenant_id: string
  title: string
  mime_type: string
  size_bytes: number
  source: 'local' | 'google_drive' | 'sharepoint' | 'external_dms' | 'email'
  folder_id: string | null
  workflow_id?: string | null
  state_id?: string | null
  retention_months?: number | null
  physical_location?: string | null
  ai_metadata?: {
    provider?: string
    category?: string
    summary?: string
    dates?: string[]
    amounts?: string[]
  } | null
  content_sha256?: string | null
  signed_at?: string | null
  created_at: string
}

export interface WorkflowItem {
  id: string
  name: string
  description: string | null
  is_active: boolean
}

export interface WorkflowStateItem {
  id: string
  workflow_id: string
  name: string
  color: string
  sequence: number
  applies_to: string
  requires_signature?: boolean
}

export interface WorkflowTransitionItem {
  id: string
  workflow_id: string
  from_state_id: string
  to_state_id: string
}

export interface BackupItem {
  id: string
  backup_type: string
  size_bytes: number
  status: string
  created_at: string
}

export interface SavedViewItem {
  id: string
  name: string
  config_json: string
  created_at: string
}

export interface SearchMatch {
  document_id: string
  document_title: string
  chunk_index: number
  content: string
  score: number
}

export interface SearchResponse {
  query: string
  summary: string
  results: SearchMatch[]
}

export interface IntegrationItem {
  id: string
  provider: 'google_drive' | 'sharepoint' | 'external_dms'
  base_url: string | null
  sync_cursor: string | null
  is_active: boolean
  updated_at: string
}

export interface WebhookSubscriptionItem {
  id: string
  url: string
  events: string[]
  is_active: boolean
  created_at: string
}

export interface WebhookDeliveryItem {
  id: string
  subscription_id: string
  event: string
  status_code: number
  success: boolean
  response_body: string
  created_at: string
}

export interface AuditLogItem {
  id: string
  actor_user_id: string
  action: string
  resource_type: string
  resource_id: string
  created_at: string
}

export interface UserItem {
  id: string
  email: string
  role: 'admin' | 'editor' | 'viewer'
  is_active: boolean
  created_at: string
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string
): Promise<T> {
  const headers = new Headers(options.headers || {})
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(err.detail || `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  registerTenant(payload: {
    tenant_name: string
    tenant_slug: string
    admin_email: string
    admin_password: string
  }) {
    return request<AuthResponse>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  login(payload: { tenant_slug: string; email: string; password: string }) {
    return request<AuthResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    })
  },

  listFolders(token: string) {
    return request<FolderItem[]>('/api/v1/folders', {}, token)
  },

  createFolder(
    token: string,
    payload: {
      name: string
      parent_id: string | null
      abbreviation?: string | null
      is_physical_location?: boolean
      retention_months?: number | null
    }
  ) {
    return request<FolderItem>(
      '/api/v1/folders',
      { method: 'POST', body: JSON.stringify(payload) },
      token
    )
  },

  listDocuments(token: string) {
    return request<DocumentItem[]>('/api/v1/documents', {}, token)
  },

  uploadDocument(token: string, file: File, folderId: string | null) {
    const form = new FormData()
    form.append('file', file)
    if (folderId) {
      form.append('folder_id', folderId)
    }
    return request<DocumentItem>(
      '/api/v1/documents',
      { method: 'POST', body: form },
      token
    )
  },

  async fetchDocumentBlob(token: string, documentId: string): Promise<Blob> {
    const res = await fetch(`${API_BASE}/api/v1/documents/${documentId}/content`, {
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!res.ok) {
      throw new Error(`Unable to load document (${res.status})`)
    }
    return res.blob()
  },

  indexDocument(token: string, documentId: string) {
    return request<{ document_id: string; chunks_indexed: number }>(
      `/api/v1/documents/${documentId}/index`,
      { method: 'POST' },
      token
    )
  },

  semanticSearch(token: string, query: string, limit = 6) {
    return request<SearchResponse>(
      '/api/v1/search',
      { method: 'POST', body: JSON.stringify({ query, limit }) },
      token
    )
  },

  listIntegrations(token: string) {
    return request<IntegrationItem[]>('/api/v1/integrations', {}, token)
  },

  connectIntegration(
    token: string,
    provider: 'google_drive' | 'sharepoint' | 'external_dms',
    payload: { access_token: string; base_url?: string }
  ) {
    return request<IntegrationItem>(
      `/api/v1/integrations/${provider}`,
      { method: 'POST', body: JSON.stringify(payload) },
      token
    )
  },

  syncIntegration(token: string, provider: 'google_drive' | 'sharepoint' | 'external_dms') {
    return request<{ synced_count: number; next_cursor: string | null }>(
      `/api/v1/integrations/${provider}/sync`,
      { method: 'POST' },
      token
    )
  },

  listAuditLogs(token: string) {
    return request<AuditLogItem[]>('/api/v1/audit-logs', {}, token)
  },

  listUsers(token: string) {
    return request<UserItem[]>('/api/v1/users', {}, token)
  },

  createUser(
    token: string,
    payload: { email: string; password: string; role: 'admin' | 'editor' | 'viewer' }
  ) {
    return request<UserItem>(
      '/api/v1/users',
      { method: 'POST', body: JSON.stringify(payload) },
      token
    )
  },

  listWorkflows(token: string) {
    return request<WorkflowItem[]>('/api/v1/workflows', {}, token)
  },

  createWorkflow(token: string, payload: { name: string; description?: string; is_active?: boolean }) {
    return request<WorkflowItem>(
      '/api/v1/workflows',
      { method: 'POST', body: JSON.stringify(payload) },
      token
    )
  },

  toggleWorkflowActive(token: string, workflowId: string, is_active: boolean) {
    return request<WorkflowItem>(
      `/api/v1/workflows/${workflowId}/active`,
      { method: 'PATCH', body: JSON.stringify({ is_active }) },
      token
    )
  },

  listWorkflowStates(token: string) {
    return request<WorkflowStateItem[]>('/api/v1/workflow/states', {}, token)
  },

  createWorkflowState(
    token: string,
    payload: {
      workflow_id: string
      name: string
      color: string
      sequence: number
      applies_to: string
      requires_signature?: boolean
    }
  ) {
    return request<WorkflowStateItem>(
      '/api/v1/workflow/states',
      { method: 'POST', body: JSON.stringify(payload) },
      token
    )
  },

  signDocument(token: string, documentId: string, reason = 'Approved in archi-vite-v2') {
    return request<DocumentItem>(
      `/api/v1/documents/${documentId}/sign`,
      { method: 'POST', body: JSON.stringify({ reason }) },
      token
    )
  },

  listWorkflowTransitions(token: string) {
    return request<WorkflowTransitionItem[]>('/api/v1/workflow/transitions', {}, token)
  },

  createWorkflowTransition(
    token: string,
    payload: { workflow_id: string; from_state_id: string; to_state_id: string }
  ) {
    return request<WorkflowTransitionItem>(
      '/api/v1/workflow/transitions',
      { method: 'POST', body: JSON.stringify(payload) },
      token
    )
  },

  updateDocumentState(token: string, documentId: string, stateId: string) {
    return request<DocumentItem>(
      `/api/v1/documents/${documentId}/state`,
      { method: 'POST', body: JSON.stringify({ state_id: stateId }) },
      token
    )
  },

  importStructure(token: string, file: File) {
    const form = new FormData()
    form.append('file', file)
    return request<{ created_folders: number }>(
      '/api/v1/import/structure',
      { method: 'POST', body: form },
      token
    )
  },

  listBackups(token: string) {
    return request<BackupItem[]>('/api/v1/backups', {}, token)
  },

  createBackup(token: string, backupType = 'full') {
    return request<BackupItem>(
      `/api/v1/backups?backup_type=${encodeURIComponent(backupType)}`,
      { method: 'POST' },
      token
    )
  },

  listSavedViews(token: string) {
    return request<SavedViewItem[]>('/api/v1/views', {}, token)
  },

  createSavedView(token: string, name: string, config_json: string) {
    return request<SavedViewItem>(
      '/api/v1/views',
      { method: 'POST', body: JSON.stringify({ name, config_json }) },
      token
    )
  },

  async deleteSavedView(token: string, viewId: string) {
    const res = await fetch(`${API_BASE}/api/v1/views/${viewId}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
  },

  listWebhooks(token: string) {
    return request<WebhookSubscriptionItem[]>('/api/v1/webhooks', {}, token)
  },

  createWebhook(token: string, payload: { url: string; secret: string; events: string[] }) {
    return request<WebhookSubscriptionItem>(
      '/api/v1/webhooks',
      { method: 'POST', body: JSON.stringify(payload) },
      token
    )
  },

  listWebhookDeliveries(token: string) {
    return request<WebhookDeliveryItem[]>('/api/v1/webhooks/deliveries', {}, token)
  },

  triggerTestWebhook(token: string, event = 'document.uploaded') {
    return request<WebhookDeliveryItem[]>(
      '/api/v1/webhooks/test',
      { method: 'POST', body: JSON.stringify({ event }) },
      token
    )
  },
}
