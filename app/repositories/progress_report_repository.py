from sqlalchemy.orm import Session
from typing import List, Optional

from .. import models, schemas


class ProgressReportRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, report: schemas.ProgressReportCreate) -> models.ProgressReport:
        db_report = models.ProgressReport(
            project_id=report.project_id,
            report_date=report.report_date,
            mileage_or_location=report.mileage_or_location,
            image_progress=report.image_progress,
            used_investment=report.used_investment,
            description=report.description,
        )
        self.db.add(db_report)
        self.db.flush()
        return db_report

    def list(
        self,
        project_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.ProgressReport]:
        query = self.db.query(models.ProgressReport)
        if project_id:
            query = query.filter(models.ProgressReport.project_id == project_id)
        return query.order_by(models.ProgressReport.report_date.desc()).offset(skip).limit(limit).all()
