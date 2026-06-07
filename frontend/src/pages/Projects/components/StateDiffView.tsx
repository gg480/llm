import type { StateDiffViewProps } from '../types'

function formatChange(n: number): string {
  return n >= 0 ? `+${n}` : `${n}`
}

export function StateDiffView({ beforeState, afterState, stateDiff }: StateDiffViewProps) {
  return (
    <div className="space-y-4">
      {/* 左右对比卡片 */}
      <div className="grid grid-cols-2 gap-3">
        {/* 指令前 */}
        <div className="bg-gray-900 rounded-lg p-3 border border-gray-700">
          <h5 className="text-xs font-semibold text-gray-500 mb-2 uppercase tracking-wider">
            指令前状态
          </h5>
          {beforeState ? (
            <div className="space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-gray-400">文件数</span>
                <span className="text-gray-200 font-mono">{beforeState.total_files}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-400">模块数</span>
                <span className="text-gray-200 font-mono">
                  {Object.keys(beforeState.module_distribution).length}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-400">累计变更</span>
                <span className="text-gray-200 font-mono">{beforeState.total_file_changes}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-400">当前阶段</span>
                <span className="text-gray-200 font-mono">
                  {beforeState.phase_status.active_phase ?? '—'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-400">已完成阶段</span>
                <span className="text-gray-200 font-mono">{beforeState.phase_status.completed_phases}</span>
              </div>
            </div>
          ) : (
            <div className="text-xs text-gray-600 text-center py-4">项目初始状态</div>
          )}
        </div>

        {/* 指令后 */}
        <div className="bg-gray-900 rounded-lg p-3 border border-green-700/50">
          <h5 className="text-xs font-semibold text-gray-500 mb-2 uppercase tracking-wider">
            指令后状态
          </h5>
          {afterState ? (
            <div className="space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-gray-400">文件数</span>
                <span className="text-gray-200 font-mono">
                  {afterState.total_files}
                  {beforeState && (
                    <span className={`ml-1 ${afterState.total_files > beforeState.total_files ? 'text-green-400' : afterState.total_files < beforeState.total_files ? 'text-red-400' : 'text-gray-600'}`}>
                      ({formatChange(afterState.total_files - beforeState.total_files)})
                    </span>
                  )}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-400">模块数</span>
                <span className="text-gray-200 font-mono">
                  {Object.keys(afterState.module_distribution).length}
                  {beforeState && (
                    <span className={`ml-1 ${Object.keys(afterState.module_distribution).length > Object.keys(beforeState.module_distribution).length ? 'text-green-400' : 'text-gray-600'}`}>
                      ({formatChange(Object.keys(afterState.module_distribution).length - Object.keys(beforeState.module_distribution).length)})
                    </span>
                  )}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-400">累计变更</span>
                <span className="text-gray-200 font-mono">
                  {afterState.total_file_changes}
                  {beforeState && (
                    <span className={`ml-1 ${afterState.total_file_changes > beforeState.total_file_changes ? 'text-green-400' : 'text-gray-600'}`}>
                      ({formatChange(afterState.total_file_changes - beforeState.total_file_changes)})
                    </span>
                  )}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-400">当前阶段</span>
                <span className="text-gray-200 font-mono">
                  {afterState.phase_status.active_phase ?? '—'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-gray-400">已完成阶段</span>
                <span className="text-gray-200 font-mono">
                  {afterState.phase_status.completed_phases}
                  {beforeState && afterState.phase_status.completed_phases > beforeState.phase_status.completed_phases && (
                    <span className="ml-1 text-green-400">(✓ 新增)</span>
                  )}
                </span>
              </div>
            </div>
          ) : (
            <div className="text-xs text-gray-600 text-center py-4">暂无数据</div>
          )}
        </div>
      </div>

      {/* 变更明细 */}
      <div className="bg-gray-900/60 rounded-lg p-3 border border-gray-700/50">
        <h5 className="text-xs font-semibold text-gray-500 mb-2 uppercase tracking-wider">
          变更明细
        </h5>
        <div className="space-y-2">
          {stateDiff.added_files.length > 0 && (
            <div>
              <span className="text-xs text-green-500 font-medium">
                + 新增文件 ({stateDiff.added_files.length})
              </span>
              <div className="flex flex-wrap gap-1 mt-0.5">
                {stateDiff.added_files.map((f: string) => (
                  <span
                    key={f}
                    className="text-xs bg-green-900/30 text-green-400 px-1.5 py-0.5 rounded"
                  >
                    {f}
                  </span>
                ))}
              </div>
            </div>
          )}
          {stateDiff.modified_files.length > 0 && (
            <div>
              <span className="text-xs text-yellow-500 font-medium">
                ~ 修改文件 ({stateDiff.modified_files.length})
              </span>
              <div className="flex flex-wrap gap-1 mt-0.5">
                {stateDiff.modified_files.map((f: string) => (
                  <span
                    key={f}
                    className="text-xs bg-yellow-900/30 text-yellow-400 px-1.5 py-0.5 rounded"
                  >
                    {f}
                  </span>
                ))}
              </div>
            </div>
          )}
          {stateDiff.deleted_files.length > 0 && (
            <div>
              <span className="text-xs text-red-500 font-medium">
                - 删除文件 ({stateDiff.deleted_files.length})
              </span>
              <div className="flex flex-wrap gap-1 mt-0.5">
                {stateDiff.deleted_files.map((f: string) => (
                  <span
                    key={f}
                    className="text-xs bg-red-900/30 text-red-400 px-1.5 py-0.5 rounded"
                  >
                    {f}
                  </span>
                ))}
              </div>
            </div>
          )}
          {stateDiff.feature_changes.length > 0 && (
            <div>
              <span className="text-xs text-blue-500 font-medium">
                ✨ 功能变更 ({stateDiff.feature_changes.length})
              </span>
              <ul className="mt-0.5 space-y-0.5">
                {stateDiff.feature_changes.map((fc: string, i: number) => (
                  <li key={i} className="text-xs text-blue-400 ml-1">
                    • {fc}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {stateDiff.added_files.length === 0 &&
            stateDiff.modified_files.length === 0 &&
            stateDiff.deleted_files.length === 0 &&
            stateDiff.feature_changes.length === 0 && (
            <div className="text-xs text-gray-600 text-center py-2">暂无变更数据</div>
          )}
        </div>
      </div>
    </div>
  )
}
