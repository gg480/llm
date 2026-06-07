import type { ProjectHeaderProps } from '../types'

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

export function ProjectHeader({ project, state }: ProjectHeaderProps) {
  return (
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
        {state && (
          <>
            <div>
              <span className="text-gray-500">指令数: </span>
              <span className="text-gray-300">{state.total_instructions}</span>
            </div>
            <div>
              <span className="text-gray-500">文件变更: </span>
              <span className="text-gray-300">{state.total_file_changes}</span>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
