import { useState } from 'react'
import type { FileChangePanelProps } from '../types'

function changeBarWidth(changeCount: number, maxCount: number): string {
  if (maxCount === 0) return 'w-0'
  const pct = Math.max(8, (changeCount / maxCount) * 100)
  return `${Math.round(pct)}%`
}

function formatDate(iso: string): string {
  return iso.slice(0, 10)
}

function truncatePath(path: string): string {
  // 取最后两级路径
  const parts = path.replace(/\\/g, '/').split('/')
  if (parts.length <= 2) return path
  return '.../' + parts.slice(-2).join('/')
}

export function FileChangePanel({ fileChanges, loading, totalFilesChanged, totalChanges }: FileChangePanelProps) {
  const [activeTab, setActiveTab] = useState<'files' | 'baselines'>('files')

  const maxCount = fileChanges.reduce((max, f) => Math.max(max, f.change_count), 0)

  return (
    <div className="w-72 shrink-0">
      <div className="bg-gray-800 rounded-xl border border-gray-700 overflow-hidden">
        {/* Tab 切换 */}
        <div className="flex border-b border-gray-700">
          <button
            onClick={() => setActiveTab('files')}
            className={`flex-1 px-3 py-2.5 text-xs font-medium transition-colors ${
              activeTab === 'files'
                ? 'text-blue-400 border-b-2 border-blue-500 bg-gray-800'
                : 'text-gray-500 hover:text-gray-300'
            }`}
          >
            文件变更
          </button>
          <button
            onClick={() => setActiveTab('baselines')}
            className={`flex-1 px-3 py-2.5 text-xs font-medium transition-colors ${
              activeTab === 'baselines'
                ? 'text-blue-400 border-b-2 border-blue-500 bg-gray-800'
                : 'text-gray-500 hover:text-gray-300'
            }`}
          >
            基线管理
          </button>
        </div>

        {/* 文件变更 Tab */}
        {activeTab === 'files' && (
          <div>
            {/* 统计摘要 */}
            <div className="px-4 py-2.5 border-b border-gray-700/50">
              <div className="flex items-center justify-between text-xs">
                <span className="text-gray-500">文件数</span>
                <span className="text-gray-300 font-medium">{totalFilesChanged}</span>
              </div>
              <div className="flex items-center justify-between text-xs mt-1">
                <span className="text-gray-500">总变更次数</span>
                <span className="text-gray-300 font-medium">{totalChanges}</span>
              </div>
            </div>

            {/* 文件列表 */}
            <div className="max-h-[500px] overflow-y-auto">
              {loading && (
                <div className="p-4 text-center">
                  <span className="text-xs text-gray-500">加载中...</span>
                </div>
              )}

              {!loading && fileChanges.length === 0 && (
                <div className="p-6 text-center">
                  <p className="text-xs text-gray-600">暂无文件变更</p>
                </div>
              )}

              {!loading && fileChanges.length > 0 && (
                <div className="divide-y divide-gray-700/50">
                  {fileChanges.map(fc => (
                    <div
                      key={fc.file_path}
                      className="px-4 py-2.5 hover:bg-gray-700/30 transition-colors"
                      title={fc.file_path}
                    >
                      {/* 文件路径 */}
                      <div className="flex items-center justify-between mb-1.5">
                        <span className="text-xs text-gray-300 font-mono truncate max-w-[160px]">
                          {truncatePath(fc.file_path)}
                        </span>
                        <span className="text-xs text-gray-600">{formatDate(fc.last_changed_at)}</span>
                      </div>

                      {/* 变更频率条 */}
                      <div className="flex items-center gap-2 mb-1.5">
                        <div className="flex-1 h-2 bg-gray-700 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-blue-600 rounded-full transition-all"
                            style={{ width: changeBarWidth(fc.change_count, maxCount) }}
                          />
                        </div>
                        <span className="text-xs text-gray-400 w-6 text-right">{fc.change_count}</span>
                      </div>

                      {/* 变更类型分布 */}
                      <div className="flex items-center gap-2 text-xs">
                        {fc.change_types.added > 0 && (
                          <span className="text-green-500">+{fc.change_types.added}</span>
                        )}
                        {fc.change_types.modified > 0 && (
                          <span className="text-yellow-500">~{fc.change_types.modified}</span>
                        )}
                        {fc.change_types.deleted > 0 && (
                          <span className="text-red-500">-{fc.change_types.deleted}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* 基线管理 Tab（复用原代码，占位） */}
        {activeTab === 'baselines' && (
          <div className="p-4 text-center">
            <p className="text-xs text-gray-600">基线管理（T-1708 实现）</p>
          </div>
        )}
      </div>
    </div>
  )
}
