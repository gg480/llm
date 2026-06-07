// 项目页面专用类型定义
// 从 api.ts 提取，加上新 API 的类型定义
import type {
  ProjectInfo,
  ProjectState,
  TimelineResponse,
  Phase,
  FileChangesResponse,
  InstructionsResponse,
  TimelineItem,
  FileChangeSummary,
  StateDiffSummary,
  Instruction,
} from '../../lib/api'

export type {
  ProjectInfo,
  ProjectState,
  TimelineResponse,
  Phase,
  FileChangesResponse,
  InstructionsResponse,
  TimelineItem,
  FileChangeSummary,
  StateDiffSummary,
  Instruction,
}

export interface ProjectHeaderProps {
  project: ProjectInfo
  state?: ProjectState | null
}

export interface PhaseNavProps {
  phases: Phase[]
  currentPhaseId: number | null
  onSelect: (phaseId: number | null) => void
}

export interface InstructionCardProps {
  item: TimelineItem
  projectId: string
  isExpanded: boolean
  onToggle: () => void
}

export interface TimelineViewProps {
  items: TimelineItem[]
  loading: boolean
  direction: 'forward' | 'reverse'
  onDirectionChange: (dir: 'forward' | 'reverse') => void
  selectedPhaseId: number | null
  onInstructionClick: (instructionId: number) => void
  projectId: string
}

export interface FileChangePanelProps {
  fileChanges: FileChangeSummary[]
  loading: boolean
  totalFilesChanged: number
  totalChanges: number
}

export interface StateDiffViewProps {
  beforeState: ProjectState | null
  afterState: ProjectState | null
  stateDiff: StateDiffSummary
}

export interface InstructionExpandProps {
  projectId: string
  instructionId: number
  stateDiff: StateDiffSummary
  isExpanded: boolean
}
