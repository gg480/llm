import { useState, useEffect, useCallback, useRef } from 'react'
import { api, MIPProjectCard, MIPProject, MIPProjectStatus, MIPScanResult, MIPInvocation, MIPErrorPattern, MIPEvent, MIPControlResult } from '../../lib/api'

/** 项目列表 + 定时刷新 */
export function useMIPList(refreshMs = 30_000) {
  const [list, setList] = useState<(MIPProjectCard)[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try {
      const data = await api.mipList()
      setList(data)
      setError('')
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
    const timer = setInterval(load, refreshMs)
    return () => clearInterval(timer)
  }, [load, refreshMs])

  return { list, loading, error, reload: load }
}

/** 单个项目详情 + 实时状态 */
export function useMIPDetail(id: string) {
  const [project, setProject] = useState<MIPProject | null>(null)
  const [status, setStatus] = useState<MIPProjectStatus | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!id) return
    setLoading(true)
    api.mipGet(id).then(result => {
      setProject(result.data)
      setStatus(result.status)
    }).catch(() => {}).finally(() => setLoading(false))
  }, [id])

  const refreshStatus = useCallback(async () => {
    if (!id) return
    const s = await api.mipHealthOne(id)
    setStatus(s)
  }, [id])

  return { project, status, loading, refreshStatus }
}

/** 启动/停止/重启 */
export function useMIPControl(id: string) {
  const [operating, setOperating] = useState(false)

  const start = useCallback(async () => {
    setOperating(true)
    try { return await api.mipStart(id) } finally { setOperating(false) }
  }, [id])

  const stop = useCallback(async () => {
    setOperating(true)
    try { return await api.mipStop(id) } finally { setOperating(false) }
  }, [id])

  const restart = useCallback(async () => {
    setOperating(true)
    try { return await api.mipRestart(id) } finally { setOperating(false) }
  }, [id])

  return { start, stop, restart, operating }
}

/** 调用记录列表 */
export function useMIPInvocations(projectPath?: string, limit = 20) {
  const [list, setList] = useState<MIPInvocation[]>([])

  useEffect(() => {
    api.mipInvocations(projectPath, limit).then(setList).catch(() => {})
  }, [projectPath, limit])

  return list
}

/** 错误模式聚合 */
export function useMIPErrors(projectId?: string) {
  const [errors, setErrors] = useState<MIPErrorPattern[]>([])

  const load = useCallback(() => {
    api.mipErrors(projectId).then(setErrors).catch(() => {})
  }, [projectId])

  useEffect(() => { load() }, [load])

  return { errors, reload: load, resolve: (id: number) => api.mipResolveError(id).then(load) }
}
