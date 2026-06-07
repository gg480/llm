import { useEffect, useState, useCallback } from 'react'
import { api, formatRMB, type CaseRecordV2 } from '../lib/api'

/* ── 工具函数 ── */

function truncate(text: string, max: number): string {
  if (text.length <= max) return text
  return text.slice(0, max) + '...'
}

function formatDate(iso: string): string {
  return iso ? iso.slice(0, 19).replace('T', ' ') : ''
}

function qualityColor(score: number): string {
  if (score >= 80) return 'text-emerald-400'
  if (score >= 60) return 'text-amber-400'
  return 'text-red-400'
}

function qualityBg(score: number): string {
  if (score >= 80) return 'bg-emerald-900/60 text-emerald-300'
  if (score >= 60) return 'bg-amber-900/60 text-amber-300'
  return 'bg-red-900/60 text-red-300'
}

/** 来源标签 */
function sourceLabel(source: string): { text: string; className: string } {
  return source === 'litellm'
    ? { text: 'LiteLLM', className: 'bg-indigo-900/60 text-indigo-300' }
    : { text: '手动', className: 'bg-gray-700 text-gray-400' }
}

/* ── 组件 ── */

interface StatsBarProps {
  total: number
  searchTotal: number | null
  query: string
}

function StatsBar({ total, searchTotal, query }: StatsBarProps) {
  return (
    <div className="flex items-center gap-3 text-sm text-gray-400 mb-5">
      <span>
        共 <strong className="text-gray-200">{total}</strong> 条案例
      </span>
      {query && searchTotal !== null && (
        <span>
          搜索到 <strong className="text-gray-200">{searchTotal}</strong> 条
        </span>
      )}
    </div>
  )
}

function CaseCard({ c, onClick }: { c: CaseRecordV2; onClick: () => void }) {
  return (
    <div
      role="button"
      tabIndex={0}
      className="bg-gray-800/80 rounded-xl border border-gray-700/60 p-4 hover:border-blue-500/50 hover:bg-gray-800 cursor-pointer transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500/50"
      onClick={onClick}
      onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onClick() } }}
    >
      {/* 第一行：摘要（有摘要显示摘要，否则截取用户输入） */}
      <div className="flex items-start justify-between gap-3 mb-3">
        <p className="text-gray-100 text-sm leading-relaxed flex-1">
          {c.summary || truncate(c.user_input, 100)}
        </p>
        <span className={`shrink-0 px-2 py-0.5 rounded text-xs font-medium whitespace-nowrap ${qualityBg(c.quality_score)}`}>
          {c.quality_score.toFixed(0)}分
        </span>
      </div>

      {/* 第二行：元信息标签 */}
      <div className="flex items-center gap-2 flex-wrap text-xs mb-3">
        <span className="px-2 py-0.5 rounded bg-gray-700/80 text-blue-300 font-medium">
          {c.intent}
        </span>
        <span className="text-gray-500">
          {c.provider}/{c.model}
        </span>
        <span className={sourceLabel(c.source).className + ' px-1.5 py-0.5 rounded text-xs'}>
          {sourceLabel(c.source).text}
        </span>
      </div>

      {/* 第三行：标签 */}
      {c.tags.length > 0 && (
        <div className="flex gap-1.5 flex-wrap mb-3">
          {c.tags.slice(0, 6).map((t) => (
            <span key={t} className="bg-gray-700/50 text-gray-400 px-2 py-0.5 rounded-md text-xs border border-gray-600/30">
              {t}
            </span>
          ))}
          {c.tags.length > 6 && (
            <span className="text-gray-600 text-xs self-center">+{c.tags.length - 6}</span>
          )}
        </div>
      )}

      {/* 第四行：成本 + 时间 */}
      <div className="flex items-center justify-between text-xs text-gray-500">
        <span>{formatRMB(c.cost)}</span>
        <span>{formatDate(c.created_at)}</span>
      </div>
    </div>
  )
}

/* ── 详情弹窗 ── */

function CaseDetail({ c, onClose }: { c: CaseRecordV2; onClose: () => void }) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
      onClick={onClose}
      role="dialog"
      aria-label={`案例 #${c.id} 详情`}
    >
      <div
        className="bg-gray-850 rounded-xl border border-gray-700 p-6 max-w-2xl w-full max-h-[85vh] overflow-auto shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* 标题栏 */}
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-100">
            案例 #{c.id}
          </h2>
          <button
            onClick={onClose}
            className="text-gray-400 hover:text-white text-xl leading-none p-1 rounded focus:outline-none focus:ring-2 focus:ring-blue-500/40 transition-colors"
            aria-label="关闭详情"
          >
            &times;
          </button>
        </div>

        {/* 摘要 */}
        {c.summary && (
          <div className="bg-gray-900/50 rounded-lg p-3 mb-4 border border-gray-700/50">
            <p className="text-gray-300 text-sm">{c.summary}</p>
          </div>
        )}

        {/* 详情网格 */}
        <div className="flex flex-col gap-4 text-sm">
          {/* 元信息 */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <MetaField label="意图" value={c.intent} highlight />
            <MetaField label="来源" value={sourceLabel(c.source).text} />
            <MetaField label="模型" value={`${c.provider}/${c.model}`} />
            <MetaField label="质量" value={`${c.quality_score.toFixed(0)}分`} highlight />
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <MetaField label="成本" value={formatRMB(c.cost)} />
            <MetaField label="Token" value={`${c.input_tokens}/${c.output_tokens}`} />
            <MetaField label="延迟" value={`${c.latency_ms}ms`} />
            <MetaField label="时间" value={formatDate(c.created_at)} />
          </div>

          {/* 标签 */}
          {c.tags.length > 0 && (
            <div>
              <span className="text-gray-500 text-xs mb-1 block">标签</span>
              <div className="flex gap-1.5 flex-wrap">
                {c.tags.map((t) => (
                  <span key={t} className="bg-gray-700/60 text-gray-300 px-2 py-0.5 rounded-md text-xs border border-gray-600/30">
                    {t}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* 用户输入 */}
          <div>
            <span className="text-gray-500 text-xs mb-1 block">用户输入</span>
            <pre className="bg-gray-900 rounded-lg p-3 text-gray-200 whitespace-pre-wrap text-sm leading-relaxed max-h-40 overflow-auto">
              {c.user_input}
            </pre>
          </div>

          {/* 模型回复 */}
          <div>
            <span className="text-gray-500 text-xs mb-1 block">模型回复</span>
            <pre className="bg-gray-900 rounded-lg p-3 text-gray-200 whitespace-pre-wrap text-sm leading-relaxed max-h-60 overflow-auto">
              {c.response_content}
            </pre>
          </div>
        </div>
      </div>
    </div>
  )
}

function MetaField({ label, value, highlight }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div>
      <span className="text-gray-500 text-xs">{label}</span>
      <p className={highlight ? 'text-blue-300 font-medium' : 'text-gray-200'}>
        {value}
      </p>
    </div>
  )
}

/* ── 搜索栏 ── */

function SearchBar({ query, setQuery, tagInput, setTagInput, onSearch, loading }: {
  query: string
  setQuery: (v: string) => void
  tagInput: string
  setTagInput: (v: string) => void
  onSearch: () => void
  loading: boolean
}) {
  return (
    <form
      onSubmit={(e) => { e.preventDefault(); onSearch() }}
      className="flex gap-3 mb-5"
    >
      <label className="sr-only" htmlFor="case-search">搜索案例</label>
      <input
        id="case-search"
        className="flex-1 bg-gray-800 rounded-lg px-4 py-2.5 text-gray-100 border border-gray-700 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500/50 transition-colors text-sm"
        placeholder="搜索关键词..."
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />
      <label className="sr-only" htmlFor="case-tag-filter">标签过滤</label>
      <input
        id="case-tag-filter"
        className="w-44 bg-gray-800 rounded-lg px-4 py-2.5 text-gray-100 border border-gray-700 placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-500/40 focus:border-blue-500/50 transition-colors text-sm"
        placeholder="标签 (逗号分隔)"
        value={tagInput}
        onChange={(e) => setTagInput(e.target.value)}
      />
      <button
        type="submit"
        disabled={loading}
        className="px-5 py-2.5 bg-blue-600 text-white rounded-lg hover:bg-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-400/40 disabled:opacity-50 transition-colors text-sm font-medium"
      >
        {loading ? '搜索中...' : '搜索'}
      </button>
    </form>
  )
}

/* ── 页面主体 ── */

export function Cases() {
  const [cases, setCases] = useState<CaseRecordV2[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [tagInput, setTagInput] = useState('')
  const [selected, setSelected] = useState<CaseRecordV2 | null>(null)
  const [totalCount, setTotalCount] = useState(0)

  const tags = tagInput.split(',').map((t) => t.trim()).filter(Boolean)
  const isSearching = query !== '' || tags.length > 0

  const load = useCallback(() => {
    setLoading(true)
    setError('')
    api.searchCases(query, tags.length ? tags : undefined, 50)
      .then((data) => {
        setCases(data)
        if (!isSearching) setTotalCount(data.length)
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false))
  }, [query, tags, isSearching])

  // 初次加载获取总数 + 最近案例
  useEffect(() => {
    api.getScribeStats()
      .then((stats) => setTotalCount(stats.total_cases))
      .catch(() => {})
    load()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // 搜索时重新加载
  useEffect(() => {
    if (query || tags.length > 0) load()
  }, [query, tags.length]) // eslint-disable-line react-hooks/exhaustive-deps

  /* ── 键盘导航：ESC 关闭详情 ── */
  useEffect(() => {
    if (!selected) return
    const handler = (e: KeyboardEvent) => { if (e.key === 'Escape') setSelected(null) }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [selected])

  return (
    <div>
      {/* 标题 */}
      <div className="flex items-center justify-between mb-5">
        <h2 className="text-xl font-semibold text-gray-100">案例库</h2>
      </div>

      {/* 搜索 */}
      <SearchBar
        query={query}
        setQuery={setQuery}
        tagInput={tagInput}
        setTagInput={setTagInput}
        onSearch={load}
        loading={loading}
      />

      {/* 统计 */}
      <StatsBar
        total={totalCount}
        searchTotal={isSearching ? cases.length : null}
        query={query}
      />

      {/* 状态 */}
      {loading && (
        <div className="flex items-center gap-3 text-gray-500 py-8">
          <div className="w-5 h-5 border-2 border-gray-600 border-t-blue-400 rounded-full animate-spin" />
          <span className="text-sm">加载中...</span>
        </div>
      )}

      {error && (
        <div className="bg-red-900/30 border border-red-800 rounded-lg p-4 text-red-300 text-sm" role="alert">
          {error}
        </div>
      )}

      {!loading && !error && cases.length === 0 && (
        <div className="text-center py-16 text-gray-500">
          <p className="text-lg mb-2">暂无案例数据</p>
          <p className="text-sm">尝试更换搜索关键词或标签</p>
        </div>
      )}

      {/* 卡片列表 */}
      {!loading && !error && cases.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {cases.map((c) => (
            <CaseCard
              key={c.id}
              c={c}
              onClick={() => setSelected(selected?.id === c.id ? null : c)}
            />
          ))}
        </div>
      )}

      {/* 详情弹窗 */}
      {selected && (
        <CaseDetail
          c={selected}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  )
}
