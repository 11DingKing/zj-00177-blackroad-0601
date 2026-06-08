from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List, Optional
from datetime import date

from .. import models, schemas


class TrafficControlRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, control: schemas.TrafficControlCreate) -> models.TrafficControl:
        db_control = models.TrafficControl(
            project_id=control.project_id,
            control_type=control.control_type,
            closed_location=control.closed_location,
            plan_start_date=control.plan_start_date,
            plan_end_date=control.plan_end_date,
            detour_arrangement=control.detour_arrangement,
            is_active=control.is_active,
            remark=control.remark,
        )
        self.db.add(db_control)
        self.db.flush()
        return db_control

    def get_by_id(self, control_id: int) -> Optional[models.TrafficControl]:
        return self.db.query(models.TrafficControl).filter(
            models.TrafficControl.id == control_id
        ).first()

    def list(
        self,
        project_id: Optional[int] = None,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.TrafficControl]:
        query = self.db.query(models.TrafficControl)
        if project_id:
            query = query.filter(models.TrafficControl.project_id == project_id)
        if is_active is not None:
            query = query.filter(models.TrafficControl.is_active == is_active)
        return query.order_by(models.TrafficControl.plan_start_date.desc()).offset(skip).limit(limit).all()

    def update(
        self, control_id: int, update_data: dict
    ) -> Optional[models.TrafficControl]:
        db_control = self.get_by_id(control_id)
        if not db_control:
            return None
        for key, value in update_data.items():
            setattr(db_control, key, value)
        self.db.flush()
        return db_control

    def delete(self, control_id: int) -> bool:
        db_control = self.get_by_id(control_id)
        if not db_control:
            return False
        self.db.delete(db_control)
        self.db.flush()
        return True

    def list_active_in_range(
        self,
        plan_start_date: date,
        plan_end_date: date,
        exclude_id: Optional[int] = None,
    ) -> List[models.TrafficControl]:
        query = self.db.query(models.TrafficControl).filter(
            and_(
                models.TrafficControl.is_active == True,
                models.TrafficControl.plan_start_date <= plan_end_date,
                models.TrafficControl.plan_end_date >= plan_start_date,
            )
        )
        if exclude_id:
            query = query.filter(models.TrafficControl.id != exclude_id)
        return query.all()
