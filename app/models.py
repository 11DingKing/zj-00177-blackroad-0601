from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, Text, Boolean, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

from .database import Base


class ProjectCategory(str, enum.Enum):
    PAVEMENT_BLACKENING = "路面黑化"
    DOCK_RENOVATION = "码头改造"
    UTILITY_UNDERGROUND = "管线下地"


class ProjectStatus(str, enum.Enum):
    NOT_STARTED = "未开工"
    IN_PROGRESS = "在建"
    COMPLETED = "已完工"
    DELAYED = "拖期"


class ProcessType(str, enum.Enum):
    SUBGRADE = "路基处理"
    PAVING = "铺装"
    ACCESSORIES = "附属设施"
    FINAL_ACCEPTANCE = "竣工验收"


class ProcessStatus(str, enum.Enum):
    PENDING = "未开始"
    IN_PROGRESS = "进行中"
    COMPLETED = "已完成"
    DELAYED = "拖期"


class ChangeType(str, enum.Enum):
    QUANTITY_ADJUST = "工程量增减"
    MATERIAL_PRICE = "材料价格调整"
    DESIGN_CHANGE = "设计变更"
    CONSTRUCTION_METHOD = "施工方案调整"
    OTHER = "其他"


class ChangeStatus(str, enum.Enum):
    DRAFT = "草稿"
    PENDING = "待审批"
    APPROVING = "审批中"
    APPROVED = "已批准"
    REJECTED = "已驳回"
    CANCELLED = "已撤销"


class ApprovalLevel(str, enum.Enum):
    PROJECT_MANAGER = "项目负责人"
    DEPARTMENT_HEAD = "部门负责人"
    CHIEF_ENGINEER = "总工程师"
    DIRECTOR = "主管领导"


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    category = Column(Enum(ProjectCategory), nullable=False)
    location = Column(String(500), nullable=False)
    start_stake = Column(String(100))
    end_stake = Column(String(100))
    construction_unit = Column(String(200), nullable=False)
    plan_start_date = Column(Date, nullable=False)
    plan_end_date = Column(Date, nullable=False)
    actual_start_date = Column(Date)
    actual_end_date = Column(Date)
    estimated_investment = Column(Float, nullable=False)
    used_investment = Column(Float, default=0.0)
    status = Column(Enum(ProjectStatus), default=ProjectStatus.NOT_STARTED)
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    process_nodes = relationship("ProcessNode", back_populates="project", cascade="all, delete-orphan")
    progress_reports = relationship("ProgressReport", back_populates="project", cascade="all, delete-orphan")
    traffic_controls = relationship("TrafficControl", back_populates="project", cascade="all, delete-orphan")
    change_requests = relationship("ChangeRequest", back_populates="project", cascade="all, delete-orphan")
    baseline_logs = relationship("InvestmentBaselineLog", back_populates="project", cascade="all, delete-orphan")


class ProcessNode(Base):
    __tablename__ = "process_nodes"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    process_type = Column(Enum(ProcessType), nullable=False)
    order_index = Column(Integer, nullable=False)
    plan_start_date = Column(Date, nullable=False)
    plan_end_date = Column(Date, nullable=False)
    actual_start_date = Column(Date)
    actual_end_date = Column(Date)
    status = Column(Enum(ProcessStatus), default=ProcessStatus.PENDING)
    is_delayed = Column(Boolean, default=False)
    delay_days = Column(Integer, default=0)
    remark = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    project = relationship("Project", back_populates="process_nodes")


class ProgressReport(Base):
    __tablename__ = "progress_reports"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    report_date = Column(Date, nullable=False)
    mileage_or_location = Column(String(300), nullable=False)
    image_progress = Column(Float, nullable=False)
    used_investment = Column(Float, nullable=False)
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.now)

    project = relationship("Project", back_populates="progress_reports")


class TrafficControl(Base):
    __tablename__ = "traffic_controls"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    control_type = Column(String(100), nullable=False)
    closed_location = Column(String(500), nullable=False)
    plan_start_date = Column(Date, nullable=False)
    plan_end_date = Column(Date, nullable=False)
    detour_arrangement = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    remark = Column(Text)
    created_at = Column(DateTime, default=datetime.now)

    project = relationship("Project", back_populates="traffic_controls")


class ChangeRequest(Base):
    __tablename__ = "change_requests"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    change_no = Column(String(50), nullable=False, unique=True)
    change_type = Column(Enum(ChangeType), nullable=False)
    title = Column(String(300), nullable=False)
    reason = Column(Text, nullable=False)
    involved_process_types = Column(String(500))
    investment_delta = Column(Float, nullable=False, default=0.0)
    schedule_delta_days = Column(Integer, nullable=False, default=0)
    originator = Column(String(100))
    submit_date = Column(Date, nullable=False)
    status = Column(Enum(ChangeStatus), default=ChangeStatus.DRAFT)
    current_approval_level = Column(Enum(ApprovalLevel))
    required_approval_level = Column(Enum(ApprovalLevel), nullable=False)
    remark = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    project = relationship("Project", back_populates="change_requests")
    approvals = relationship("ChangeApproval", back_populates="change_request", cascade="all, delete-orphan")


class ChangeApproval(Base):
    __tablename__ = "change_approvals"

    id = Column(Integer, primary_key=True, index=True)
    change_request_id = Column(Integer, ForeignKey("change_requests.id"), nullable=False)
    approval_level = Column(Enum(ApprovalLevel), nullable=False)
    approver = Column(String(100), nullable=False)
    approval_date = Column(Date)
    decision = Column(Boolean)
    comment = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    change_request = relationship("ChangeRequest", back_populates="approvals")


class InvestmentBaselineLog(Base):
    __tablename__ = "investment_baseline_logs"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    change_request_id = Column(Integer, ForeignKey("change_requests.id"))
    old_estimated_investment = Column(Float, nullable=False)
    new_estimated_investment = Column(Float, nullable=False)
    old_plan_end_date = Column(Date)
    new_plan_end_date = Column(Date)
    adjustment_reason = Column(Text, nullable=False)
    effective_date = Column(Date, nullable=False)
    operator = Column(String(100))
    created_at = Column(DateTime, default=datetime.now)

    project = relationship("Project", back_populates="baseline_logs")
    change_request = relationship("ChangeRequest")
