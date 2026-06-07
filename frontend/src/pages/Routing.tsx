import { useEffect, useState } from 'react'
import { api, type RoutingCallRecord, type PatternResult } from '../lib/api'

/** 从 decision_source 解析路由来源标签 */
function parseRouteSource(source: string | undefined): { label: string; colorClass: string } {
  if (!source) return { label: '未知', colorClass: 'bg-gray-500/20 text-gray-400' }

  const lower = source.toLowerCase()
  if (lower.startsWith('intent')) return { label: 'intent', colorClass: 'bg-blue-500/20 text-blue-300' }
  if (lower.startsWith('task')) return { label: 'task', colorClass: 'bg-green-500/20 text-green-300' }
  if (lower.startsWith('pattern')) return { label: 'pattern', colorClass: 'bg-purple-500/20 text-purple-300' }
  if (lower.startsWith('rule')) return { label: 'rule', colorClass: 'bg-gray-500/20 text-gray-300' }

  return { label: lower.split('(')[0] || '其他', colorClass: 'bg-gray-500/20 text-gray-300' }
}

/** 保留 decision_source 括号外的前缀作为短标签 */
function shortSource(source: string | undefined): string {
  if (!source) return '-'
  return source.split('(')[0] || source
}

function confidenceColor(c: number): string {
  if (c >= 0.8) return 'text-green-400'
  if (c >= 0.5) return 'text-yellow-400'
  return 'text-red-400'
}

function confidenceBar(c: number): string {
  if (c >= 0.8) return 'bg-green-500'
  if (c >= 0.5) return 'bg-yellow-500'
  return 'bg-red-500'
}

export function Routing() {
  const [records, setRecords] = useState<RoutingCallRecord[]>([])
  const [patterns, setPatterns] = useState<PatternResult[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    setLoading(true)
    setError('')
    Promise.all([
      api.routingDecisions(50),
      api.getPatterns(3).catch(() => [] as PatternResult[]),
    ])
      .then(([calls, pats]) => {
        setRecords(calls)
        setPatterns(pats)
      })
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">路由决策详情</h2>

      {loading && <p className="text-gray-500">加载中...</p>}
      {error && <p className="text-red-400 mb-4">{error}</p>}

      {!loading && !error && (
        <>
          {/* 决策链路表 */}
          <div className="bg-gray-800 rounded-xl border border-gray-700 overflow-hidden mb-8">
            <div className="px-4 py-3 border-b border-gray-700">
              <h3 className="text-lg font-semibold text-white">决策链路</h3>
              <p className="text-sm text-gray-400 mt-0.5">最近 {records.length} 条请求的路由决策记录</p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-gray-700 text-gray-300">
                    <th className="text-left p-3">时间</th>
                    <th className="text-left p-3">用户输入</th>
                    <th className="text-center p-3">路由来源</th>
                    <th className="text-left p-3">最终模型</th>
                    <th className="text-center p-3">意图标签</th>
                    <th className="text-right p-3">延迟</th>
                    <th className="text-center p-3">状态</th>
                  </tr>
                </thead>
                <tbody>
                  {records.length === 0 ? (
                    <tr><td colSpan={7} className="text-center p-8 text-gray-500">暂无路由决策记录</td></tr>
                  ) : records.map(r => {
                    const source = parseRouteSource(r.decision_source)
                    return (
                      <tr key={r.id} className="border-t border-gray-700 hover:bg-gray-750">
                        <td className="p-3 text-gray-400 whitespace-nowrap">
                          {r.timestamp.slice(0, 19)}
                        </td>
                        <td className="p-3 text-gray-300 max-w-xs truncate" title={r.user_input || ''}>
                          {(r.user_input || '').slice(0, 50) || '-'}
                        </td>
                        <td className="p-3 text-center">
                          <span className={`inline-block px-2 py-0.5 rounded text-xs font-medium ${source.colorClass}`}>
                            {source.label}
                          </span>
                          {r.decision_source && (
                            <span className="text-gray-500 text-xs ml-1" title={r.decision_source}>
                              {shortSource(r.decision_source)}
                            </span>
                          )}
                        </td>
                        <td className="p-3 text-blue-300">{r.final_model || r.model || '-'}</td>
                        <td className="p-3 text-center">
                          <span className="text-gray-300">{r.intent_label || '-'}</span>
                        </td>
                        <td className="p-3 text-right text-gray-400">{r.latency_ms.toFixed(0)}ms</td>
                        <td className="p-3 text-center">
                          {r.status === 'success' || r.status === 'completed'
                            ? <span className="text-green-400">成功</span>
                            : <span className="text-red-400">失败</span>
                          }
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* 模式数据 */}
          {patterns.length > 0 && (
            <div>
              <h3 className="text-lg font-semibold mb-3 text-white">模式数据 —— intent → 推荐模型 → 置信度</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {patterns.map((p, i) => (
                  <div key={`${p.name}-${i}`} className="bg-gray-800 rounded-xl p-4 border border-gray-700">
                    <div className="flex items-start justify-between mb-2">
                      <div>
                        <h4 className="font-semibold text-white">{p.name}</h4>
                        <span className="text-xs text-gray-500">intent: {p.intent}</span>
                      </div>
                      <span className="text-xs bg-gray-700 text-gray-300 px-2 py-0.5 rounded">
                        {p.sample_count} 样本
                      </span>
                    </div>
                    <p className="text-sm text-gray-400 mb-3">{p.description}</p>
                    <div className="flex items-center justify-between text-sm">
                      <span className="text-gray-300">
                        推荐模型: <span className="text-blue-300">{p.recommended_model}</span>
                      </span>
                      <span className={`font-mono ${confidenceColor(p.confidence)}`}>
                        {(p.confidence * 100).toFixed(0)}%
                      </span>
                    </div>
                    <div className="mt-2 w-full bg-gray-700 rounded-full h-1.5">
                      <div
                        className={`h-1.5 rounded-full ${confidenceBar(p.confidence)}`}
                        style={{ width: `${p.confidence * 100}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {!loading && patterns.length === 0 && (
            <p className="text-gray-500 text-sm">暂无模式数据（可能需要更多案例积累）</p>
          )}
        </>
      )}
    </div>
  )
}
