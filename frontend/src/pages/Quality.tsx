import { useEffect, useState } from 'react'
import { api } from '../lib/api'

export function Quality() {
  const [content, setContent] = useState('')

  useEffect(() => {
    api.quality().then(setContent)
  }, [])

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">质量评估</h2>
      <div className="bg-gray-800 rounded-xl p-4 border border-gray-700 mb-4">
        <pre className="whitespace-pre-wrap text-gray-200 font-sans">{content || '加载中...'}</pre>
      </div>
    </div>
  )
}
