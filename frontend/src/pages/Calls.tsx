import { useEffect, useState } from 'react'
import { api, formatRMB, type CallRecord } from '../lib/api'
import { QualityBar } from '../components/QualityBar'

function scoreFromCall(c: CallRecord): number {
  const latencyScore = c.latency_ms <= 4000 ? 100 : c.latency_ms <= 8000 ? 80 : c.latency_ms <= 15000 ? 50 : 20
  const tokenScore = (c.input_tokens + c.output_tokens) === 0 ? 60
    : (c.output_tokens / Math.max(c.input_tokens, 1)) < 0.1 ? 40 : 80
  const errorPenalty = c.status === 'error' ? 30 : 0
  return latencyScore * 0.4 + tokenScore * 0.2 + (100 - errorPenalty) * 0.4
}

export function Calls() {
  const [calls, setCalls] = useState<CallRecord[]>([])

  useEffect(() => {
    api.calls(50).then(setCalls)
  }, [])

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">调用记录</h2>
      <div className="bg-gray-800 rounded-xl border border-gray-700 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-gray-700 text-gray-300">
              <th className="text-left p-3">时间</th>
              <th className="text-left p-3">任务</th>
              <th className="text-left p-3">模型</th>
              <th className="text-right p-3">Token</th>
              <th className="text-right p-3">延迟</th>
              <th className="text-right p-3">成本</th>
              <th className="text-center p-3">质量</th>
              <th className="text-center p-3">状态</th>
            </tr>
          </thead>
          <tbody>
            {calls.length === 0 ? (
              <tr><td colSpan={8} className="text-center p-8 text-gray-500">暂无调用记录</td></tr>
            ) : calls.map(c => (
              <tr key={c.id} className="border-t border-gray-700 hover:bg-gray-750">
                <td className="p-3 text-gray-400">{c.timestamp.slice(0, 19)}</td>
                <td className="p-3">{c.task_name}</td>
                <td className="p-3 text-gray-300">{c.provider}/{c.model}</td>
                <td className="p-3 text-right">{c.input_tokens}/{c.output_tokens}</td>
                <td className="p-3 text-right">{c.latency_ms.toFixed(0)}ms</td>
                <td className="p-3 text-right">{formatRMB(c.cost)}</td>
                <td className="p-3 text-center"><QualityBar score={scoreFromCall(c)} /></td>
                <td className="p-3 text-center">{c.status === 'success' ? '✅' : '❌'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
