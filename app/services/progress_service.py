from typing import List, Optional

from sqlalchemy.orm import Session

from .. import models, schemas
from ..repositories import ProgressReportRepository, ProjectRepository
from ..domain.services import InvestmentService


class ProgressService:
    def __init__(self, db: Session):
        self.db = db
        self.report_repo = ProgressReportRepository(db)
        self.project_repo = ProjectRepository(db)
        self.investment_service = InvestmentService(db)

    def create_progress_report(
        self, report: schemas.ProgressReportCreate
    ) -> models.ProgressReport:
        project = self.project_repo.get_by_id(report.project_id)
        if not project:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="工程不存在")

        self.investment_service.validate_progress_report_investment(
            report.project_id, report.used_investment
        )

        db_report = self.report_repo.create(report)
        self.investment_service.apply_progress_investment(
            report.project_id, report.used_investment, report.report_date
        )

        self.db.commit()
        self.db.refresh(db_report)
        return db_report

    def get_progress_reports(
        self,
        project_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.ProgressReport]:
        return self.report_repo.list(project_id=project_id, skip=skip, limit=limit)
