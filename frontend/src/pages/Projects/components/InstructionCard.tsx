import type { InstructionCardProps } from '../types'
import { InstructionExpand } from './InstructionExpand'

function formatDate(iso: string): string {
  return iso.slice(0, 19).replace('T', ' ')
}

export function InstructionCard({ item, projectId, isExpanded, onToggle }: InstructionCardProps) {
  return (
    <div className="relative">
      {/* 时间线连接线 */}
      <div className="absolute left-[19px] top-10 bottom-0 w-0.5 bg-gray-700" />

      <div className="flex gap-4 pb-6 last:pb-0">
        {/* 时间线指示器 */}
        <div className="relative shrink-0">
          <div className="w-10 h-10 rounded-full bg-blue-900 border-2 border-blue-500 flex items-center justify-center text-sm font-bold text-blue-300 z-10 relative">
            {item.sequence}
          </div>
        </div>

        {/* 卡片主体 */}
        <div
          onClick={onToggle}
          className="flex-1 min-w-0 bg-gray-800/80 rounded-xl border border-gray-700 p-4 cursor-pointer hover:bg-gray-800 hover:border-gray-600 transition-all"
        >
          {/* 标题行 */}
          <div className="flex items-start justify-between mb-2">
            <div className="flex-1 min-w-0">
              <h4 className="text-sm font-semibold text-gray-200 truncate">
                #{item.sequence} {item.summary}
              </h4>
            </div>
            <span className="text-xs text-gray-500 ml-2 shrink-0">{formatDate(item.created_at)}</span>
          </div>

          {/* 统计行 */}
          <div className="flex items-center gap-3 text-xs text-gray-500 mb-2">
            <span>💬 {item.prompt_count}轮对话</span>
            <span>✏️ +{item.file_change_count}文件</span>
            {item.phase_name && (
              <span className="bg-gray-700 text-gray-400 px-1.5 py-0.5 rounded">
                {item.phase_name}
              </span>
            )}
          </div>

          {/* 状态变迁 */}
          {item.state_diff.feature_changes.length > 0 && (
            <div className="text-xs text-gray-500 bg-gray-900/50 rounded-lg px-3 py-1.5">
              <span className="text-gray-600">状态变迁: </span>
              <span className="text-blue-400">{item.state_diff.feature_changes.join(' → ')}</span>
            </div>
          )}

          {/* 展开后的详细内容 */}
          <InstructionExpand
            projectId={projectId}
            instructionId={item.id}
            stateDiff={item.state_diff}
            isExpanded={isExpanded}
          />
        </div>
      </div>
    </div>
  )
}
