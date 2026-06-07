import { useState, useEffect, useCallback } from 'react'
import { api, type ProjectState } from '../../../lib/api'

export function useProjectState(projectId: string | undefined) {
  const [state, setState] = useState<ProjectState | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const reload = useCallback(() => {
    if (!projectId) return
    setLoading(true)
    setError('')
    api.getProjectState(projectId)
      .then(setState)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [projectId])

  useEffect(() => { reload() }, [reload])

  return { state, loading, error, reload }
}
