import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api, type ProjectInfo, type SessionInfo, type LifelineEvent, type FileChangeInfo } from '../lib/api'

function statusColor(status: string): string {
  switch (status) {
    case 'active': return 'bg-green-900 text-green-300'
    case 'paused': return 'bg-yellow-900 text-yellow-300'
    case 'archived': return 'bg-gray-700 text-gray-400'
    default: return 'bg-gray-700 text-gray-300'
  }
}

function sessionStatusColor(status: string): string {
  switch (status) {
    case 'active': return 'bg-green-800 text-green-300'
    case 'completed': return 'bg-gray-700 text-gray-400'
    default: return 'bg-gray-700 text-gray-300'
  }
}

function eventIcon(type: string): string {
  switch (type) {
    case 'prompt_sent': return '💬'
    case 'file_change': return '✏️'
    case 'decision': return '🧠'
    case 'milestone': return '🏁'
    case 'note': return '📝'
    default: return '•'
  }
}

function eventColor(type: string): string {
  switch (type) {
    case 'prompt_sent': return 'border-l-blue-500'
    case 'file_change': return 'border-l-green-500'
    case 'decision': return 'border-l-purple-500'
    case 'milestone': return 'border-l-yellow-500'
    case 'note': return 'border-l-gray-500'
    default: return 'border-l-gray-500'
  }
}

function changeTypeColor(type: string): string {
  switch (type) {
    case 'create': return 'text-green-400'
    case 'modify': return 'text-yellow-400'
    case 'delete': return 'text-red-400'
    default: return 'text-gray-400'
  }
}

function changeTypeLabel(type: string): string {
  switch (type) {
    case 'create': return '新建'
    case 'modify': return '修改'
    case 'delete': return '删除'
    default: return type
  }
}

function formatDate(iso: string): string {
  return iso.slice(0, 19).replace('T', ' ')
}

function truncate(text: string, max: number): string {
  if (text.length <= max) return text
  return text.slice(0, max) + '...'
}

export function Projects() {
  const [projects, setProjects] = useState<ProjectInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [creating, setCreating] = useState(false)
  const [createMsg, setCreateMsg] = useState('')
  const [form, setForm] = useState({ name: '', description: '', data_source: 'autorunning_scribe' as string })
  const navigate = useNavigate()

  function load() {
    setLoading(true)
    setError('')
    api.projects()
      .then(setProjects)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    setCreating(true)
    setCreateMsg('')
    api.createProject(form)
      .then(() => {
        setShowCreate(false)
        setForm({ name: '', description: '', data_source: 'autorunning_scribe' })
        load()
      })
      .catch(e => setCreateMsg(`失败: ${e.message}`))
      .finally(() => setCreating(false))
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">开发生命线</h2>
        <button
          onClick={() => setShowCreate(true)}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
        >
          新建项目
        </button>
      </div>

      {loading && <p className="text-gray-500">加载中...</p>}
      {error && <p className="text-red-400">{error}</p>}

      {!loading && !error && projects.length === 0 && (
        <p className="text-gray-500">暂无项目，点击"新建项目"创建</p>
      )}

      {!loading && !error && projects.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map(p => (
            <div
              key={p.id}
              onClick={() => navigate(`/projects/${p.id}`)}
              className="bg-gray-800 rounded-xl border border-gray-700 p-5 cursor-pointer hover:border-blue-600 transition-colors"
            >
              <div className="flex items-start justify-between mb-3">
                <h3 className="text-lg font-semibold text-white truncate flex-1 mr-2">{p.name}</h3>
                <span className={`px-2 py-0.5 rounded text-xs shrink-0 ${statusColor(p.status)}`}>
                  {p.status}
                </span>
              </div>
              {p.description && (
                <p className="text-gray-400 text-sm mb-3 line-clamp-2">{p.description}</p>
              )}
              <div className="flex flex-col gap-1.5 text-xs text-gray-500">
                <div className="flex justify-between">
                  <span>基线版本</span>
                  <span className="text-gray-300">{p.baseline_version || '-'}</span>
                </div>
                <div className="flex justify-between">
                  <span>数据来源</span>
                  <span className="text-gray-300">{p.data_source === 'trae_export' ? 'Trae 导出' : 'AutoRunning 书记员'}</span>
                </div>
                <div className="flex justify-between">
                  <span>创建时间</span>
                  <span className="text-gray-300">{formatDate(p.created_at)}</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={() => setShowCreate(false)}>
          <div className="bg-gray-800 rounded-xl border border-gray-700 p-6 max-w-md w-full mx-4" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">新建项目</h3>
              <button onClick={() => setShowCreate(false)} className="text-gray-400 hover:text-white text-xl leading-none">&times;</button>
            </div>
            <form onSubmit={handleCreate} className="flex flex-col gap-3">
              <input
                className="bg-gray-700 rounded-lg px-3 py-2 text-white placeholder-gray-400"
                placeholder="项目名称 *"
                value={form.name}
                onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                required
              />
              <textarea
                className="bg-gray-700 rounded-lg px-3 py-2 text-white placeholder-gray-400 min-h-[60px]"
                placeholder="项目描述"
                value={form.description}
                onChange={e => setForm(f => ({ ...f, description: e.target.value }))}
              />
              <select
                className="bg-gray-700 rounded-lg px-3 py-2 text-white"
                value={form.data_source}
                onChange={e => setForm(f => ({ ...f, data_source: e.target.value }))}
              >
                <option value="autorunning_scribe">AutoRunning 书记员</option>
                <option value="trae_export">Trae 导出</option>
              </select>
              <div className="flex gap-3">
                <button
                  type="submit"
                  disabled={creating}
                  className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
                >
                  {creating ? '创建中...' : '创建'}
                </button>
                {createMsg && <span className="self-center text-sm text-red-400">{createMsg}</span>}
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

export function ProjectDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const [project, setProject] = useState<ProjectInfo | null>(null)
  const [projectLoading, setProjectLoading] = useState(true)
  const [projectError, setProjectError] = useState('')

  const [sessions, setSessions] = useState<SessionInfo[]>([])
  const [sessionsLoading, setSessionsLoading] = useState(false)

  const [selectedSessionId, setSelectedSessionId] = useState<string | null>(null)

  const [lifeline, setLifeline] = useState<LifelineEvent[]>([])
  const [lifelineLoading, setLifelineLoading] = useState(false)
  const [lifelineError, setLifelineError] = useState('')

  const [expandedEventId, setExpandedEventId] = useState<number | null>(null)
  const [fileChanges, setFileChanges] = useState<Record<number, FileChangeInfo[]>>({})
  const [fileChangesLoading, setFileChangesLoading] = useState<Record<number, boolean>>({})

  useEffect(() => {
    if (!id) return
    setProjectLoading(true)
    setProjectError('')
    api.getProject(id)
      .then(p => {
        setProject(p)
        loadSessions()
        loadLifeline()
      })
      .catch(e => setProjectError(e.message))
      .finally(() => setProjectLoading(false))
  }, [id])

  function loadSessions() {
    if (!id) return
    setSessionsLoading(true)
    api.listSessions(id)
      .then(setSessions)
      .catch(() => {})
      .finally(() => setSessionsLoading(false))
  }

  function loadLifeline() {
    if (!id) return
    setLifelineLoading(true)
    setLifelineError('')
    api.getProjectLifeline(id)
      .then(setLifeline)
      .catch(e => setLifelineError(e.message))
      .finally(() => setLifelineLoading(false))
  }

  function handleSelectSession(sessionId: string) {
    setSelectedSessionId(sessionId === selectedSessionId ? null : sessionId)
    setExpandedEventId(null)
    setFileChanges({})
  }

  function handleToggleExpand(eventId: number, promptId: number | null) {
    if (expandedEventId === eventId) {
      setExpandedEventId(null)
      return
    }
    setExpandedEventId(eventId)
    if (promptId && !fileChanges[promptId]) {
      setFileChangesLoading(f => ({ ...f, [promptId]: true }))
      api.getPromptFileChanges(promptId)
        .then(fcs => setFileChanges(fc => ({ ...fc, [promptId]: fcs })))
        .catch(() => {})
        .finally(() => setFileChangesLoading(f => ({ ...f, [promptId]: false })))
    }
  }

  const filteredEvents = selectedSessionId
    ? lifeline.filter(e => e.session_id === selectedSessionId)
    : lifeline

  const selectedSession = selectedSessionId
    ? sessions.find(s => s.id === selectedSessionId)
    : null

  if (projectLoading) return <p className="text-gray-500">加载中...</p>
  if (projectError) return <p className="text-red-400">{projectError}</p>
  if (!project) return <p className="text-gray-500">项目不存在</p>

  return (
    <div>
      <button
        onClick={() => navigate('/projects')}
        className="text-gray-400 hover:text-white mb-4 inline-flex items-center gap-1 text-sm transition-colors"
      >
        &larr; 返回项目列表
      </button>

      <div className="bg-gray-800 rounded-xl border border-gray-700 p-5 mb-6">
        <div className="flex items-start justify-between mb-3">
          <div>
            <h2 className="text-2xl font-bold text-white">{project.name}</h2>
            {project.description && <p className="text-gray-400 mt-1">{project.description}</p>}
          </div>
          <span className={`px-2 py-0.5 rounded text-xs ${statusColor(project.status)}`}>
            {project.status}
          </span>
        </div>
        <div className="flex gap-6 text-sm text-gray-400">
          <div>
            <span className="text-gray-500">ID: </span>
            <span className="text-gray-300">{project.id}</span>
          </div>
          <div>
            <span className="text-gray-500">数据来源: </span>
            <span className="text-gray-300">{project.data_source === 'trae_export' ? 'Trae 导出' : 'AutoRunning 书记员'}</span>
          </div>
          <div>
            <span className="text-gray-500">基线版本: </span>
            <span className="text-gray-300">{project.baseline_version || '-'}</span>
          </div>
          <div>
            <span className="text-gray-500">创建时间: </span>
            <span className="text-gray-300">{formatDate(project.created_at)}</span>
          </div>
        </div>
      </div>

      <div className="flex gap-6">
        <div className="w-72 shrink-0">
          <div className="bg-gray-800 rounded-xl border border-gray-700 overflow-hidden">
            <div className="px-4 py-3 border-b border-gray-700 flex items-center justify-between">
              <h3 className="font-semibold text-sm text-gray-200">会话列表</h3>
              <span className="text-xs text-gray-500">{sessions.length}</span>
            </div>
            {sessionsLoading && (
              <div className="p-4 text-sm text-gray-500">加载中...</div>
            )}
            {!sessionsLoading && sessions.length === 0 && (
              <div className="p-4 text-sm text-gray-500">暂无会话</div>
            )}
            {!sessionsLoading && sessions.length > 0 && (
              <div className="max-h-[600px] overflow-y-auto">
                {sessions.map(s => (
                  <div
                    key={s.id}
                    onClick={() => handleSelectSession(s.id)}
                    className={`px-4 py-3 border-b border-gray-700/50 cursor-pointer transition-colors ${
                      selectedSessionId === s.id
                        ? 'bg-blue-900/30 border-l-2 border-l-blue-500'
                        : 'hover:bg-gray-700'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className={`px-1.5 py-0.5 rounded text-xs ${sessionStatusColor(s.status)}`}>
                        {s.status}
                      </span>
                      <span className="text-xs text-gray-500">{formatDate(s.started_at)}</span>
                    </div>
                    <div className="text-xs text-gray-400">
                      <span className="text-gray-500">提示词: </span>
                      <span className="text-gray-300">{s.total_prompts}</span>
                    </div>
                    {s.ended_at && (
                      <div className="text-xs text-gray-600 mt-0.5">
                        结束: {formatDate(s.ended_at)}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="flex-1 min-w-0">
          {selectedSession && (
            <div className="mb-3 flex items-center gap-2 text-sm text-gray-400">
              <span className="text-gray-500">当前会话: </span>
              <span className="text-gray-300 font-mono">{selectedSession.id}</span>
              {selectedSession.status === 'active' && (
                <button
                  onClick={() => {
                    api.endSession(selectedSession.id).then(() => {
                      loadSessions()
                    }).catch(() => {})
                  }}
                  className="ml-auto px-3 py-1 bg-red-800 text-red-300 rounded text-xs hover:bg-red-700 transition-colors"
                >
                  结束会话
                </button>
              )}
            </div>
          )}

          {!selectedSessionId && (
            <div className="mb-3 text-sm text-gray-500">
              选择一个会话查看生命线，或浏览全部事件
            </div>
          )}

          {lifelineLoading && <p className="text-gray-500 text-sm">加载生命线...</p>}
          {lifelineError && <p className="text-red-400 text-sm">{lifelineError}</p>}

          {!lifelineLoading && !lifelineError && filteredEvents.length === 0 && (
            <p className="text-gray-500 text-sm">暂无生命线事件</p>
          )}

          {!lifelineLoading && !lifelineError && filteredEvents.length > 0 && (
            <div className="space-y-1">
              {filteredEvents.slice(0, 200).map(e => (
                <div key={e.id}>
                  <div
                    onClick={() => handleToggleExpand(e.id, e.prompt_id)}
                    className={`border-l-4 ${eventColor(e.event_type)} pl-4 py-3 pr-3 rounded-r-lg bg-gray-800/50 hover:bg-gray-800 cursor-pointer transition-colors`}
                  >
                    <div className="flex items-center gap-2 mb-0.5">
                      <span className="text-xs">{eventIcon(e.event_type)}</span>
                      <span className={`px-1.5 py-0.5 rounded text-xs ${
                        e.event_type === 'prompt_sent' ? 'bg-blue-800 text-blue-200' :
                        e.event_type === 'file_change' ? 'bg-green-800 text-green-200' :
                        e.event_type === 'decision' ? 'bg-purple-800 text-purple-200' :
                        e.event_type === 'milestone' ? 'bg-yellow-800 text-yellow-200' :
                        'bg-gray-700 text-gray-300'
                      }`}>
                        {e.event_type === 'prompt_sent' ? '提示词' :
                         e.event_type === 'file_change' ? '文件变更' :
                         e.event_type === 'decision' ? '决策' :
                         e.event_type === 'milestone' ? '里程碑' : '笔记'}
                      </span>
                      <span className="text-xs text-gray-500">{formatDate(e.timestamp)}</span>
                      {e.event_type === 'prompt_sent' && e.prompt_model && (
                        <span className="text-xs text-gray-600">{e.prompt_model}</span>
                      )}
                      {e.event_type === 'prompt_sent' && e.prompt_intent && (
                        <span className="text-xs bg-gray-700 text-blue-300 px-1.5 py-0.5 rounded">{e.prompt_intent}</span>
                      )}
                      {expandedEventId === e.id && (
                        <span className="ml-auto text-xs text-gray-500">收起</span>
                      )}
                    </div>
                    <p className="text-sm text-gray-300 leading-relaxed">
                      {truncate(e.description, 120)}
                    </p>
                    {e.source !== 'manual' && (
                      <span className="text-xs text-gray-600 mt-0.5 inline-block">{e.source}</span>
                    )}
                  </div>

                  {expandedEventId === e.id && (
                    <div className="ml-6 pl-4 border-l-2 border-gray-700 space-y-2 mb-2 mt-1">
                      {e.prompt_content && (
                        <div className="bg-gray-900 rounded-lg p-3">
                          <div className="text-xs text-gray-500 mb-1.5">完整提示词</div>
                          <pre className="text-sm text-gray-200 whitespace-pre-wrap font-sans leading-relaxed">{e.prompt_content}</pre>
                          {e.prompt_model && (
                            <div className="text-xs text-gray-500 mt-2">
                              模型: {e.prompt_model} · 决策来源: {e.decision_source || '-'}
                            </div>
                          )}
                        </div>
                      )}

                      {e.prompt_id && fileChangesLoading[e.prompt_id] && (
                        <p className="text-xs text-gray-500 pl-1">加载文件变更...</p>
                      )}

                      {e.prompt_id && fileChanges[e.prompt_id] && fileChanges[e.prompt_id].length > 0 && (
                        <div className="space-y-1.5">
                          <div className="text-xs text-gray-500 pl-1">关联文件变更 ({fileChanges[e.prompt_id].length})</div>
                          {fileChanges[e.prompt_id].map(fc => (
                            <div key={fc.id} className="bg-gray-800 rounded-lg border border-gray-700 p-2.5">
                              <div className="flex items-center gap-2 text-xs mb-1">
                                <span className={`font-mono ${changeTypeColor(fc.change_type)}`}>
                                  {changeTypeLabel(fc.change_type)}
                                </span>
                                <span className="text-gray-300 font-mono truncate">{fc.file_path}</span>
                                <span className="text-gray-600 ml-auto">{formatDate(fc.created_at)}</span>
                              </div>
                              {fc.diff_summary && (
                                <pre className="text-xs text-gray-400 whitespace-pre-wrap font-sans leading-relaxed bg-gray-900 rounded p-2 mt-1">
                                  {fc.diff_summary}
                                </pre>
                              )}
                            </div>
                          ))}
                        </div>
                      )}

                      {e.detail && Object.keys(e.detail).length > 0 && (
                        <div className="bg-gray-900 rounded-lg p-3">
                          <div className="text-xs text-gray-500 mb-1">详情</div>
                          <pre className="text-xs text-gray-400 whitespace-pre-wrap font-sans">{JSON.stringify(e.detail, null, 2)}</pre>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
