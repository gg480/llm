import { useEffect, useState } from 'react'
import { api, formatRMB, type DailyReview } from '../lib/api'

function todayStr(): string {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function shiftDate(dateStr: string, delta: number): string {
  const d = new Date(dateStr)
  d.setDate(d.getDate() + delta)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

const qualityLabels: Record<string, string> = {
  excellent: '优秀',
  good: '良好',
  fair: '一般',
  poor: '较差',
}

const qualityColors: Record<string, string> = {
  excellent: 'bg-green-500',
  good: 'bg-blue-500',
  fair: 'bg-yellow-500',
  poor: 'bg-red-500',
}

export function Review() {
  const [date, setDate] = useState(todayStr)
  const [review, setReview] = useState<DailyReview | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    setLoading(true)
    setError('')
    api.getDailyReview(date)
      .then(setReview)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [date])

  const totalQuality = review
    ? Object.values(review.quality_distribution).reduce((s, v) => s + v, 0)
    : 0

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">每日复盘</h2>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setDate(d => shiftDate(d, -1))}
            className="px-3 py-1.5 bg-gray-700 text-gray-300 rounded-lg hover:bg-gray-600 transition-colors text-sm"
          >
            前一天
          </button>
          <span className="text-gray-300 font-mono text-sm min-w-[100px] text-center">{date}</span>
          <button
            onClick={() => setDate(d => shiftDate(d, 1))}
            className="px-3 py-1.5 bg-gray-700 text-gray-300 rounded-lg hover:bg-gray-600 transition-colors text-sm"
            disabled={date === todayStr()}
          >
            后一天
          </button>
        </div>
      </div>

      {loading && <p className="text-gray-500">加载中...</p>}
      {error && <p className="text-red-400">{error}</p>}

      {!loading && !error && !review && (
        <p className="text-gray-500">暂无复盘数据</p>
      )}

      {!loading && !error && review && (
        <div className="flex flex-col gap-6">
          <div className="grid grid-cols-4 gap-4">
            {[
              { label: '总调用次数', value: review.total_calls },
              { label: '总成本', value: formatRMB(review.total_cost) },
              { label: '节省金额', value: formatRMB(review.total_saved) },
              { label: '活跃模型', value: review.top_models.length },
            ].map(s => (
              <div key={s.label} className="bg-gray-800 rounded-xl p-4 border border-gray-700">
                <div className="text-gray-400 text-sm mb-1">{s.label}</div>
                <div className="text-2xl font-bold text-white">{s.value}</div>
              </div>
            ))}
          </div>

          <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
            <h3 className="text-lg font-semibold mb-4">质量分布</h3>
            {totalQuality === 0 ? (
              <p className="text-gray-500">暂无质量数据</p>
            ) : (
              <div className="flex flex-col gap-3">
                {Object.entries(review.quality_distribution).map(([key, count]) => {
                  const pct = totalQuality > 0 ? (count / totalQuality) * 100 : 0
                  return (
                    <div key={key}>
                      <div className="flex items-center justify-between text-sm mb-1">
                        <span className="text-gray-300">{qualityLabels[key] || key}</span>
                        <span className="text-gray-400">{count} ({pct.toFixed(1)}%)</span>
                      </div>
                      <div className="w-full bg-gray-700 rounded-full h-2.5">
                        <div
                          className={`h-2.5 rounded-full ${qualityColors[key] || 'bg-gray-500'}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>

          {review.top_models.length > 0 && (
            <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
              <h3 className="text-lg font-semibold mb-4">热门模型</h3>
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-gray-700 text-gray-300">
                    <th className="text-left p-3">模型</th>
                    <th className="text-right p-3">调用次数</th>
                  </tr>
                </thead>
                <tbody>
                  {review.top_models.map((m, i) => (
                    <tr key={m.model} className="border-t border-gray-700">
                      <td className="p-3">{m.model}</td>
                      <td className="p-3 text-right">{m.calls}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
            <h3 className="text-lg font-semibold mb-4">优化建议</h3>
            {review.suggestions.length === 0 ? (
              <p className="text-gray-500">暂无优化建议</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {review.suggestions.map((s, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-gray-200">
                    <span className="text-blue-400 mt-0.5 shrink-0">&#8226;</span>
                    <span>{s}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
