import { useState } from 'react'
import type { TimelineViewProps } from '../types'
import { InstructionCard } from './InstructionCard'

export function TimelineView({
  items,
  loading,
  direction,
  onDirectionChange,
  selectedPhaseId,
  onInstructionClick,
  projectId,
}: TimelineViewProps) {
  const [expandedId, setExpandedId] = useState<number | null>(null)

  function handleToggle(instructionId: number) {
    const next = expandedId === instructionId ? null : instructionId
    setExpandedId(next)
    if (next !== null) {
      onInstructionClick(instructionId)
    }
  }

  return (
    <div className="flex-1 min-w-0">
      {/* 顶部控制栏 */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold text-gray-200">演变时间线</h3>
          {selectedPhaseId !== null && (
            <span className="text-xs text-gray-500">（已筛选阶段）</span>
          )}
        </div>
        <div className="flex bg-gray-800 rounded-lg border border-gray-700 overflow-hidden">
          <button
            onClick={() => onDirectionChange('forward')}
            className={`px-3 py-1.5 text-xs transition-colors ${
              direction === 'forward'
                ? 'bg-blue-600 text-white'
                : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            正向演变
          </button>
          <button
            onClick={() => onDirectionChange('reverse')}
            className={`px-3 py-1.5 text-xs transition-colors ${
              direction === 'reverse'
                ? 'bg-blue-600 text-white'
                : 'text-gray-400 hover:text-gray-200'
            }`}
          >
            倒序查看
          </button>
        </div>
      </div>

      {/* 加载状态 */}
      {loading && (
        <div className="flex items-center justify-center py-16">
          <div className="flex flex-col items-center gap-2">
            <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
            <span className="text-sm text-gray-500">加载时间线...</span>
          </div>
        </div>
      )}

      {/* 空状态 */}
      {!loading && items.length === 0 && (
        <div className="flex items-center justify-center py-16">
          <div className="text-center">
            <div className="text-3xl mb-2">📭</div>
            <p className="text-sm text-gray-500">暂无指令</p>
            <p className="text-xs text-gray-600 mt-1">
              {selectedPhaseId !== null ? '该阶段暂无指令数据' : '项目尚未生成任何指令'}
            </p>
          </div>
        </div>
      )}

      {/* 时间线列表 */}
      {!loading && items.length > 0 && (
        <div className="space-y-1">
          {items.map((item, index) => (
            <div key={item.id}>
              {/* 最后一项不显示连接线 */}
              <div className={index === items.length - 1 ? '[&_.absolute]:hidden' : ''}>
                <InstructionCard
                  item={item}
                  projectId={projectId}
                  isExpanded={expandedId === item.id}
                  onToggle={() => handleToggle(item.id)}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
