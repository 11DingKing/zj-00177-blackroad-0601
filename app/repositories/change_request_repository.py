from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from typing import List, Optional
from datetime import date

from .. import models, schemas
from ..models import ChangeStatus, ApprovalLevel


class ChangeRequestRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, change: schemas.ChangeRequestCreate, change_no: str, required_level: ApprovalLevel) -> models.ChangeRequest:
        db_change = models.ChangeRequest(
            project_id=change.project_id,
            change_no=change_no,
            change_type=change.change_type,
            title=change.title,
            reason=change.reason,
            involved_process_types=change.involved_process_types,
            investment_delta=change.investment_delta,
            schedule_delta_days=change.schedule_delta_days,
            originator=change.originator,
            submit_date=change.submit_date,
            status=ChangeStatus.DRAFT,
            required_approval_level=required_level,
            remark=change.remark,
        )
        self.db.add(db_change)
        self.db.flush()
        return db_change

    def get_by_id(self, change_id: int) -> Optional[models.ChangeRequest]:
        return self.db.query(models.ChangeRequest).filter(models.ChangeRequest.id == change_id).first()

    def list(
        self,
        project_id: Optional[int] = None,
        status: Optional[ChangeStatus] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.ChangeRequest]:
        query = self.db.query(models.ChangeRequest)
        if project_id:
            query = query.filter(models.ChangeRequest.project_id == project_id)
        if status:
            query = query.filter(models.ChangeRequest.status == status)
        return query.order_by(models.ChangeRequest.created_at.desc()).offset(skip).limit(limit).all()

    def list_by_project(self, project_id: int) -> List[models.ChangeRequest]:
        return self.db.query(models.ChangeRequest).filter(
            models.ChangeRequest.project_id == project_id
        ).all()

    def list_approved(self) -> List[models.ChangeRequest]:
        return self.db.query(models.ChangeRequest).filter(
            models.ChangeRequest.status == ChangeStatus.APPROVED
        ).all()

    def count_total(self) -> int:
        return self.db.query(func.count(models.ChangeRequest.id)).scalar() or 0

    def get_last_by_prefix(self, prefix: str) -> Optional[models.ChangeRequest]:
        return self.db.query(models.ChangeRequest).filter(
            models.ChangeRequest.change_no.like(f"{prefix}%")
        ).order_by(models.ChangeRequest.change_no.desc()).first()

    def add_approval(
        self,
        change_request_id: int,
        approval_level: ApprovalLevel,
        approver: str,
        approval_date: date,
        decision: bool,
        comment: Optional[str],
    ) -> models.ChangeApproval:
        db_approval = models.ChangeApproval(
            change_request_id=change_request_id,
            approval_level=approval_level,
            approver=approver,
            approval_date=approval_date,
            decision=decision,
            comment=comment,
        )
        self.db.add(db_approval)
        self.db.flush()
        return db_approval

    def find_existing_approval(
        self, change_request_id: int, approval_level: ApprovalLevel
    ) -> Optional[models.ChangeApproval]:
        return self.db.query(models.ChangeApproval).filter(
            and_(
                models.ChangeApproval.change_request_id == change_request_id,
                models.ChangeApproval.approval_level == approval_level,
            )
        ).first()
