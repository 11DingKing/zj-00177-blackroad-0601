from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import List, Optional
from .models import (
    ProjectCategory, ProjectStatus, ProcessType, ProcessStatus,
    ChangeType, ChangeStatus, ApprovalLevel
)


class ProcessNodeBase(BaseModel):
    process_type: ProcessType
    order_index: int
    plan_start_date: date
    plan_end_date: date
    actual_start_date: Optional[date] = None
    actual_end_date: Optional[date] = None
    status: ProcessStatus = ProcessStatus.PENDING
    is_delayed: bool = False
    delay_days: int = 0
    remark: Optional[str] = None


class ProcessNodeCreate(ProcessNodeBase):
    pass


class ProcessNodeUpdate(BaseModel):
    actual_start_date: Optional[date] = None
    actual_end_date: Optional[date] = None
    status: Optional[ProcessStatus] = None
    remark: Optional[str] = None


class ProcessNode(ProcessNodeBase):
    id: int
    project_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProjectBase(BaseModel):
    name: str
    category: ProjectCategory
    location: str
    start_stake: Optional[str] = None
    end_stake: Optional[str] = None
    construction_unit: str
    plan_start_date: date
    plan_end_date: date
    actual_start_date: Optional[date] = None
    actual_end_date: Optional[date] = None
    estimated_investment: float = Field(..., ge=0)
    used_investment: float = 0.0
    status: ProjectStatus = ProjectStatus.NOT_STARTED
    description: Optional[str] = None


class ProjectCreate(ProjectBase):
    process_nodes: List[ProcessNodeCreate] = []


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[ProjectCategory] = None
    location: Optional[str] = None
    start_stake: Optional[str] = None
    end_stake: Optional[str] = None
    construction_unit: Optional[str] = None
    plan_start_date: Optional[date] = None
    plan_end_date: Optional[date] = None
    actual_start_date: Optional[date] = None
    actual_end_date: Optional[date] = None
    estimated_investment: Optional[float] = Field(None, ge=0)
    used_investment: Optional[float] = Field(None, ge=0)
    status: Optional[ProjectStatus] = None
    description: Optional[str] = None


class Project(ProjectBase):
    id: int
    process_nodes: List[ProcessNode] = []
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProgressReportBase(BaseModel):
    report_date: date
    mileage_or_location: str
    image_progress: float = Field(..., ge=0, le=100)
    used_investment: float = Field(..., ge=0)
    description: Optional[str] = None


class ProgressReportCreate(ProgressReportBase):
    project_id: int


class ProgressReport(ProgressReportBase):
    id: int
    project_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class TrafficControlBase(BaseModel):
    control_type: str
    closed_location: str
    plan_start_date: date
    plan_end_date: date
    detour_arrangement: str
    is_active: bool = True
    remark: Optional[str] = None


class TrafficControlCreate(TrafficControlBase):
    project_id: int


class TrafficControlUpdate(BaseModel):
    control_type: Optional[str] = None
    closed_location: Optional[str] = None
    plan_start_date: Optional[date] = None
    plan_end_date: Optional[date] = None
    detour_arrangement: Optional[str] = None
    is_active: Optional[bool] = None
    remark: Optional[str] = None


class TrafficControl(TrafficControlBase):
    id: int
    project_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ChangeApprovalBase(BaseModel):
    approval_level: ApprovalLevel
    approver: str
    approval_date: Optional[date] = None
    decision: Optional[bool] = None
    comment: Optional[str] = None


class ChangeApprovalCreate(ChangeApprovalBase):
    change_request_id: int


class ChangeApproval(ChangeApprovalBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ChangeRequestBase(BaseModel):
    change_type: ChangeType
    title: str
    reason: str
    involved_process_types: Optional[str] = None
    investment_delta: float = Field(..., description="增减投资（万元，正值调增，负值调减）")
    schedule_delta_days: int = Field(0, description="增减工期（天，正值顺延，负值提前）")
    originator: Optional[str] = None
    submit_date: date
    remark: Optional[str] = None


class ChangeRequestCreate(ChangeRequestBase):
    project_id: int


class ChangeRequestSubmit(BaseModel):
    pass


class ChangeRequestUpdate(BaseModel):
    change_type: Optional[ChangeType] = None
    title: Optional[str] = None
    reason: Optional[str] = None
    involved_process_types: Optional[str] = None
    investment_delta: Optional[float] = None
    schedule_delta_days: Optional[int] = None
    originator: Optional[str] = None
    submit_date: Optional[date] = None
    remark: Optional[str] = None


class ChangeRequestApproval(BaseModel):
    approver: str
    decision: bool
    comment: Optional[str] = None


class ChangeRequest(ChangeRequestBase):
    id: int
    project_id: int
    change_no: str
    status: ChangeStatus
    current_approval_level: Optional[ApprovalLevel] = None
    required_approval_level: ApprovalLevel
    approvals: List[ChangeApproval] = []
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class InvestmentBaselineLog(BaseModel):
    id: int
    project_id: int
    change_request_id: Optional[int] = None
    old_estimated_investment: float
    new_estimated_investment: float
    old_plan_end_date: Optional[date] = None
    new_plan_end_date: Optional[date] = None
    adjustment_reason: str
    effective_date: date
    operator: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ProjectWithDetails(Project):
    progress_reports: List[ProgressReport] = []
    traffic_controls: List[TrafficControl] = []
    change_requests: List[ChangeRequest] = []
    baseline_logs: List[InvestmentBaselineLog] = []


class ProjectChangeStats(BaseModel):
    project_id: int
    project_name: str
    change_count: int
    approved_change_count: int
    total_investment_delta: float
    total_schedule_delta_days: int
    original_estimated_investment: float
    current_estimated_investment: float
    original_plan_end_date: Optional[date] = None
    current_plan_end_date: Optional[date] = None


class StatisticsResponse(BaseModel):
    project_counts_by_category: dict
    total_investment: float
    total_used_investment: float
    investment_execution_rate: float
    total_projects: int
    completed_projects: int
    on_time_completion_rate: float
    in_progress_projects: int
    progress_distribution: dict
    delayed_projects: List[Project]
    total_change_count: int
    total_approved_investment_delta: float
    total_approved_schedule_delta_days: int
    project_change_stats: List[ProjectChangeStats]
