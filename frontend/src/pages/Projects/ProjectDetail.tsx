import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useProject } from './hooks/useProject'
import { useProjectState } from './hooks/useProjectState'
import { useTimeline } from './hooks/useTimeline'
import { usePhases } from './hooks/usePhases'
import { useFileChanges } from './hooks/useFileChanges'
import { ProjectHeader } from './components/ProjectHeader'
import { PhaseNav } from './components/PhaseNav'
import { TimelineView } from './components/TimelineView'
import { FileChangePanel } from './components/FileChangePanel'

export function ProjectDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const { project, loading: projectLoading, error: projectError } = useProject(id)
  const { state: projectState } = useProjectState(id)

  const [direction, setDirection] = useState<'forward' | 'reverse'>('forward')
  const [selectedPhaseId, setSelectedPhaseId] = useState<number | null>(null)

  const { items: timelineItems, loading: timelineLoading } = useTimeline(id, direction)
  const { phases, loading: phasesLoading } = usePhases(id)
  const { files: fileChanges, loading: fileChangesLoading, totalFilesChanged, totalChanges } = useFileChanges(id)

  // 根据选中的阶段过滤时间线
  const [filteredTimeline, setFilteredTimeline] = useState(timelineItems)
  useEffect(() => {
    if (selectedPhaseId === null) {
      setFilteredTimeline(timelineItems)
    } else {
      setFilteredTimeline(timelineItems.filter(item => item.phase_id === selectedPhaseId))
    }
  }, [timelineItems, selectedPhaseId])

  function handlePhaseSelect(phaseId: number | null) {
    setSelectedPhaseId(phaseId)
  }

  function handleDirectionChange(dir: 'forward' | 'reverse') {
    setDirection(dir)
  }

  function handleInstructionClick(instructionId: number) {
    // T-1708 实现指令展开详情
    console.debug('Instruction clicked:', instructionId)
  }

  if (projectLoading) return <p className="text-gray-500">加载中...</p>
  if (projectError) return <p className="text-red-400">{projectError}</p>
  if (!project) return <p className="text-gray-500">项目不存在</p>

  return (
    <div>
      {/* 返回按钮 */}
      <button
        onClick={() => navigate('/projects')}
        className="text-gray-400 hover:text-white mb-4 inline-flex items-center gap-1 text-sm transition-colors"
      >
        &larr; 返回项目列表
      </button>

      {/* 项目头部 */}
      <ProjectHeader project={project} state={projectState} />

      {/* 三栏布局 */}
      <div className="flex gap-6">
        {/* 左侧：阶段导航 */}
        {!phasesLoading && (
          <PhaseNav
            phases={phases}
            currentPhaseId={selectedPhaseId}
            onSelect={handlePhaseSelect}
          />
        )}

        {/* 中间：演变时间线 */}
        <TimelineView
          items={filteredTimeline}
          loading={timelineLoading}
          direction={direction}
          onDirectionChange={handleDirectionChange}
          selectedPhaseId={selectedPhaseId}
          onInstructionClick={handleInstructionClick}
          projectId={id!}
        />

        {/* 右侧：文件变更全景 */}
        <FileChangePanel
          fileChanges={fileChanges}
          loading={fileChangesLoading}
          totalFilesChanged={totalFilesChanged}
          totalChanges={totalChanges}
        />
      </div>
    </div>
  )
}
