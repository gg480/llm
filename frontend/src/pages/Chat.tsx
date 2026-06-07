import { useEffect, useRef, useState } from 'react'
import { api, formatRMB, chatStream, type TaskInfo, type ChatResult, type ClarifyResult } from '../lib/api'
import { QualityBar } from '../components/QualityBar'

export function ChatPage() {
  const [tasks, setTasks] = useState<TaskInfo[]>([])
  const [taskId, setTaskId] = useState('')
  const [message, setMessage] = useState('')
  const [result, setResult] = useState<ChatResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [streamMode, setStreamMode] = useState(true)
  const [clarifyFirst, setClarifyFirst] = useState(true)
  const [streamContent, setStreamContent] = useState('')
  const abortRef = useRef<AbortController | null>(null)

  const [clarify, setClarify] = useState<ClarifyResult | null>(null)
  const [showClarify, setShowClarify] = useState(false)

  useEffect(() => {
    api.tasks().then(setTasks)
  }, [])

  const handleSend = async () => {
    if (!message) return

    if (abortRef.current) {
      abortRef.current.abort()
    }

    if (!clarifyFirst || taskId) {
      handleDirectSend()
      return
    }

    setLoading(true)
    setShowClarify(false)
    setClarify(null)

    try {
      const clar = await api.clarify(message)
      setClarify(clar)

      if (clar.clarification_needed && clar.clarification) {
        setShowClarify(true)
        setLoading(false)
      } else {
        setTaskId(clar.intent)
        handleDirectSend(clar.intent)
      }
    } catch (e: unknown) {
      setResult({ content: '', model: '', input_tokens: 0, output_tokens: 0, cost: 0, latency_ms: 0, error: `意图识别失败: ${(e as Error).message}`, quality_score: 0, quality_breakdown: '' })
      setLoading(false)
    }
  }

  const handleConfirmIntent = async (confirmedIntent: string) => {
    setShowClarify(false)
    setLoading(true)
    setStreamContent('')

    if (streamMode) {
      abortRef.current = chatStream(
        { task_id: confirmedIntent, message },
        {
          onToken: (token) => setStreamContent(prev => prev + token),
          onDone: () => { setLoading(false); abortRef.current = null },
          onError: (err) => {
            setResult({ content: streamContent, model: '', input_tokens: 0, output_tokens: 0, cost: 0, latency_ms: 0, error: err, quality_score: 0, quality_breakdown: '' })
            setLoading(false)
            abortRef.current = null
          },
        },
      )
    } else {
      try {
        const res = await api.clarifyAndChat(message, confirmedIntent)
        setResult(res)
      } catch (e: unknown) {
        setResult({ content: '', model: '', input_tokens: 0, output_tokens: 0, cost: 0, latency_ms: 0, error: (e as Error).message, quality_score: 0, quality_breakdown: '' })
      }
      setLoading(false)
    }
  }

  const handleDirectSend = async (overrideIntent?: string) => {
    const intent = overrideIntent || taskId
    if (!intent) {
      setResult({ content: '', model: '', input_tokens: 0, output_tokens: 0, cost: 0, latency_ms: 0, error: '请选择任务类型或开启自动意图识别（澄清按钮）', quality_score: 0, quality_breakdown: '' })
      setLoading(false)
      return
    }
    setStreamContent('')
    setResult(null)
    setLoading(true)
    setShowClarify(false)

    if (streamMode) {
      abortRef.current = chatStream(
        { task_id: intent, message },
        {
          onToken: (token) => setStreamContent(prev => prev + token),
          onDone: () => { setLoading(false); abortRef.current = null },
          onError: (err) => {
            setResult({ content: streamContent, model: '', input_tokens: 0, output_tokens: 0, cost: 0, latency_ms: 0, error: err, quality_score: 0, quality_breakdown: '' })
            setLoading(false)
            abortRef.current = null
          },
        },
      )
    } else {
      try {
        const res = await api.chat({ task_id: intent, message })
        setResult(res)
      } catch (e: unknown) {
        setResult({ content: '', model: '', input_tokens: 0, output_tokens: 0, cost: 0, latency_ms: 0, error: (e as Error).message, quality_score: 0, quality_breakdown: '' })
      }
      setLoading(false)
    }
  }

  const handleStop = () => {
    if (abortRef.current) {
      abortRef.current.abort()
      abortRef.current = null
      setLoading(false)
    }
  }

  const displayContent = streamMode ? streamContent : (result?.content || '')
  const showResult = result || (streamMode && streamContent)
  const isStreaming = streamMode && loading

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">聊天测试</h2>

      <div className="bg-gray-800 rounded-xl p-4 border border-gray-700 mb-4">
        <div className="flex gap-4 mb-4">
          <select
            className="bg-gray-700 text-white rounded-lg px-3 py-2 border border-gray-600"
            value={taskId}
            onChange={e => setTaskId(e.target.value)}
          >
            <option value="">自动识别意图</option>
            {tasks.map(t => (
              <option key={t.id} value={t.id}>{t.name} ({t.id})</option>
            ))}
          </select>
          <input
            className="flex-1 bg-gray-700 text-white rounded-lg px-3 py-2 border border-gray-600"
            placeholder="输入消息..."
            value={message}
            onChange={e => setMessage(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !loading && handleSend()}
          />
          <button
            className={`px-3 py-2 rounded-lg text-xs font-medium ${clarifyFirst ? 'bg-yellow-700 text-white' : 'bg-gray-600 text-gray-300'}`}
            onClick={() => setClarifyFirst(!clarifyFirst)}
            title="开启后自动识别意图，不确定时反问确认"
          >
            澄清
          </button>
          <button
            className={`px-3 py-2 rounded-lg text-xs font-medium ${streamMode ? 'bg-green-700 text-white' : 'bg-gray-600 text-gray-300'}`}
            onClick={() => setStreamMode(!streamMode)}
          >
            SSE
          </button>
          {isStreaming ? (
            <button
              className="bg-red-600 text-white px-6 py-2 rounded-lg hover:bg-red-700"
              onClick={handleStop}
            >
              停止
            </button>
          ) : (
            <button
              className="bg-blue-600 text-white px-6 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-50"
              onClick={handleSend}
              disabled={loading || !message}
            >
              {loading ? '分析中...' : '发送'}
            </button>
          )}
        </div>
        {isStreaming && !showClarify && (
          <div className="text-xs text-green-400 mb-2 animate-pulse">
            ~~ 流式接收中...
          </div>
        )}
      </div>

      {showClarify && clarify?.clarification && (
        <div className="bg-gray-800 rounded-xl p-4 border border-yellow-600 mb-4">
          <div className="flex items-center gap-2 text-yellow-400 mb-3">
            <span className="text-lg">🤔</span>
            <span className="font-medium">意图确认</span>
            <span className="text-xs text-gray-500 ml-2">({clarify.source}, 置信度 {clarify.confidence})</span>
          </div>
          <p className="text-gray-200 mb-3">{clarify.clarification.prompt}</p>
          <div className="flex flex-wrap gap-2">
            {clarify.clarification.options.map(opt => (
              <button
                key={opt.intent}
                className="bg-gray-700 text-white px-4 py-2 rounded-lg hover:bg-blue-700 border border-gray-600 text-sm"
                onClick={() => handleConfirmIntent(opt.intent)}
              >
                {opt.label}
                <span className="text-gray-400 ml-1 text-xs">({opt.reason})</span>
              </button>
            ))}
          </div>
          <div className="mt-3 text-xs text-gray-500">
            分析理由: {clarify.reason}
          </div>
        </div>
      )}

      {showResult && (
        <div className="bg-gray-800 rounded-xl p-4 border border-gray-700">
          {result && (
            <div className="flex gap-4 text-sm text-gray-400 mb-3">
              {result.model && <span>模型: {result.model}</span>}
              <span>延迟: {result.latency_ms.toFixed(0)}ms</span>
              <span>Token: {result.input_tokens}/{result.output_tokens}</span>
              <span>成本: {formatRMB(result.cost)}</span>
              {result.quality_score > 0 && <span>质量: <QualityBar score={result.quality_score} /></span>}
              {result.confirmed_intent && <span>意图: {result.confirmed_intent}</span>}
              {result.context_used && <span className="text-blue-400">📄 上下文已加载 ({result.context_files} 文件)</span>}
            </div>
          )}
          {result?.error ? (
            <div className="text-red-400">{result.error}</div>
          ) : (
            <pre className="whitespace-pre-wrap text-gray-200 font-sans">{displayContent}</pre>
          )}
        </div>
      )}
    </div>
  )
}
