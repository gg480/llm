import { useParams, useNavigate, Link } from 'react-router-dom'
import { useMIPDetail, useMIPControl, useMIPInvocations, useMIPErrors } from './hooks'

export function MIPDetail() {
  const { id } = useParams<{ id: string }>()
  const nav = useNavigate()
  const { project, status, loading, refreshStatus } = useMIPDetail(id!)
  const ctrl = useMIPControl(id!)
  const invocations = useMIPInvocations(project?.project_path)
  const { errors } = useMIPErrors(id)

  if (loading || !project) return <div className="text-gray-400 p-4">加载中...</div>

  const portColor = status?.port_status === 'running' ? 'text-green-400' : status?.port_status === 'error' ? 'text-red-400' : 'text-gray-400'
  const portLabel = status?.port_status === 'running' ? '运行中' : status?.port_status === 'error' ? '异常' : '已停止'

  const handleAction = async (action: () => Promise<any>) => {
    await action()
    refreshStatus()
  }

  return (
    <div>
      <button onClick={() => nav('/mip')} className="text-blue-400 hover:text-blue-300 mb-4 block">&larr; 返回 MIP 列表</button>

      <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 mb-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-2xl font-bold text-white">{project.name}</h2>
            <p className="text-gray-400 mt-1">{project.description || '暂无描述'}</p>
          </div>
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${
            status?.port_status === 'running' ? 'bg-green-900 text-green-300'
            : status?.port_status === 'error' ? 'bg-red-900 text-red-300'
            : 'bg-gray-700 text-gray-300'
          }`}>
            {portLabel}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-4 text-sm mb-4">
          <div><span className="text-gray-500">路径</span><p className="text-gray-300">{project.project_path}</p></div>
          <div><span className="text-gray-500">启动命令</span><p className="text-gray-300 font-mono text-xs">{project.start_command || '无'}</p></div>
          {project.port && <div><span className="text-gray-500">端口</span><p className={portColor}>{project.port}</p></div>}
          {status?.pid && <div><span className="text-gray-500">进程 PID</span><p className="text-gray-300">{status.pid}</p></div>}
          {project.last_call_time && <div><span className="text-gray-500">最后调用</span><p className="text-gray-300">{new Date(project.last_call_time).toLocaleString()}</p></div>}
          {status?.last_check_at && <div><span className="text-gray-500">最近探活</span><p className="text-gray-300">{new Date(status.last_check_at).toLocaleString()}</p></div>}
          {status && status.http_healthy !== null && <div><span className="text-gray-500">HTTP 健康</span><p className={status.http_healthy ? 'text-green-400' : 'text-red-400'}>{status.http_healthy ? '正常' : '异常'}</p></div>}
        </div>

        <div className="flex gap-2">
          <button onClick={() => handleAction(ctrl.start)} disabled={ctrl.operating}
            className="px-4 py-2 rounded bg-green-700 hover:bg-green-600 text-white text-sm disabled:opacity-50">启动</button>
          <button onClick={() => handleAction(ctrl.stop)} disabled={ctrl.operating}
            className="px-4 py-2 rounded bg-yellow-700 hover:bg-yellow-600 text-white text-sm disabled:opacity-50">停止</button>
          <button onClick={() => handleAction(ctrl.restart)} disabled={ctrl.operating}
            className="px-4 py-2 rounded bg-blue-700 hover:bg-blue-600 text-white text-sm disabled:opacity-50">重启</button>
          <button onClick={refreshStatus}
            className="px-4 py-2 rounded bg-gray-700 hover:bg-gray-600 text-white text-sm">刷新状态</button>
          <Link to={`/projects/${id}`}
            className="px-4 py-2 rounded bg-purple-700 hover:bg-purple-600 text-white text-sm ml-auto">
            查看 LLM 项目详情 →
          </Link>
        </div>
      </div>

      {errors.length > 0 && (
        <div className="bg-gray-800 rounded-xl p-6 border border-gray-700 mb-6">
          <h3 className="text-lg font-semibold text-white mb-3">错误模式 ({errors.length})</h3>
          <div className="space-y-2">
            {errors.map(e => (
              <div key={e.id} className="bg-gray-900 rounded p-3 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-300 font-mono text-xs truncate max-w-md">{e.error_signature}</span>
                  <span className="text-red-400">{e.count} 次</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-gray-800 rounded-xl p-6 border border-gray-700">
        <h3 className="text-lg font-semibold text-white mb-3">最近调用记录</h3>
        {invocations.length === 0 ? (
          <p className="text-gray-500 text-sm">暂无调用记录</p>
        ) : (
          <div className="space-y-1 max-h-60 overflow-y-auto">
            {invocations.map(inv => (
              <div key={inv.id} className="flex justify-between text-sm text-gray-400 py-1 border-b border-gray-700 last:border-0">
                <span>{inv.source}</span>
                <span>{inv.intent || '-'}</span>
                <span>{new Date(inv.call_time).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
