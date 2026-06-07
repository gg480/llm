import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type ProjectInfo } from '../../lib/api'

function statusColor(status: string): string {
  switch (status) {
    case 'active': return 'bg-green-900 text-green-300'
    case 'paused': return 'bg-yellow-900 text-yellow-300'
    case 'archived': return 'bg-gray-700 text-gray-400'
    default: return 'bg-gray-700 text-gray-300'
  }
}

function formatDate(iso: string): string {
  return iso.slice(0, 19).replace('T', ' ')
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
                  <span>会话数</span>
                  <span className="text-gray-300">{p.session_count ?? '-'}</span>
                </div>
                <div className="flex justify-between">
                  <span>指令数</span>
                  <span className="text-gray-300">{p.instruction_count ?? '-'}</span>
                </div>
                <div className="flex justify-between">
                  <span>Prompt数</span>
                  <span className="text-gray-300">{p.prompt_count ?? '-'}</span>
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
