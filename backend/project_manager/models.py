from pydantic import BaseModel
from typing import Optional


class ProjectBase(BaseModel):
    name: str
    description: str = ""
    status: str = "active"
    baseline_version: str = ""
    data_source: str = "autorunning_scribe"


class ProjectCreate(ProjectBase):
    pass


class Project(ProjectBase):
    id: str
    created_at: str
    updated_at: str


class BaselineCreate(BaseModel):
    version: str
    snapshot: dict = {}


class Baseline(BaseModel):
    id: str
    project_id: str
    version: str
    snapshot: dict
    created_at: str


class ProjectEventCreate(BaseModel):
    event_type: str
    content: str
    source: str = "manual"


class SessionCreate(BaseModel):
    project_id: str
    started_at: str = ""
    ended_at: str = ""


class Session(BaseModel):
    id: str
    project_id: str
    started_at: str
    ended_at: str = ""
    total_prompts: int = 0
    status: str = "active"


class PromptRecordCreate(BaseModel):
    session_id: str
    sequence: int
    role: str
    content: str
    model: str = ""
    intent: str = ""
    decision_source: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    has_tool_calls: bool = False


class PromptRecord(BaseModel):
    id: int
    session_id: str
    sequence: int
    role: str
    content: str
    model: str
    intent: str
    decision_source: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    has_tool_calls: bool
    created_at: str


class FileChangeCreate(BaseModel):
    prompt_id: int
    file_path: str
    change_type: str
    diff_summary: str = ""


class FileChange(BaseModel):
    id: int
    prompt_id: int
    file_path: str
    change_type: str
    diff_summary: str
    created_at: str


class LifelineEvent(BaseModel):
    id: int
    project_id: str
    session_id: str = ""
    prompt_id: Optional[int] = None
    event_type: str
    description: str
    detail: Optional[dict] = None
    source: str
    timestamp: str


class Instruction(BaseModel):
    id: int
    project_id: str
    session_id: str
    sequence: int
    summary: str
    full_input: str = ""
    prompt_count: int = 0
    file_change_count: int = 0
    before_state: dict = {}
    after_state: dict = {}
    state_diff: dict = {}
    phase_id: Optional[int] = None
    created_at: str


class Phase(BaseModel):
    id: int
    project_id: str
    name: str
    sequence: int
    status: str = "pending"  # pending | active | completed
    milestone_event_id: Optional[int] = None
    instruction_count: int = 0
    started_at: str
    completed_at: Optional[str] = None
