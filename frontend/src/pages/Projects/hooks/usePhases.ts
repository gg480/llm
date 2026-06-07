import { useState, useEffect, useCallback } from 'react'
import { api, type Phase } from '../../../lib/api'

export function usePhases(projectId: string | undefined) {
  const [phases, setPhases] = useState<Phase[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const reload = useCallback(() => {
    if (!projectId) return
    setLoading(true)
    setError('')
    api.getProjectPhases(projectId)
      .then(setPhases)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [projectId])

  useEffect(() => { reload() }, [reload])

  return { phases, loading, error, reload }
}
