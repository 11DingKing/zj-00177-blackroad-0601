from datetime import date
from typing import List
import re

from ...models import ProcessType, ProjectCategory
from ... import schemas
from .base import ProjectStrategy


class DockRenovationStrategy(ProjectStrategy):
    category = ProjectCategory.DOCK_RENOVATION

    def generate_default_process_nodes(
        self, plan_start_date: date, plan_end_date: date
    ) -> List[schemas.ProcessNodeCreate]:
        distribution = [
            (ProcessType.SUBGRADE, 0.25),
            (ProcessType.PAVING, 0.3),
            (ProcessType.ACCESSORIES, 0.3),
            (ProcessType.FINAL_ACCEPTANCE, 0.15),
        ]
        return self._distribute_days(plan_start_date, plan_end_date, distribution)

    def get_location_type(self) -> str:
        return "berth"

    def validate_location(self, location: str) -> bool:
        if not location:
            return False
        if "泊位" in location or "码头" in location or "趸船" in location or "栈桥" in location:
            return True
        berth_pattern = r'\d+\s*#?\s*(泊位)?'
        if re.search(berth_pattern, location):
            return True
        return False
