from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List, Optional

from .. import models, schemas


class ProcessNodeRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_for_project(
        self, project_id: int, nodes: List[schemas.ProcessNodeCreate]
    ) -> List[models.ProcessNode]:
        created = []
        for node in nodes:
            db_node = models.ProcessNode(
                project_id=project_id,
                process_type=node.process_type,
                order_index=node.order_index,
                plan_start_date=node.plan_start_date,
                plan_end_date=node.plan_end_date,
                actual_start_date=node.actual_start_date,
                actual_end_date=node.actual_end_date,
                status=node.status,
                is_delayed=node.is_delayed,
                delay_days=node.delay_days,
                remark=node.remark,
            )
            self.db.add(db_node)
            created.append(db_node)
        self.db.flush()
        return created

    def get_by_id(self, node_id: int) -> Optional[models.ProcessNode]:
        return self.db.query(models.ProcessNode).filter(
            models.ProcessNode.id == node_id
        ).first()

    def list_by_project(self, project_id: int) -> List[models.ProcessNode]:
        return self.db.query(models.ProcessNode).filter(
            models.ProcessNode.project_id == project_id
        ).order_by(models.ProcessNode.order_index).all()

    def update(
        self, node_id: int, update_data: dict
    ) -> Optional[models.ProcessNode]:
        db_node = self.get_by_id(node_id)
        if not db_node:
            return None
        for key, value in update_data.items():
            setattr(db_node, key, value)
        self.db.flush()
        return db_node

    def list_subsequent(
        self, project_id: int, from_order_index: int
    ) -> List[models.ProcessNode]:
        return self.db.query(models.ProcessNode).filter(
            and_(
                models.ProcessNode.project_id == project_id,
                models.ProcessNode.order_index > from_order_index,
            )
        ).order_by(models.ProcessNode.order_index).all()
