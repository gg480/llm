import { useEffect, useState } from 'react'
import { api, type PatternResult } from '../lib/api'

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

export function Patterns() {
  const [patterns, setPatterns] = useState<PatternResult[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [minSamples, setMinSamples] = useState(10)

  useEffect(() => {
    setLoading(true)
    setError('')
    api.getPatterns(minSamples)
      .then(setPatterns)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [minSamples])

  const grouped = patterns.reduce<Record<string, PatternResult[]>>((acc, p) => {
    ;(acc[p.intent] ??= []).push(p)
    return acc
  }, {})

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">模式发现</h2>
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-400">最小样本数:</span>
          <select
            className="bg-gray-800 border border-gray-700 rounded-lg px-3 py-1.5 text-white text-sm"
            value={minSamples}
            onChange={e => setMinSamples(Number(e.target.value))}
          >
            {[5, 10, 20, 50].map(n => (
              <option key={n} value={n}>{n}</option>
            ))}
          </select>
        </div>
      </div>

      {loading && <p className="text-gray-500">加载中...</p>}
      {error && <p className="text-red-400">{error}</p>}

      {!loading && !error && patterns.length === 0 && (
        <p className="text-gray-500">暂无模式数据（可能需要更多案例积累）</p>
      )}

      {!loading && !error && Object.keys(grouped).length > 0 && (
        <div className="flex flex-col gap-6">
          {Object.entries(grouped).map(([intent, items]) => (
            <div key={intent}>
              <h3 className="text-lg font-semibold mb-3 text-blue-300 capitalize">{intent}</h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {items.map((p, i) => (
                  <div key={`${p.name}-${i}`} className="bg-gray-800 rounded-xl p-4 border border-gray-700">
                    <div className="flex items-start justify-between mb-2">
                      <h4 className="font-semibold text-white">{p.name}</h4>
                      <span className="text-xs bg-gray-700 text-gray-300 px-2 py-0.5 rounded">{p.sample_count} 样本</span>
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
          ))}
        </div>
      )}
    </div>
  )
}
