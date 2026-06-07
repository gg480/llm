import { useEffect, useState } from 'react'
import { api, formatRMB, type CostData } from '../lib/api'
import { ProviderCostChart, TrendChart } from '../components/CostChart'

export function Costs() {
  const [costs, setCosts] = useState<CostData | null>(null)

  useEffect(() => {
    api.costs().then(setCosts)
  }, [])

  const providerTotal = costs?.by_provider?.reduce((s, c) => s + c.total, 0) ?? 0

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">成本分析</h2>

      <div className="grid grid-cols-2 gap-6 mb-6">
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-2">总成本</h3>
          <div className="text-3xl font-bold text-white">{formatRMB(providerTotal)}</div>
        </div>
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-2">Provider 数</h3>
          <div className="text-3xl font-bold text-white">{costs?.by_provider?.length ?? 0}</div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6">
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-4">成本分布</h3>
          {costs?.by_provider ? <ProviderCostChart data={costs.by_provider} /> : <p className="text-gray-500">暂无数据</p>}
        </div>
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-4">成本趋势</h3>
          {costs?.by_date ? <TrendChart data={costs.by_date} /> : <p className="text-gray-500">暂无数据</p>}
        </div>
      </div>

      <div className="bg-gray-800 rounded-xl p-4 border border-gray-700 mt-6">
        <h3 className="text-lg font-semibold mb-4">明细</h3>
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-gray-700 text-gray-300">
              <th className="text-left p-3">Provider</th>
              <th className="text-right p-3">调用次数</th>
              <th className="text-right p-3">总成本</th>
            </tr>
          </thead>
          <tbody>
            {costs?.by_provider?.map(p => (
              <tr key={p.provider} className="border-t border-gray-700">
                <td className="p-3">{p.provider}</td>
                <td className="p-3 text-right">{p.calls}</td>
                <td className="p-3 text-right">{formatRMB(p.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
