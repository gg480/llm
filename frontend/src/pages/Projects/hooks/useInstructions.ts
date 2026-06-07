import { useState, useEffect, useCallback } from 'react'
import { api, type InstructionsResponse } from '../../../lib/api'

export function useInstructions(projectId: string | undefined, limit?: number, offset?: number) {
  const [data, setData] = useState<InstructionsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const reload = useCallback(() => {
    if (!projectId) return
    setLoading(true)
    setError('')
    api.getProjectInstructions(projectId, limit, offset)
      .then(setData)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [projectId, limit, offset])

  useEffect(() => { reload() }, [reload])

  return { instructions: data?.items ?? [], total: data?.total ?? 0, loading, error, reload }
}
