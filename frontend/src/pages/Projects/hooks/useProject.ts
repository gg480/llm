import { useState, useEffect, useCallback } from 'react'
import { api, type ProjectInfo } from '../../../lib/api'

export function useProject(projectId: string | undefined) {
  const [project, setProject] = useState<ProjectInfo | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const reload = useCallback(() => {
    if (!projectId) return
    setLoading(true)
    setError('')
    api.getProject(projectId)
      .then(setProject)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [projectId])

  useEffect(() => { reload() }, [reload])

  return { project, loading, error, reload }
}
