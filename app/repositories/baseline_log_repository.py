from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date

from .. import models


class BaselineLogRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        project_id: int,
        change_request_id: Optional[int],
        old_estimated_investment: float,
        new_estimated_investment: float,
        old_plan_end_date: Optional[date],
        new_plan_end_date: Optional[date],
        adjustment_reason: str,
        effective_date: date,
        operator: Optional[str],
    ) -> models.InvestmentBaselineLog:
        baseline_log = models.InvestmentBaselineLog(
            project_id=project_id,
            change_request_id=change_request_id,
            old_estimated_investment=old_estimated_investment,
            new_estimated_investment=new_estimated_investment,
            old_plan_end_date=old_plan_end_date,
            new_plan_end_date=new_plan_end_date,
            adjustment_reason=adjustment_reason,
            effective_date=effective_date,
            operator=operator,
        )
        self.db.add(baseline_log)
        self.db.flush()
        return baseline_log

    def list(
        self,
        project_id: Optional[int] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.InvestmentBaselineLog]:
        query = self.db.query(models.InvestmentBaselineLog)
        if project_id:
            query = query.filter(models.InvestmentBaselineLog.project_id == project_id)
        return query.order_by(models.InvestmentBaselineLog.created_at.desc()).offset(skip).limit(limit).all()

    def get_first_by_project(self, project_id: int) -> Optional[models.InvestmentBaselineLog]:
        return self.db.query(models.InvestmentBaselineLog).filter(
            models.InvestmentBaselineLog.project_id == project_id
        ).order_by(models.InvestmentBaselineLog.created_at.asc()).first()
