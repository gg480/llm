import type { PhaseNavProps } from '../types'

function phaseIcon(status: string): string {
  switch (status) {
    case 'completed': return '✅'
    case 'active': return '🔄'
    default: return '⏳'
  }
}

function phaseBarColor(status: string): string {
  switch (status) {
    case 'completed': return 'bg-green-500'
    case 'active': return 'bg-blue-500'
    default: return 'bg-gray-600'
  }
}

function formatDate(iso: string | null): string {
  if (!iso) return '-'
  return iso.slice(0, 10)
}

export function PhaseNav({ phases, currentPhaseId, onSelect }: PhaseNavProps) {
  if (phases.length === 0) {
    return (
      <div className="w-56 shrink-0">
        <div className="bg-gray-800 rounded-xl border border-gray-700 p-4">
          <h3 className="text-sm font-semibold text-gray-400 mb-3">阶段导航</h3>
          <p className="text-xs text-gray-600">暂无阶段</p>
        </div>
      </div>
    )
  }

  return (
    <div className="w-56 shrink-0">
      <div className="bg-gray-800 rounded-xl border border-gray-700 overflow-hidden">
        <div className="px-4 py-3 border-b border-gray-700">
          <h3 className="text-sm font-semibold text-gray-200">阶段导航</h3>
        </div>
        <div className="max-h-[600px] overflow-y-auto">
          {/* "全部"选项 */}
          <div
            onClick={() => onSelect(null)}
            className={`px-4 py-2.5 border-b border-gray-700/50 cursor-pointer transition-colors ${
              currentPhaseId === null
                ? 'bg-blue-900/30 border-l-2 border-l-blue-500'
                : 'hover:bg-gray-700'
            }`}
          >
            <div className="flex items-center gap-2">
              <span className="text-xs">📋</span>
              <span className="text-sm text-gray-300">全部指令</span>
            </div>
          </div>

          {phases.map(p => {
            const progress = p.total_instructions > 0
              ? Math.round((p.instruction_count / p.total_instructions) * 100)
              : 0

            return (
              <div
                key={p.id}
                onClick={() => onSelect(p.id)}
                className={`px-4 py-2.5 border-b border-gray-700/50 cursor-pointer transition-colors ${
                  currentPhaseId === p.id
                    ? 'bg-blue-900/30 border-l-2 border-l-blue-500'
                    : 'hover:bg-gray-700'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs">{phaseIcon(p.status)}</span>
                    <span className="text-sm text-gray-200 font-medium truncate max-w-[120px]">
                      {p.name}
                    </span>
                  </div>
                </div>

                {/* 进度条 */}
                <div className="w-full h-1.5 bg-gray-700 rounded-full overflow-hidden mb-1.5">
                  <div
                    className={`h-full rounded-full transition-all ${phaseBarColor(p.status)}`}
                    style={{ width: `${Math.max(progress, p.status === 'active' ? 5 : 0)}%` }}
                  />
                </div>

                <div className="flex items-center justify-between text-xs text-gray-500">
                  <span>{p.instruction_count}/{p.total_instructions} 指令</span>
                  <span>{formatDate(p.started_at)}</span>
                </div>

                {p.milestone_description && (
                  <div className="text-xs text-gray-600 mt-1 truncate">
                    {p.milestone_description}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
