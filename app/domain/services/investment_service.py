from datetime import date, timedelta
from typing import Optional, Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ...models import ProcessStatus
from ...repositories import ProjectRepository, ProcessNodeRepository, BaselineLogRepository


class InvestmentService:
    def __init__(self, db: Session):
        self.db = db
        self.project_repo = ProjectRepository(db)
        self.node_repo = ProcessNodeRepository(db)
        self.baseline_repo = BaselineLogRepository(db)

    def validate_investment(
        self, estimated: float, used: float, context: str = ""
    ) -> None:
        if used > estimated:
            excess = used - estimated
            raise HTTPException(
                status_code=400,
                detail=f"已用投资({used:.2f}万元)超过概算投资({estimated:.2f}万元)，超出{excess:.2f}万元，请先办理调概手续。{context}"
            )

    def validate_progress_report_investment(
        self, project_id: int, additional_investment: float
    ) -> None:
        project = self.project_repo.get_by_id(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="工程不存在")

        total_used = project.used_investment + additional_investment
        if total_used > project.estimated_investment:
            excess = total_used - project.estimated_investment
            raise HTTPException(
                status_code=400,
                detail=f"已用投资将超概算！超出 {excess:.2f} 万元，请先办理调概手续。"
            )

    def apply_progress_investment(
        self, project_id: int, additional_investment: float, report_date: date
    ) -> None:
        from ...models import ProjectStatus

        project = self.project_repo.get_by_id(project_id)
        if not project:
            return

        project.used_investment = project.used_investment + additional_investment
        if not project.actual_start_date:
            project.actual_start_date = report_date
        if project.status == ProjectStatus.NOT_STARTED:
            project.status = ProjectStatus.IN_PROGRESS
        self.db.flush()

    def apply_change_and_adjust_baseline(
        self,
        project_id: int,
        change_request_id: int,
        investment_delta: float,
        schedule_delta_days: int,
        change_no: str,
        change_title: str,
        operator: Optional[str],
    ) -> None:
        project = self.project_repo.get_by_id(project_id)
        if not project:
            return

        old_investment = project.estimated_investment
        old_plan_end = project.plan_end_date

        new_investment = old_investment + investment_delta
        if new_investment < 0:
            new_investment = 0
        project.estimated_investment = new_investment

        if schedule_delta_days != 0:
            project.plan_end_date = project.plan_end_date + timedelta(days=schedule_delta_days)
            nodes = self.node_repo.list_by_project(project_id)
            for node in nodes:
                if node.status in (ProcessStatus.PENDING, ProcessStatus.DELAYED):
                    node.plan_start_date = node.plan_start_date + timedelta(days=schedule_delta_days)
                    node.plan_end_date = node.plan_end_date + timedelta(days=schedule_delta_days)

        self.baseline_repo.create(
            project_id=project_id,
            change_request_id=change_request_id,
            old_estimated_investment=old_investment,
            new_estimated_investment=project.estimated_investment,
            old_plan_end_date=old_plan_end,
            new_plan_end_date=project.plan_end_date,
            adjustment_reason=f"变更签证[{change_no}]：{change_title}",
            effective_date=date.today(),
            operator=operator,
        )
        self.db.flush()

    def get_project_original_baseline(
        self, project_id: int
    ) -> Tuple[float, Optional[date]]:
        first_log = self.baseline_repo.get_first_by_project(project_id)
        project = self.project_repo.get_by_id(project_id)
        if not project:
            return 0.0, None

        if first_log:
            return first_log.old_estimated_investment, first_log.old_plan_end_date

        return project.estimated_investment, project.plan_end_date
