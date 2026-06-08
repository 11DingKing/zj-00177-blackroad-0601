from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Tuple

from .. import models, schemas
from ..models import ProjectCategory, ProjectStatus


class ProjectRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, project_data: schemas.ProjectCreate) -> models.Project:
        db_project = models.Project(
            name=project_data.name,
            category=project_data.category,
            location=project_data.location,
            start_stake=project_data.start_stake,
            end_stake=project_data.end_stake,
            construction_unit=project_data.construction_unit,
            plan_start_date=project_data.plan_start_date,
            plan_end_date=project_data.plan_end_date,
            actual_start_date=project_data.actual_start_date,
            actual_end_date=project_data.actual_end_date,
            estimated_investment=project_data.estimated_investment,
            used_investment=project_data.used_investment,
            status=project_data.status,
            description=project_data.description,
        )
        self.db.add(db_project)
        self.db.flush()
        return db_project

    def get_by_id(self, project_id: int) -> Optional[models.Project]:
        return self.db.query(models.Project).filter(models.Project.id == project_id).first()

    def list(
        self,
        category: Optional[ProjectCategory] = None,
        status: Optional[ProjectStatus] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.Project]:
        query = self.db.query(models.Project)
        if category:
            query = query.filter(models.Project.category == category)
        if status:
            query = query.filter(models.Project.status == status)
        return query.order_by(models.Project.id.desc()).offset(skip).limit(limit).all()

    def list_all(self) -> List[models.Project]:
        return self.db.query(models.Project).all()

    def update(
        self, project_id: int, update_data: dict
    ) -> Optional[models.Project]:
        db_project = self.get_by_id(project_id)
        if not db_project:
            return None
        for key, value in update_data.items():
            setattr(db_project, key, value)
        self.db.flush()
        return db_project

    def delete(self, project_id: int) -> bool:
        db_project = self.get_by_id(project_id)
        if not db_project:
            return False
        self.db.delete(db_project)
        self.db.flush()
        return True

    def count_by_category(self) -> dict:
        result = {}
        for cat in ProjectCategory:
            count = self.db.query(func.count(models.Project.id)).filter(
                models.Project.category == cat
            ).scalar()
            result[cat.value] = count
        return result

    def count_total(self) -> int:
        return self.db.query(func.count(models.Project.id)).scalar() or 0

    def count_by_status(self, status: ProjectStatus) -> int:
        return self.db.query(func.count(models.Project.id)).filter(
            models.Project.status == status
        ).scalar() or 0

    def list_by_statuses(self, statuses: List[ProjectStatus]) -> List[models.Project]:
        return self.db.query(models.Project).filter(
            models.Project.status.in_(statuses)
        ).all()
