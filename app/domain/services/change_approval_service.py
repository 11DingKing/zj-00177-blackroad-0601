from datetime import date
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ...models import ChangeStatus, ApprovalLevel
from ... import schemas
from ...repositories import ChangeRequestRepository, ProjectRepository


class ChangeApprovalService:
    def __init__(self, db: Session):
        self.db = db
        self.change_repo = ChangeRequestRepository(db)
        self.project_repo = ProjectRepository(db)

    @staticmethod
    def determine_approval_level(investment_delta: float) -> ApprovalLevel:
        abs_delta = abs(investment_delta)
        if abs_delta < 10:
            return ApprovalLevel.PROJECT_MANAGER
        elif abs_delta < 50:
            return ApprovalLevel.DEPARTMENT_HEAD
        elif abs_delta < 200:
            return ApprovalLevel.CHIEF_ENGINEER
        else:
            return ApprovalLevel.DIRECTOR

    @staticmethod
    def get_approval_level_order(level: ApprovalLevel) -> int:
        order = {
            ApprovalLevel.PROJECT_MANAGER: 1,
            ApprovalLevel.DEPARTMENT_HEAD: 2,
            ApprovalLevel.CHIEF_ENGINEER: 3,
            ApprovalLevel.DIRECTOR: 4,
        }
        return order.get(level, 0)

    def generate_change_no(self, project_id: int, submit_date: date) -> str:
        year_month = submit_date.strftime("%Y%m")
        prefix = f"BG{year_month}-{project_id}-"
        last = self.change_repo.get_last_by_prefix(prefix)
        seq = 1
        if last:
            try:
                seq = int(last.change_no.split("-")[-1]) + 1
            except (ValueError, IndexError):
                seq = 1
        return f"{prefix}{seq:03d}"

    def validate_project_exists(self, project_id: int) -> None:
        project = self.project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="工程不存在")

    def validate_editable(self, change_id: int) -> None:
        db_change = self.change_repo.get_by_id(change_id)
        if not db_change:
            raise HTTPException(status_code=404, detail="变更签证不存在")
        if db_change.status not in (ChangeStatus.DRAFT, ChangeStatus.REJECTED):
            raise HTTPException(status_code=400, detail="只有草稿或已驳回状态的变更才能修改")

    def validate_submittable(self, change_id: int) -> None:
        db_change = self.change_repo.get_by_id(change_id)
        if not db_change:
            raise HTTPException(status_code=404, detail="变更签证不存在")
        if db_change.status != ChangeStatus.DRAFT:
            raise HTTPException(status_code=400, detail="只有草稿状态的变更才能提交审批")

    def validate_approvable(self, change_id: int) -> None:
        db_change = self.change_repo.get_by_id(change_id)
        if not db_change:
            raise HTTPException(status_code=404, detail="变更签证不存在")
        if db_change.status not in (ChangeStatus.PENDING, ChangeStatus.APPROVING):
            raise HTTPException(status_code=400, detail="只有待审批或审批中的变更才能审批")

    def validate_no_duplicate_approval(
        self, change_request_id: int, approval_level: ApprovalLevel
    ) -> None:
        existing = self.change_repo.find_existing_approval(change_request_id, approval_level)
        if existing:
            raise HTTPException(status_code=400, detail=f"{approval_level.value}已审批过，不能重复审批")

    def submit_for_approval(self, change_id: int) -> Optional[object]:
        db_change = self.change_repo.get_by_id(change_id)
        if not db_change:
            return None

        db_change.status = ChangeStatus.PENDING
        db_change.current_approval_level = ApprovalLevel.PROJECT_MANAGER
        self.db.flush()
        return db_change

    def process_approval(
        self,
        change_id: int,
        approval: schemas.ChangeRequestApproval,
    ) -> Optional[object]:
        db_change = self.change_repo.get_by_id(change_id)
        if not db_change:
            return None

        current_level = db_change.current_approval_level
        if not current_level:
            current_level = ApprovalLevel.PROJECT_MANAGER

        required_order = ChangeApprovalService.get_approval_level_order(db_change.required_approval_level)
        current_order = ChangeApprovalService.get_approval_level_order(current_level)

        self.change_repo.add_approval(
            change_request_id=change_id,
            approval_level=current_level,
            approver=approval.approver,
            approval_date=date.today(),
            decision=approval.decision,
            comment=approval.comment,
        )

        if not approval.decision:
            db_change.status = ChangeStatus.REJECTED
            self.db.flush()
            return db_change

        is_fully_approved = current_order >= required_order
        next_level = None

        if not is_fully_approved:
            levels = [
                ApprovalLevel.PROJECT_MANAGER,
                ApprovalLevel.DEPARTMENT_HEAD,
                ApprovalLevel.CHIEF_ENGINEER,
                ApprovalLevel.DIRECTOR,
            ]
            for lv in levels:
                if ChangeApprovalService.get_approval_level_order(lv) > current_order:
                    next_level = lv
                    break

        if is_fully_approved:
            db_change.status = ChangeStatus.APPROVED
            db_change.current_approval_level = None
        else:
            db_change.status = ChangeStatus.APPROVING
            db_change.current_approval_level = next_level

        self.db.flush()
        return db_change, is_fully_approved
