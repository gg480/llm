import { useState, useEffect, useCallback } from 'react'
import { api, type FileChangesResponse } from '../../../lib/api'

export function useFileChanges(projectId: string | undefined, sortBy?: string) {
  const [data, setData] = useState<FileChangesResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const reload = useCallback(() => {
    if (!projectId) return
    setLoading(true)
    setError('')
    api.getProjectFileChanges(projectId, sortBy)
      .then(setData)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [projectId, sortBy])

  useEffect(() => { reload() }, [reload])

  return { files: data?.files ?? [], totalFilesChanged: data?.total_files_changed ?? 0, totalChanges: data?.total_changes ?? 0, loading, error, reload }
}
