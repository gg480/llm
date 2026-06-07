export function Settings() {
  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold mb-6">设置</h1>

      {/* 当前模型 */}
      <section className="bg-gray-800 rounded-lg p-5 mb-6">
        <h2 className="text-lg font-semibold mb-3">当前模型</h2>
        <div className="flex items-center gap-4 p-4 bg-gray-900 rounded-lg">
          <div className="w-10 h-10 rounded-full bg-blue-600 flex items-center justify-center text-white font-bold text-sm">
            AR
          </div>
          <div>
            <div className="text-white text-lg font-medium">autoRunning</div>
            <div className="text-sm text-gray-400">
              虚拟模型名 — 后端自动路由到实际 LLM
            </div>
          </div>
        </div>
        <p className="text-sm text-gray-400 mt-3">
          Trae IDE 只需配置一个模型名 <code className="text-blue-400 bg-gray-900 px-1 rounded">autoRunning</code>，
          后端根据上下文智能选择 local / deepseekflash / deepseekpro 进行路由。
        </p>
      </section>

      {/* Trae IDE 配置指引 */}
      <section className="bg-gray-800 rounded-lg p-5 mb-6">
        <h2 className="text-lg font-semibold mb-3">Trae IDE 配置指引</h2>
        <p className="text-sm text-gray-400 mb-3">
          在 Trae IDE 中配置自定义 API Provider，连接到 LLM-Router：
        </p>
        <div className="bg-gray-900 rounded p-3 text-sm space-y-1 text-gray-300">
          <p><span className="text-blue-400">API URL:</span> http://localhost:9433/v1</p>
          <p><span className="text-blue-400">API Key:</span> 任意值（如 sk-111）</p>
          <p><span className="text-blue-400">模型 ID:</span> autoRunning</p>
        </div>
        <p className="text-xs text-gray-500 mt-2">
          Trae → autoRunning → 后端路由 → 实际模型。所有调用自动记录到 LLM-Router。
        </p>
      </section>
    </div>
  )
}
