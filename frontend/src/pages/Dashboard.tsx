import { useEffect, useState } from 'react'
import { api, formatRMB, type Stats, type CostData, type ScribeStats, type EnhanceResult, type GateWayStatus, type RoutingStats, type RoutingCallRecord, type CacheStats } from '../lib/api'
import { ProviderCostChart, TrendChart } from '../components/CostChart'

interface SkillStatus {
  connected: boolean
  latency_ms: number
  last_check: string
}

/** 客户端简易解析路由来源 */
function guessRouteSource(source: string | undefined): string | null {
  if (!source) return null
  const lower = source.toLowerCase()
  if (lower.startsWith('intent')) return 'intent'
  if (lower.startsWith('task')) return 'task'
  if (lower.startsWith('pattern')) return 'pattern'
  if (lower.startsWith('rule')) return 'rule'
  return null
}

/** 缓存命中率卡片背景色：>50% 绿色，<20% 红色，中间黄色 */
function getCacheCardBg(hitRate: number): string {
  if (hitRate > 0.5) return 'bg-green-900/40 border-green-700'
  if (hitRate < 0.2) return 'bg-red-900/40 border-red-700'
  return 'bg-yellow-900/40 border-yellow-700'
}

export function Dashboard() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [costs, setCosts] = useState<CostData | null>(null)
  const [skillStatus, setSkillStatus] = useState<SkillStatus | null>(null)
  const [gatewayStatus, setGatewayStatus] = useState<GateWayStatus | null>(null)
  const [routingStats, setRoutingStats] = useState<RoutingStats | null>(null)
  const [cacheStats, setCacheStats] = useState<CacheStats | null>(null)

  useEffect(() => {
    api.stats().then(setStats).catch(() => {})
    api.costs().then(setCosts).catch(() => {})
    api.getCacheStats().then(setCacheStats).catch(() => {})
    checkSkillStatus()
    checkGatewayStatus()
    fetchRoutingStats()
  }, [])

  async function checkSkillStatus() {
    const start = Date.now()
    try {
      await api.enhance('ping') as EnhanceResult
      setSkillStatus({
        connected: true,
        latency_ms: Date.now() - start,
        last_check: new Date().toLocaleTimeString(),
      })
    } catch {
      setSkillStatus({
        connected: false,
        latency_ms: Date.now() - start,
        last_check: new Date().toLocaleTimeString(),
      })
    }
  }

  async function checkGatewayStatus() {
    const status = await api.getGatewayStatus()
    setGatewayStatus(status)
  }

  async function fetchRoutingStats() {
    try {
      const calls: RoutingCallRecord[] = await api.routingDecisions(100)
      const stats: RoutingStats = { intent: 0, task: 0, pattern: 0, rule: 0, total: 0 }
      for (const c of calls) {
        const src = guessRouteSource(c.decision_source)
        if (src && src in stats) {
          stats[src as keyof RoutingStats]++
          stats.total++
        }
      }
      setRoutingStats(stats)
    } catch {
      // 静默降级——路由统计数据非核心
    }
  }

  const scribe: ScribeStats = (stats as any)?.scribe ?? {}

  /** 路由占比柱状条 */
  function routingBar(label: string, count: number): string {
    if (!routingStats || routingStats.total === 0) return 'w-0'
    const pct = (count / routingStats.total) * 100
    return `w-[${pct.toFixed(0)}%]`
  }

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">总览</h2>

      <div className="grid grid-cols-4 gap-4 mb-4">
        {[
          { label: '总调用次数', value: stats?.total_calls ?? '-' },
          { label: '总成本', value: stats ? `${formatRMB(stats.total_cost)}` : '-' },
          { label: '错误率', value: stats ? `${stats.error_rate}%` : '-' },
          { label: '活跃模型数', value: stats?.active_models ?? '-' },
        ].map(s => (
          <div key={s.label} className="bg-gray-800 rounded-xl p-4 border border-gray-700">
            <div className="text-gray-400 text-sm mb-1">{s.label}</div>
            <div className="text-2xl font-bold text-white">{s.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-3 gap-4 mb-8">
        {/* 书记员统计 */}
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <div className="text-gray-400 text-sm mb-1">书记员案例数</div>
          <div className="text-2xl font-bold text-blue-300">{scribe.total_cases ?? '-'}</div>
        </div>
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <div className="text-gray-400 text-sm mb-1">平均质量评分</div>
          <div className="text-2xl font-bold text-blue-300">{scribe.avg_quality_score != null ? `${scribe.avg_quality_score}` : '-'}</div>
        </div>
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <div className="text-gray-400 text-sm mb-1">书记员累计成本</div>
          <div className="text-2xl font-bold text-blue-300">{scribe.total_cost != null ? `${formatRMB(scribe.total_cost as number)}` : '-'}</div>
        </div>

        {/* Skill 连接状态 */}
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <div className="text-gray-400 text-sm mb-1">Skill 连接</div>
          <div className={`text-2xl font-bold ${skillStatus?.connected ? 'text-green-400' : 'text-yellow-400'}`}>
            {skillStatus?.connected ? '已连接' : '未连接'}
          </div>
          {skillStatus && (
            <div className="text-xs text-gray-500 mt-1">{skillStatus.latency_ms}ms · {skillStatus.last_check}</div>
          )}
        </div>

        {/* 决策网关连接状态（通过 enhance 间接验证） */}
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <div className="text-gray-400 text-sm mb-1">决策网关</div>
          <div className={`text-2xl font-bold ${gatewayStatus?.connected ? 'text-green-400' : 'text-yellow-400'}`}>
            {gatewayStatus?.connected ? '已连接' : '未连接'}
          </div>
          {gatewayStatus && (
            <div className="text-xs text-gray-500 mt-1">{gatewayStatus.latency_ms}ms · {new Date(gatewayStatus.last_check).toLocaleTimeString()}</div>
          )}
        </div>

        {/* 路由统计占比 */}
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <div className="text-gray-400 text-sm mb-1">路由来源占比</div>
          {routingStats && routingStats.total > 0 ? (
            <div className="space-y-1 mt-1">
              {[
                { label: 'intent', count: routingStats.intent, color: 'bg-blue-500' },
                { label: 'task', count: routingStats.task, color: 'bg-green-500' },
                { label: 'pattern', count: routingStats.pattern, color: 'bg-purple-500' },
                { label: 'rule', count: routingStats.rule, color: 'bg-gray-500' },
              ].map(s => (
                <div key={s.label} className="flex items-center gap-2 text-xs">
                  <span className="w-12 text-gray-400 text-right">{s.label}</span>
                  <div className="flex-1 bg-gray-700 rounded-full h-2">
                    <div
                      className={`h-2 rounded-full ${s.color} transition-all`}
                      style={{ width: `${routingStats.total > 0 ? (s.count / routingStats.total) * 100 : 0}%` }}
                    />
                  </div>
                  <span className="w-10 text-gray-300 text-right">
                    {routingStats.total > 0 ? ((s.count / routingStats.total) * 100).toFixed(0) : 0}%
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-gray-500 text-sm mt-1">暂无数据</div>
          )}
        </div>

        {/* 缓存命中率 */}
        <div className={`rounded-xl p-4 border ${cacheStats ? getCacheCardBg(cacheStats.hit_rate) : 'bg-gray-800 border-gray-700'}`}>
          <div className="text-gray-400 text-sm mb-1">缓存命中率</div>
          <div className="text-2xl font-bold text-white">{cacheStats ? `${(cacheStats.hit_rate * 100).toFixed(1)}%` : '-'}</div>
          {cacheStats && (
            <div className="mt-2 space-y-1 text-xs text-gray-400">
              <div className="flex justify-between">
                <span>条目数</span>
                <span className="text-white">{cacheStats.entries}</span>
              </div>
              <div className="flex justify-between">
                <span>命中</span>
                <span className="text-green-300">{cacheStats.hits}</span>
              </div>
              <div className="flex justify-between">
                <span>未命中</span>
                <span className="text-red-300">{cacheStats.misses}</span>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-6">
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-4">成本分布 (按 Provider)</h3>
          {costs?.by_provider ? <ProviderCostChart data={costs.by_provider} /> : <p className="text-gray-500">暂无数据</p>}
        </div>
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          <h3 className="text-lg font-semibold mb-4">成本趋势 (近 30 天)</h3>
          {costs?.by_date ? <TrendChart data={costs.by_date} /> : <p className="text-gray-500">暂无数据</p>}
        </div>
      </div>
    </div>
  )
}
