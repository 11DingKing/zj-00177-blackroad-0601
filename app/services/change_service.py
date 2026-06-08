from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..models import ChangeStatus
from ..repositories import ChangeRequestRepository
from ..domain.services import ChangeApprovalService, InvestmentService


class ChangeService:
    def __init__(self, db: Session):
        self.db = db
        self.change_repo = ChangeRequestRepository(db)
        self.approval_service = ChangeApprovalService(db)
        self.investment_service = InvestmentService(db)

    def create_change_request(
        self, change: schemas.ChangeRequestCreate
    ) -> models.ChangeRequest:
        self.approval_service.validate_project_exists(change.project_id)

        required_level = ChangeApprovalService.determine_approval_level(change.investment_delta)
        change_no = self.approval_service.generate_change_no(change.project_id, change.submit_date)

        db_change = self.change_repo.create(change, change_no, required_level)
        self.db.commit()
        self.db.refresh(db_change)
        return db_change

    def get_change_request(self, change_id: int) -> Optional[models.ChangeRequest]:
        return self.change_repo.get_by_id(change_id)

    def get_change_requests(
        self,
        project_id: Optional[int] = None,
        status: Optional[ChangeStatus] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.ChangeRequest]:
        return self.change_repo.list(
            project_id=project_id, status=status, skip=skip, limit=limit
        )

    def update_change_request(
        self, change_id: int, update: schemas.ChangeRequestUpdate
    ) -> Optional[models.ChangeRequest]:
        self.approval_service.validate_editable(change_id)

        db_change = self.change_repo.get_by_id(change_id)
        if not db_change:
            return None

        update_data = update.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_change, key, value)

        if "investment_delta" in update_data:
            db_change.required_approval_level = ChangeApprovalService.determine_approval_level(
                db_change.investment_delta
            )

        self.db.commit()
        self.db.refresh(db_change)
        return db_change

    def submit_change_request(self, change_id: int) -> Optional[models.ChangeRequest]:
        self.approval_service.validate_submittable(change_id)
        db_change = self.approval_service.submit_for_approval(change_id)
        if db_change:
            self.db.commit()
            self.db.refresh(db_change)
        return db_change

    def approve_change_request(
        self, change_id: int, approval: schemas.ChangeRequestApproval
    ) -> Optional[models.ChangeRequest]:
        self.approval_service.validate_approvable(change_id)

        db_change = self.change_repo.get_by_id(change_id)
        if not db_change:
            return None

        current_level = db_change.current_approval_level
        if not current_level:
            from ..models import ApprovalLevel
            current_level = ApprovalLevel.PROJECT_MANAGER

        self.approval_service.validate_no_duplicate_approval(change_id, current_level)

        result = self.approval_service.process_approval(change_id, approval)
        if result is None:
            return None

        db_change, is_fully_approved = result

        if is_fully_approved:
            self.investment_service.apply_change_and_adjust_baseline(
                project_id=db_change.project_id,
                change_request_id=db_change.id,
                investment_delta=db_change.investment_delta,
                schedule_delta_days=db_change.schedule_delta_days,
                change_no=db_change.change_no,
                change_title=db_change.title,
                operator=db_change.originator,
            )

        self.db.commit()
        self.db.refresh(db_change)
        return db_change

    def get_project_change_stats(
        self, project_id: int
    ) -> Optional[schemas.ProjectChangeStats]:
        from ..repositories import ProjectRepository

        project_repo = ProjectRepository(self.db)
        project = project_repo.get_by_id(project_id)
        if not project:
            return None

        all_changes = self.change_repo.list_by_project(project_id)
        approved_changes = [c for c in all_changes if c.status == ChangeStatus.APPROVED]

        total_investment_delta = sum(c.investment_delta for c in approved_changes)
        total_schedule_delta = sum(c.schedule_delta_days for c in approved_changes)

        original_investment, original_end = self.investment_service.get_project_original_baseline(
            project_id
        )

        return schemas.ProjectChangeStats(
            project_id=project.id,
            project_name=project.name,
            change_count=len(all_changes),
            approved_change_count=len(approved_changes),
            total_investment_delta=round(total_investment_delta, 2),
            total_schedule_delta_days=total_schedule_delta,
            original_estimated_investment=original_investment,
            current_estimated_investment=project.estimated_investment,
            original_plan_end_date=original_end,
            current_plan_end_date=project.plan_end_date,
        )

    def get_baseline_logs(
        self,
        project_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.InvestmentBaselineLog]:
        from ..repositories import BaselineLogRepository

        baseline_repo = BaselineLogRepository(self.db)
        return baseline_repo.list(project_id=project_id, skip=skip, limit=limit)
