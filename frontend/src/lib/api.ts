const BASE = '/api/v1'
const V2_BASE = '/api/v2'

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`)
  const json = await res.json()
  if (!json.success) throw new Error(json.error || '请求失败')
  return json.data as T
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const json = await res.json()
  if (!json.success) throw new Error(json.error || '请求失败')
  return json.data as T
}

async function getV2<T>(path: string): Promise<T> {
  const res = await fetch(`${V2_BASE}${path}`)
  const json = await res.json()
  if (!json.success) throw new Error(json.error || '请求失败')
  return json.data as T
}

async function postV2<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${V2_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const json = await res.json()
  if (!json.success) throw new Error(json.error || '请求失败')
  return json.data as T
}

export type StreamCallback = {
  onToken: (token: string) => void
  onDone: () => void
  onError: (error: string) => void
}

export function chatStream(
  body: { task_id: string; message: string; temperature?: number; max_tokens?: number },
  callbacks: StreamCallback,
): AbortController {
  const controller = new AbortController()

  fetch(`${BASE}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal: controller.signal,
  }).then(async (response) => {
    if (!response.ok) {
      callbacks.onError(`HTTP ${response.status}`)
      return
    }

    const reader = response.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed.startsWith('data: ')) continue
        const payload = trimmed.slice(6)
        try {
          const event = JSON.parse(payload)
          if (event.type === 'token') {
            callbacks.onToken(event.content)
          } else if (event.type === 'done') {
            callbacks.onDone()
            return
          } else if (event.type === 'error') {
            callbacks.onError(event.message || '服务端错误')
            return
          }
        } catch {
          // skip malformed chunks
        }
      }
    }
  }).catch((err) => {
    if (err.name !== 'AbortError') {
      callbacks.onError(err.message)
    }
  })

  return controller
}

export interface ModelInfo {
  provider: string
  model: string
  tier: string
  available: boolean
  cost_input: number
  cost_output: number
}

export interface TaskInfo {
  id: string
  name: string
  description: string
}

export interface CallRecord {
  id: number
  timestamp: string
  task_id: string
  task_name: string
  provider: string
  model: string
  input_tokens: number
  output_tokens: number
  cost: number
  latency_ms: number
  error: string | null
  status: string
}

export interface ChatResult {
  content: string
  model: string
  input_tokens: number
  output_tokens: number
  cost: number
  latency_ms: number
  error: string | null
  quality_score: number
  quality_breakdown: string
  confirmed_intent?: string
  context_used?: boolean
  context_files?: number
}

export interface CostData {
  by_provider: { provider: string; total: number; calls: number }[]
  by_date: { date: string; total: number }[]
}

export interface CacheStats {
  entries: number
  expired: number
  hits: number
  misses: number
  hit_rate: number
}

export interface Stats {
  total_calls: number
  error_calls: number
  error_rate: number
  total_cost: number
  active_models: number
}

export interface ClarifyOption {
  intent: string
  label: string
  reason: string
}

export interface ClarifyResult {
  intent: string
  confidence: number
  source: string
  reason: string
  clarification_needed: boolean
  clarification?: {
    prompt: string
    options: ClarifyOption[]
  }
}

export interface CaseRecordV2 {
  id: number
  intent: string
  user_input: string
  response_content: string
  provider: string
  model: string
  input_tokens: number
  output_tokens: number
  cost: number
  latency_ms: number
  quality_score: number
  tags: string[]
  summary: string
  source: string
  created_at: string
}

export interface PatternResult {
  name: string
  intent: string
  description: string
  recommended_model: string
  confidence: number
  sample_count: number
}

export interface DailyReview {
  date: string
  total_calls: number
  total_cost: number
  total_saved: number
  quality_distribution: Record<string, number>
  top_models: { model: string; calls: number }[]
  suggestions: string[]
}

export interface ScribeStats {
  total_cases: number
  total_patterns: number
  avg_quality: number
  avg_quality_score: number
  total_cost: number
}

export interface EnhanceResult {
  enhanced_message: string
  original_message: string
  intent_label: string
  confidence: number
  is_enhanced: boolean
  routing_hint: string
  source_used: string[]
  latency_ms: number
}

export interface RecordCallData {
  intent?: string
  user_input: string
  response_content: string
  provider?: string
  model?: string
  input_tokens?: number
  output_tokens?: number
  cost?: number
  latency_ms?: number
  quality_score?: number
  tags?: string[]
  source?: string
}

export interface LogDecisionData {
  sprint: string
  decision: string
  assumption: string
  verification_method?: string
  verification_result?: string
}

/** 路由决策记录 — 包含决策链路信息的调用记录 */
export interface RoutingCallRecord extends CallRecord {
  decision_source?: string
  intent_label?: string
  user_input?: string
  route_source?: 'intent' | 'task' | 'pattern' | 'rule' | string
  final_model?: string
}

/** 决策网关连接状态 */
export interface GateWayStatus {
  connected: boolean
  latency_ms: number
  last_check: string
}

/** 路由来源统计 */
export interface RoutingStats {
  intent: number
  task: number
  pattern: number
  rule: number
  total: number
}

export interface ProjectInfo {
  id: string
  name: string
  description: string
  status: 'active' | 'paused' | 'archived'
  baseline_version: string
  data_source: 'trae_export' | 'autorunning_scribe'
  created_at: string
  updated_at: string
  session_count?: number
  instruction_count?: number
  prompt_count?: number
}

export interface ProjectEvent {
  id: number
  project_id: string
  event_type: 'requirement_change' | 'milestone' | 'decision' | 'note'
  content: string
  source: string
  timestamp: string
}

export interface Baseline {
  id: string
  project_id: string
  version: string
  snapshot: Record<string, unknown>
  created_at: string
}

export interface SessionInfo {
  id: string
  project_id: string
  started_at: string
  ended_at: string
  total_prompts: number
  status: string
}

export interface PromptInfo {
  id: number
  session_id: string
  sequence: number
  role: string
  content: string
  model: string
  intent: string
  decision_source: string
  has_tool_calls: boolean
  input_tokens: number
  output_tokens: number
  latency_ms: number
  created_at: string
}

export interface FileChangeInfo {
  id: number
  prompt_id: number
  file_path: string
  change_type: string
  diff_summary: string
  created_at: string
}

export interface LifelineEvent {
  id: number
  project_id: string
  session_id: string
  prompt_id: number | null
  event_type: string
  description: string
  detail: Record<string, unknown> | null
  source: string
  timestamp: string
  prompt_content?: string
  prompt_intent?: string
  prompt_model?: string
  decision_source?: string
}

/** 项目聚合层 — 演变时间线 */
export interface StateDiffSummary {
  added_files: string[]
  modified_files: string[]
  deleted_files: string[]
  feature_changes: string[]
}

export interface TimelineItem {
  id: number
  sequence: number
  summary: string
  prompt_count: number
  file_change_count: number
  phase_id: number | null
  phase_name: string
  created_at: string
  state_diff: StateDiffSummary
}

export interface TimelineResponse {
  project_id: string
  total_instructions: number
  direction: 'forward' | 'reverse'
  items: TimelineItem[]
}

/** 项目聚合层 — 阶段 */
export interface Phase {
  id: number
  project_id: string
  name: string
  sequence: number
  status: 'pending' | 'active' | 'completed'
  milestone_event_id: number | null
  milestone_description: string | null
  instruction_count: number
  total_instructions: number
  started_at: string
  completed_at: string | null
}

/** 项目聚合层 — 文件变更 */
export interface FileChangeSummary {
  file_path: string
  change_count: number
  change_types: { added: number; modified: number; deleted: number }
  last_changed_at: string
  related_instructions: number[]
}

export interface FileChangesResponse {
  project_id: string
  total_files_changed: number
  total_changes: number
  files: FileChangeSummary[]
}

/** 项目聚合层 — 状态快照 */
export interface ProjectState {
  project_id: string
  version: number
  total_files: number
  total_instructions: number
  total_file_changes: number
  module_distribution: Record<string, { files: number; changes: number }>
  feature_inventory: { name: string; status: string; files: string[] }[]
  change_stats: { added: number; modified: number; deleted: number }
  phase_status: { completed_phases: number; active_phase: string | null; total_phases: number }
  latest_instruction_at: string
  snapshot_at: string
}

/** 项目聚合层 — 指令列表 */
export interface Instruction {
  id: number
  sequence: number
  summary: string
  full_input: string
  prompt_count: number
  file_change_count: number
  phase_id: number | null
  phase_name: string
  before_state: ProjectState
  after_state: ProjectState
  state_diff: StateDiffSummary
  created_at: string
}

export interface InstructionsResponse {
  project_id: string
  total: number
  items: Instruction[]
}

async function put<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const json = await res.json()
  if (!json.success) throw new Error(json.error || '请求失败')
  return json.data as T
}

async function del<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { method: 'DELETE' })
  const json = await res.json()
  if (!json.success) throw new Error(json.error || '请求失败')
  return json.data as T
}

export const api = {
  models: () => get<ModelInfo[]>('/models'),
  tasks: () => get<TaskInfo[]>('/tasks'),
  chat: (data: { task_id: string; message: string; temperature?: number; max_tokens?: number }) =>
    post<ChatResult>('/chat', data),
  clarify: (message: string) =>
    post<ClarifyResult>('/chat/clarify', { message }),
  clarifyAndChat: (message: string, confirmed_intent: string) =>
    post<ChatResult>('/chat/clarify-and-chat', { message, confirmed_intent }),
  calls: (limit?: number) => get<CallRecord[]>(`/calls?limit=${limit ?? 50}`),
  costs: () => get<CostData>('/costs'),
  quality: () => get<string>('/quality'),
  optimize: () => get<string>('/optimize'),
  stats: () => get<Stats>('/stats'),
  getCacheStats: () => get<CacheStats>('/cache/stats'),

  recordCall: (data: RecordCallData) => postV2<{ id: number }>('/calls/record', data),
  searchCases: (q: string, tags?: string[], limit?: number) => {
    const params = new URLSearchParams({ q, limit: String(limit ?? 20) })
    if (tags?.length) params.set('tags', tags.join(','))
    return getV2<CaseRecordV2[]>(`/cases?${params}`)
  },
  getPatterns: (minSamples?: number) => getV2<PatternResult[]>(`/patterns?min_samples=${minSamples ?? 10}`),
  getDailyReview: (date?: string) => getV2<DailyReview>(`/review/daily${date ? `?date=${date}` : ''}`),
  getScribeStats: () => getV2<ScribeStats>('/stats'),
  logDecision: (data: LogDecisionData) => postV2<{ id: number }>('/decisions', data),

  enhance: (message: string) => post<EnhanceResult>('/enhance', { message }),

  /** 获取路由决策详情列表（调用记录 + 决策链路信息） */
  routingDecisions: (limit?: number) => get<RoutingCallRecord[]>(`/calls?limit=${limit ?? 50}`),

  /** 项目管理 */
  projects: () => get<ProjectInfo[]>('/projects'),
  createProject: (data: { name: string; description: string; data_source: string }) =>
    post<ProjectInfo>('/projects', data),
  getProject: (id: string) => get<ProjectInfo>(`/projects/${id}`),
  updateProject: (id: string, data: Partial<ProjectInfo>) =>
    put<ProjectInfo>(`/projects/${id}`, data),
  deleteProject: (id: string) => del<{ deleted: boolean }>(`/projects/${id}`),
  listEvents: (projectId: string, eventType?: string) => {
    const params = eventType ? `?event_type=${eventType}` : ''
    return get<ProjectEvent[]>(`/projects/${projectId}/events${params}`)
  },
  addEvent: (projectId: string, data: { event_type: string; content: string; source?: string }) =>
    post<ProjectEvent>(`/projects/${projectId}/events`, data),
  listBaselines: (projectId: string) =>
    get<Baseline[]>(`/projects/${projectId}/baselines`),
  createBaseline: (projectId: string, data: { version: string; snapshot?: Record<string, unknown> }) =>
    post<Baseline>(`/projects/${projectId}/baselines`, data),

  /** 生命线 API */
  getProjectLifeline: (projectId: string, limit?: number) =>
    get<LifelineEvent[]>(`/projects/${projectId}/lifeline?limit=${limit ?? 200}`),
  listSessions: (projectId: string) =>
    get<SessionInfo[]>(`/projects/${projectId}/sessions`),
  getSessionPrompts: (sessionId: string) =>
    get<PromptInfo[]>(`/sessions/${sessionId}/prompts`),
  getPromptFileChanges: (promptId: number) =>
    get<FileChangeInfo[]>(`/prompts/${promptId}/file-changes`),
  endSession: (sessionId: string) =>
    post<{ success: boolean }>(`/sessions/${sessionId}/end`, {}),

  /** 检测决策网关连接状态（通过 enhance 端点间接验证） */
  getGatewayStatus: async (): Promise<GateWayStatus> => {
    const start = Date.now()
    try {
      await post<EnhanceResult>('/enhance', { message: 'ping' })
      return {
        connected: true,
        latency_ms: Date.now() - start,
        last_check: new Date().toISOString(),
      }
    } catch {
      return {
        connected: false,
        latency_ms: Date.now() - start,
        last_check: new Date().toISOString(),
      }
    }
  },

  /** 项目聚合层 API — 演变时间线 */
  getProjectTimeline: (id: string, direction?: string, limit?: number, offset?: number) =>
    get<TimelineResponse>(`/projects/${id}/timeline?direction=${direction ?? 'forward'}&limit=${limit ?? 50}&offset=${offset ?? 0}`),

  /** 项目聚合层 API — 阶段列表 */
  getProjectPhases: (id: string) =>
    get<Phase[]>(`/projects/${id}/phases`),

  /** 项目聚合层 API — 文件变更全景 */
  getProjectFileChanges: (id: string, sortBy?: string, limit?: number) =>
    get<FileChangesResponse>(`/projects/${id}/file-changes?sort_by=${sortBy ?? 'count'}&limit=${limit ?? 50}`),

  /** 项目聚合层 API — 当前状态快照 */
  getProjectState: (id: string) =>
    get<ProjectState>(`/projects/${id}/state`),

  /** 项目聚合层 API — 指令列表 */
  getProjectInstructions: (id: string, limit?: number, offset?: number) =>
    get<InstructionsResponse>(`/projects/${id}/instructions?limit=${limit ?? 50}&offset=${offset ?? 0}`),

  // ── MIP 多项目管理 ──

  /** MIP: 项目卡片列表（含实时探活状态） */
  mipList: () => get<MIPProjectCard[]>('/mip/projects'),

  /** MIP: 获取单个项目详情 + 实时状态 */
  mipGet: (id: string) => get<{ data: MIPProject; status: MIPProjectStatus }>(
    `/mip/projects/${id}`,
  ).then(r => r as unknown as { data: MIPProject; status: MIPProjectStatus }),

  /** MIP: 手动注册项目 */
  mipCreate: (data: { name: string; project_path: string; start_command: string; port?: number; description?: string }) =>
    post<MIPProject>('/mip/projects', data),

  /** MIP: 更新项目 */
  mipUpdate: (id: string, data: Record<string, unknown>) =>
    post<MIPProject>(`/mip/projects/${id}`, data),

  /** MIP: 删除项目 */
  mipDelete: (id: string) => del<{ deleted: boolean }>(`/mip/projects/${id}`),

  /** MIP: 触发自动扫描 */
  mipScan: () => post<MIPScanResult>('/mip/scan', {}),

  /** MIP: 批量探活 */
  mipHealth: () => get<Record<string, MIPProjectStatus>>('/mip/health'),

  /** MIP: 单项目探活 */
  mipHealthOne: (id: string) => get<MIPProjectStatus>(`/mip/projects/${id}/health`),

  /** MIP: 启动项目 */
  mipStart: (id: string) => post<MIPControlResult>(`/mip/projects/${id}/start`, {}),

  /** MIP: 停止项目 */
  mipStop: (id: string) => post<MIPControlResult>(`/mip/projects/${id}/stop`, {}),

  /** MIP: 重启项目 */
  mipRestart: (id: string) => post<MIPControlResult>(`/mip/projects/${id}/restart`, {}),

  /** MIP: 调用记录列表 */
  mipInvocations: (projectPath?: string, limit = 50) =>
    get<MIPInvocation[]>(`/mip/invocations?project_path=${projectPath ?? ''}&limit=${limit}`),

  /** MIP: 记录调用映射 */
  mipRecordInvocation: (data: { project_path: string; project_name: string; source?: string; intent?: string }) =>
    post<{ id: number }>('/mip/invocations', data),

  /** MIP: 错误模式列表 */
  mipErrors: (projectId?: string, status?: string) =>
    get<MIPErrorPattern[]>(`/mip/errors?project_id=${projectId ?? ''}&status=${status ?? ''}`),

  /** MIP: 标记错误已解决 */
  mipResolveError: (id: number) => post<{ resolved: boolean }>(`/mip/errors/${id}/resolve`, {}),

  /** MIP: 事件日志 */
  mipEvents: (projectId?: string, eventType?: string, limit = 50) =>
    get<MIPEvent[]>(`/mip/events?project_id=${projectId ?? ''}&event_type=${eventType ?? ''}&limit=${limit}`),
}

/** 成本显示：美元转人民币（汇率 7.2） */
export function formatRMB(dollars: number): string {
  return `¥${(dollars || 0).toFixed(2)}`
}

// ── MIP 类型 ──

export interface MIPProject {
  id: string; name: string; description: string
  project_path: string; start_command: string
  port: number | null; secondary_ports: number[]
  auto_detected: boolean; health_check_url: string
  fingerprint: string; understood: boolean
  last_call_time: string | null
  created_at: string; updated_at: string
}

export interface MIPProjectStatus {
  port_status: 'running' | 'stopped' | 'error'
  pid: number | null; port_conflict: boolean
  http_healthy: boolean | null; last_check_at: string | null
  error_message: string
}

export interface MIPProjectCard {
  id: string; name: string; description: string
  project_path: string; port_status: string
  start_command: string; last_call_time: string | null
  has_detail_in_llm: boolean; llm_project_id: string | null
}

export interface MIPScanResult {
  new_projects: MIPProject[]
  removed_projects: string[]
  updated_projects: string[]
  total_scanned: number
}

export interface MIPInvocation {
  id: number; project_path: string; project_name: string
  source: string; intent: string
  call_time: string; duration_ms: number
}

export interface MIPErrorPattern {
  id: number; project_id: string; error_signature: string
  count: number; first_seen: string; last_seen: string
  sample_messages: string[]; status: 'active' | 'resolved'
}

export interface MIPEvent {
  id: number; project_id: string; event_type: string
  detail: string; created_at: string
}

export interface MIPControlResult {
  message: string; pid?: number | null
}
