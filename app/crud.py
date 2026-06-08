from sqlalchemy.orm import Session
from datetime import date
from typing import List, Optional

from . import models, schemas
from .models import (
    ProjectCategory, ProjectStatus, ChangeStatus,
)
from .services import (
    ProjectService, ProgressService, TrafficService,
    ChangeService, StatisticsService,
)


def create_project(db: Session, project: schemas.ProjectCreate) -> models.Project:
    service = ProjectService(db)
    return service.create_project(project)


def get_project(db: Session, project_id: int) -> Optional[models.Project]:
    service = ProjectService(db)
    return service.get_project(project_id)


def get_projects(
    db: Session,
    category: Optional[ProjectCategory] = None,
    status: Optional[ProjectStatus] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[models.Project]:
    service = ProjectService(db)
    return service.get_projects(category=category, status=status, skip=skip, limit=limit)


def update_project(
    db: Session, project_id: int, project_update: schemas.ProjectUpdate
) -> Optional[models.Project]:
    service = ProjectService(db)
    return service.update_project(project_id, project_update)


def delete_project(db: Session, project_id: int) -> bool:
    service = ProjectService(db)
    return service.delete_project(project_id)


def generate_default_process_nodes(
    plan_start_date: date, plan_end_date: date
) -> List[schemas.ProcessNodeCreate]:
    from .services import ProjectService
    from sqlalchemy.orm import Session
    from .database import SessionLocal
    db = SessionLocal()
    try:
        service = ProjectService(db)
        return service.generate_default_process_nodes(plan_start_date, plan_end_date)
    finally:
        db.close()


def get_process_nodes(db: Session, project_id: int) -> List[models.ProcessNode]:
    service = ProjectService(db)
    result = service.get_process_nodes(project_id)
    return result if result is not None else []


def update_process_node(
    db: Session, node_id: int, node_update: schemas.ProcessNodeUpdate
) -> Optional[models.ProcessNode]:
    service = ProjectService(db)
    return service.update_process_node(node_id, node_update)


def create_progress_report(
    db: Session, report: schemas.ProgressReportCreate
) -> models.ProgressReport:
    service = ProgressService(db)
    return service.create_progress_report(report)


def get_progress_reports(
    db: Session, project_id: Optional[int] = None, skip: int = 0, limit: int = 100
) -> List[models.ProgressReport]:
    service = ProgressService(db)
    return service.get_progress_reports(project_id=project_id, skip=skip, limit=limit)


def create_traffic_control(
    db: Session, control: schemas.TrafficControlCreate
) -> models.TrafficControl:
    service = TrafficService(db)
    return service.create_traffic_control(control)


def update_traffic_control(
    db: Session, control_id: int, control_update: schemas.TrafficControlUpdate
) -> Optional[models.TrafficControl]:
    service = TrafficService(db)
    return service.update_traffic_control(control_id, control_update)


def get_traffic_controls(
    db: Session,
    project_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[models.TrafficControl]:
    service = TrafficService(db)
    return service.get_traffic_controls(
        project_id=project_id, is_active=is_active, skip=skip, limit=limit
    )


def delete_traffic_control(db: Session, control_id: int) -> bool:
    service = TrafficService(db)
    return service.delete_traffic_control(control_id)


def get_statistics(db: Session) -> dict:
    service = StatisticsService(db)
    return service.get_statistics()


def create_change_request(
    db: Session, change: schemas.ChangeRequestCreate
) -> models.ChangeRequest:
    service = ChangeService(db)
    return service.create_change_request(change)


def get_change_request(db: Session, change_id: int) -> Optional[models.ChangeRequest]:
    service = ChangeService(db)
    return service.get_change_request(change_id)


def get_change_requests(
    db: Session, project_id: Optional[int] = None, status: Optional[ChangeStatus] = None,
    skip: int = 0, limit: int = 100,
) -> List[models.ChangeRequest]:
    service = ChangeService(db)
    return service.get_change_requests(project_id=project_id, status=status, skip=skip, limit=limit)


def update_change_request(
    db: Session, change_id: int, update: schemas.ChangeRequestUpdate
) -> Optional[models.ChangeRequest]:
    service = ChangeService(db)
    return service.update_change_request(change_id, update)


def submit_change_request(
    db: Session, change_id: int
) -> Optional[models.ChangeRequest]:
    service = ChangeService(db)
    return service.submit_change_request(change_id)


def approve_change_request(
    db: Session, change_id: int, approval: schemas.ChangeRequestApproval
) -> Optional[models.ChangeRequest]:
    service = ChangeService(db)
    return service.approve_change_request(change_id, approval)


def get_baseline_logs(
    db: Session, project_id: Optional[int] = None, skip: int = 0, limit: int = 100,
) -> List[models.InvestmentBaselineLog]:
    service = ChangeService(db)
    return service.get_baseline_logs(project_id=project_id, skip=skip, limit=limit)


def get_project_change_stats(db: Session, project_id: int) -> Optional[schemas.ProjectChangeStats]:
    service = ChangeService(db)
    return service.get_project_change_stats(project_id)


def get_statistics_with_changes(db: Session) -> dict:
    service = StatisticsService(db)
    return service.get_statistics_with_changes()
