from pydantic import BaseModel, Field
from datetime import date, datetime
from typing import List, Optional
from .models import (
    ProjectCategory, ProjectStatus, ProcessType, ProcessStatus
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


class ProjectWithDetails(Project):
    progress_reports: List[ProgressReport] = []
    traffic_controls: List[TrafficControl] = []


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
