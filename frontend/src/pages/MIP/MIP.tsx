import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMIPList, useMIPControl } from './hooks'
import { api, MIPProjectCard } from '../../lib/api'

/** 状态色块 */
function StatusDot({ status }: { status: string }) {
  const colors: Record<string, string> = { running: 'bg-green-500', stopped: 'bg-gray-400', error: 'bg-red-500' }
  return <span className={`inline-block w-3 h-3 rounded-full ${colors[status] || 'bg-gray-400'}`} />
}

/** 单张项目卡片 */
function ProjectCard({ p, onRefresh }: { p: MIPProjectCard; onRefresh: () => void }) {
  const nav = useNavigate()
  const ctrl = useMIPControl(p.id)

  const handleAction = async (action: () => Promise<any>) => {
    await action()
    onRefresh()
  }

  return (
    <div
      className="bg-gray-800 rounded-xl p-5 border border-gray-700 hover:border-gray-500 transition-colors cursor-pointer"
      onClick={() => nav(`/mip/${p.id}`)}
    >
      <div className="flex items-start justify-between mb-3">
        <div>
          <h3 className="text-white font-semibold text-lg">{p.name}</h3>
          {p.description && (
            <p className="text-gray-400 text-sm mt-1 line-clamp-2">{p.description}</p>
          )}
        </div>
        <StatusDot status={p.port_status} />
      </div>

      <div className="space-y-1 text-sm text-gray-400 mb-4">
        <div className="flex justify-between">
          <span>状态</span>
          <span className={p.port_status === 'running' ? 'text-green-400' : p.port_status === 'error' ? 'text-red-400' : 'text-gray-400'}>
            {p.port_status === 'running' ? '运行中' : p.port_status === 'error' ? '异常' : '已停止'}
          </span>
        </div>
        <div className="flex justify-between">
          <span>路径</span>
          <span className="text-gray-300 truncate max-w-[200px]" title={p.project_path}>{p.project_path}</span>
        </div>
        {p.start_command && (
          <div className="flex justify-between">
            <span>启动命令</span>
            <span className="text-gray-300 truncate max-w-[200px]" title={p.start_command}>{p.start_command}</span>
          </div>
        )}
        {p.last_call_time && (
          <div className="flex justify-between">
            <span>最后调用</span>
            <span className="text-gray-300">{new Date(p.last_call_time).toLocaleString()}</span>
          </div>
        )}
      </div>

      <div className="flex gap-2" onClick={e => e.stopPropagation()}>
        {p.port_status === 'running' ? (
          <>
            <button onClick={() => handleAction(ctrl.stop)} disabled={ctrl.operating}
              className="flex-1 px-3 py-1.5 rounded bg-yellow-700 hover:bg-yellow-600 text-white text-sm disabled:opacity-50">
              停止
            </button>
            <button onClick={() => handleAction(ctrl.restart)} disabled={ctrl.operating}
              className="flex-1 px-3 py-1.5 rounded bg-blue-700 hover:bg-blue-600 text-white text-sm disabled:opacity-50">
              重启
            </button>
          </>
        ) : (
          <button onClick={() => handleAction(ctrl.start)} disabled={ctrl.operating}
            className="flex-1 px-3 py-1.5 rounded bg-green-700 hover:bg-green-600 text-white text-sm disabled:opacity-50">
            启动
          </button>
        )}
      </div>
    </div>
  )
}

export function MIP() {
  const { list, loading, error, reload } = useMIPList(30_000)
  const [search, setSearch] = useState('')
  const [sortBy, setSortBy] = useState<'name' | 'status' | 'time'>('name')
  const [scanning, setScanning] = useState(false)

  const filtered = list
    .filter(p => !search || p.name.toLowerCase().includes(search.toLowerCase()) || p.project_path.toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => {
      if (sortBy === 'status') return a.port_status.localeCompare(b.port_status)
      if (sortBy === 'time') return (b.last_call_time || '').localeCompare(a.last_call_time || '')
      return a.name.localeCompare(b.name)
    })

  const handleScan = async () => {
    setScanning(true)
    try {
      const result = await api.mipScan()
      alert(`扫描完成：发现 ${result.total_scanned} 个项目，新增 ${result.new_projects.length} 个`)
      reload()
    } catch { /* ignore */ } finally { setScanning(false) }
  }

  if (loading) return <div className="text-gray-400 p-4">加载中...</div>
  if (error) return <div className="text-red-400 p-4">加载失败: {error}</div>

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold text-white">MIP 管理</h2>
        <div className="flex gap-3 items-center">
          <input value={search} onChange={e => setSearch(e.target.value)}
            placeholder="搜索项目..."
            className="bg-gray-700 text-white px-3 py-1.5 rounded text-sm w-48" />
          <select value={sortBy} onChange={e => setSortBy(e.target.value as any)}
            className="bg-gray-700 text-white px-3 py-1.5 rounded text-sm">
            <option value="name">按名称</option>
            <option value="status">按状态</option>
            <option value="time">按时间</option>
          </select>
          <button onClick={handleScan} disabled={scanning}
            className="px-4 py-1.5 rounded bg-blue-700 hover:bg-blue-600 text-white text-sm disabled:opacity-50">
            {scanning ? '扫描中...' : '扫描项目'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {filtered.map(p => <ProjectCard key={p.id} p={p} onRefresh={reload} />)}
      </div>

      {filtered.length === 0 && (
        <div className="text-gray-500 text-center py-12">
          {search ? '没有匹配的项目' : '还没有项目，点击"扫描项目"发现'}
        </div>
      )}
    </div>
  )
}
