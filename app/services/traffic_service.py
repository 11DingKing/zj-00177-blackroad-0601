from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..repositories import TrafficControlRepository, ProjectRepository
from ..domain.services import TrafficConflictService


class TrafficService:
    def __init__(self, db: Session):
        self.db = db
        self.traffic_repo = TrafficControlRepository(db)
        self.project_repo = ProjectRepository(db)
        self.conflict_service = TrafficConflictService(db)

    def create_traffic_control(
        self, control: schemas.TrafficControlCreate
    ) -> models.TrafficControl:
        project = self.project_repo.get_by_id(control.project_id)
        if not project:
            raise HTTPException(status_code=404, detail="工程不存在")

        conflicts = self.conflict_service.find_conflicts(
            control.closed_location, control.plan_start_date, control.plan_end_date
        )
        if conflicts:
            msg = self.conflict_service.format_conflict_message(
                control.closed_location, conflicts
            )
            raise HTTPException(status_code=400, detail=msg)

        db_control = self.traffic_repo.create(control)
        self.db.commit()
        self.db.refresh(db_control)
        return db_control

    def get_traffic_controls(
        self,
        project_id: Optional[int] = None,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.TrafficControl]:
        return self.traffic_repo.list(
            project_id=project_id, is_active=is_active, skip=skip, limit=limit
        )

    def update_traffic_control(
        self, control_id: int, control_update: schemas.TrafficControlUpdate
    ) -> Optional[models.TrafficControl]:
        db_control = self.traffic_repo.get_by_id(control_id)
        if not db_control:
            return None

        update_data = control_update.model_dump(exclude_unset=True)

        new_location = update_data.get("closed_location", db_control.closed_location)
        new_start = update_data.get("plan_start_date", db_control.plan_start_date)
        new_end = update_data.get("plan_end_date", db_control.plan_end_date)

        if "closed_location" in update_data or "plan_start_date" in update_data or "plan_end_date" in update_data:
            conflicts = self.conflict_service.find_conflicts(
                new_location, new_start, new_end, exclude_id=control_id
            )
            if conflicts:
                msg = self.conflict_service.format_conflict_message(
                    new_location, conflicts
                )
                raise HTTPException(status_code=400, detail=msg)

        updated = self.traffic_repo.update(control_id, update_data)
        self.db.commit()
        if updated:
            self.db.refresh(updated)
        return updated

    def delete_traffic_control(self, control_id: int) -> bool:
        success = self.traffic_repo.delete(control_id)
        if success:
            self.db.commit()
        return success
