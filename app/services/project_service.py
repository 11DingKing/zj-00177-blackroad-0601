from datetime import date
from typing import List, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..models import ProjectCategory, ProjectStatus
from ..repositories import ProjectRepository, ProcessNodeRepository
from ..domain.services import ProcessStateService, InvestmentService
from ..domain.strategy import get_strategy


class ProjectService:
    def __init__(self, db: Session):
        self.db = db
        self.project_repo = ProjectRepository(db)
        self.node_repo = ProcessNodeRepository(db)
        self.process_service = ProcessStateService(db)
        self.investment_service = InvestmentService(db)

    def generate_default_process_nodes(
        self, plan_start_date: date, plan_end_date: date
    ) -> List[schemas.ProcessNodeCreate]:
        from ..models import ProcessType, ProcessStatus
        from datetime import timedelta

        total_days = (plan_end_date - plan_start_date).days
        if total_days <= 0:
            total_days = 1

        durations = {
            ProcessType.SUBGRADE: 0.3,
            ProcessType.PAVING: 0.35,
            ProcessType.ACCESSORIES: 0.2,
            ProcessType.FINAL_ACCEPTANCE: 0.15,
        }

        nodes = []
        current_date = plan_start_date
        order = 1
        for proc_type, ratio in durations.items():
            days = max(1, int(total_days * ratio))
            node_end = current_date + timedelta(days=days - 1)
            if proc_type == ProcessType.FINAL_ACCEPTANCE:
                node_end = plan_end_date

            nodes.append(schemas.ProcessNodeCreate(
                process_type=proc_type,
                order_index=order,
                plan_start_date=current_date,
                plan_end_date=node_end,
                status=ProcessStatus.PENDING,
            ))
            current_date = node_end + timedelta(days=1)
            order += 1

        return nodes

    def create_project(self, project: schemas.ProjectCreate) -> models.Project:
        self.investment_service.validate_investment(
            project.estimated_investment, project.used_investment
        )

        db_project = self.project_repo.create(project)

        if project.process_nodes:
            self.node_repo.create_for_project(db_project.id, project.process_nodes)

        self.db.commit()
        self.db.refresh(db_project)
        return db_project

    def get_project(self, project_id: int) -> Optional[models.Project]:
        project = self.project_repo.get_by_id(project_id)
        if project:
            self.process_service.recalculate_all_statuses(project_id)
            self.db.commit()
            self.db.refresh(project)
        return project

    def get_projects(
        self,
        category: Optional[ProjectCategory] = None,
        status: Optional[ProjectStatus] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[models.Project]:
        self.process_service.recalculate_all_projects_statuses()
        self.db.commit()
        return self.project_repo.list(category=category, status=status, skip=skip, limit=limit)

    def update_project(
        self, project_id: int, project_update: schemas.ProjectUpdate
    ) -> Optional[models.Project]:
        db_project = self.project_repo.get_by_id(project_id)
        if not db_project:
            return None

        update_data = project_update.model_dump(exclude_unset=True)

        new_estimated = update_data.get("estimated_investment", db_project.estimated_investment)
        new_used = update_data.get("used_investment", db_project.used_investment)

        self.investment_service.validate_investment(new_estimated, new_used)

        updated = self.project_repo.update(project_id, update_data)
        self.db.commit()
        if updated:
            self.db.refresh(updated)
        return updated

    def delete_project(self, project_id: int) -> bool:
        db_project = self.get_project(project_id)
        if not db_project:
            return False
        self.project_repo.delete(project_id)
        self.db.commit()
        return True

    def get_process_nodes(self, project_id: int) -> Optional[List[models.ProcessNode]]:
        project = self.project_repo.get_by_id(project_id)
        if not project:
            return None
        return self.node_repo.list_by_project(project_id)

    def update_process_node(
        self, node_id: int, node_update: schemas.ProcessNodeUpdate
    ) -> Optional[models.ProcessNode]:
        update_data = node_update.model_dump(exclude_unset=True)
        db_node, delay_delta = self.process_service.apply_node_update(node_id, update_data)

        if not db_node:
            return None

        if delay_delta != 0:
            self.process_service.shift_subsequent_nodes(
                db_node.project_id, db_node.order_index, delay_delta
            )

        self.process_service.update_project_status_after_node_change(
            db_node.project_id, db_node.actual_start_date
        )

        self.db.commit()
        self.db.refresh(db_node)
        return db_node
