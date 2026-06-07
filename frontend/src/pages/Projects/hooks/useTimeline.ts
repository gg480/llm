import { useState, useEffect, useCallback } from 'react'
import { api, type TimelineResponse } from '../../../lib/api'

export function useTimeline(projectId: string | undefined, direction?: string) {
  const [data, setData] = useState<TimelineResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const reload = useCallback(() => {
    if (!projectId) return
    setLoading(true)
    setError('')
    api.getProjectTimeline(projectId, direction)
      .then(setData)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [projectId, direction])

  useEffect(() => { reload() }, [reload])

  return { items: data?.items ?? [], totalInstructions: data?.total_instructions ?? 0, loading, error, reload }
}
