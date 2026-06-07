import { useState, useEffect } from 'react'
import { api } from '../../../lib/api'
import { StateDiffView } from './StateDiffView'
import type { InstructionExpandProps, Instruction } from '../types'

export function InstructionExpand({ projectId, instructionId, stateDiff, isExpanded }: InstructionExpandProps) {
  const [instruction, setInstruction] = useState<Instruction | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!isExpanded) return

    let cancelled = false
    setLoading(true)
    setError(null)

    // 获取 instruction 详情（含 before_state / after_state）
    api.getProjectInstructions(projectId, 1, instructionId - 1)
      .then((res) => {
        if (cancelled) return
        const found = res.items[0]
        if (found && found.id === instructionId) {
          setInstruction(found)
        } else {
          // 如果 offset 定位不精确，尝试遍历查找
          setInstruction(null)
        }
      })
      .catch((err) => {
        if (cancelled) return
        setError(err.message || '加载指令详情失败')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => { cancelled = true }
  }, [projectId, instructionId, isExpanded])

  if (!isExpanded) return null

  return (
    <div className="mt-3 pt-3 border-t border-gray-700 transition-all">
      {/* 加载状态 */}
      {loading && (
        <div className="flex items-center justify-center py-6">
          <div className="w-5 h-5 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
          <span className="ml-2 text-xs text-gray-500">加载指令详情...</span>
        </div>
      )}

      {/* 错误状态 */}
      {error && (
        <div className="text-xs text-red-400 bg-red-900/20 rounded-lg p-3 mb-3">
          加载失败: {error}
        </div>
      )}

      {/* 状态对比视图 */}
      {!loading && !error && (
        <div className="mb-4">
          <StateDiffView
            beforeState={instruction?.before_state ?? null}
            afterState={instruction?.after_state ?? null}
            stateDiff={stateDiff}
          />
        </div>
      )}

      {/* 对话详情（如果 instruction 有 full_input） */}
      {!loading && !error && instruction?.full_input && (
        <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-700/50 mb-4">
          <h5 className="text-xs font-semibold text-gray-500 mb-2 uppercase tracking-wider">
            用户指令原文
          </h5>
          <pre className="text-xs text-gray-300 whitespace-pre-wrap break-words font-sans bg-gray-950/50 rounded p-2 max-h-32 overflow-y-auto">
            {instruction.full_input}
          </pre>
          <div className="flex items-center gap-4 mt-2 text-xs text-gray-600">
            <span>💬 {instruction.prompt_count} 轮对话</span>
            <span>✏️ {instruction.file_change_count} 文件变更</span>
          </div>
        </div>
      )}

      {/* 无数据时的 fallback：直接使用 stateDiff 展示 */}
      {!loading && !error && !instruction && (
        <div className="mb-4">
          <StateDiffView
            beforeState={null}
            afterState={null}
            stateDiff={stateDiff}
          />
          <div className="text-xs text-gray-600 text-center mt-2">
            详细状态快照数据暂不可用，显示指令摘要中的变更信息
          </div>
        </div>
      )}
    </div>
  )
}
