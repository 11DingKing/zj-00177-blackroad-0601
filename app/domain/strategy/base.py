from abc import ABC, abstractmethod
from datetime import date, timedelta
from typing import List, Tuple, Optional

from ...models import ProcessType, ProcessStatus, ProjectCategory
from ... import schemas


class ProjectStrategy(ABC):
    category: ProjectCategory

    @abstractmethod
    def generate_default_process_nodes(
        self, plan_start_date: date, plan_end_date: date
    ) -> List[schemas.ProcessNodeCreate]:
        pass

    @abstractmethod
    def get_location_type(self) -> str:
        pass

    @abstractmethod
    def validate_location(self, location: str) -> bool:
        pass

    @staticmethod
    def _distribute_days(
        plan_start_date: date,
        plan_end_date: date,
        distribution: List[Tuple[ProcessType, float]],
    ) -> List[schemas.ProcessNodeCreate]:
        total_days = (plan_end_date - plan_start_date).days
        if total_days <= 0:
            total_days = 1

        nodes = []
        current_date = plan_start_date
        order = 1
        for i, (proc_type, ratio) in enumerate(distribution):
            days = max(1, int(total_days * ratio))
            node_end = current_date + timedelta(days=days - 1)
            if i == len(distribution) - 1:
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
