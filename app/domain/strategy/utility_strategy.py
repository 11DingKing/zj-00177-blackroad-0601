from datetime import date
from typing import List
import re

from ...models import ProcessType, ProjectCategory
from ... import schemas
from .base import ProjectStrategy


class UtilityUndergroundStrategy(ProjectStrategy):
    category = ProjectCategory.UTILITY_UNDERGROUND

    def generate_default_process_nodes(
        self, plan_start_date: date, plan_end_date: date
    ) -> List[schemas.ProcessNodeCreate]:
        distribution = [
            (ProcessType.SUBGRADE, 0.35),
            (ProcessType.PAVING, 0.25),
            (ProcessType.ACCESSORIES, 0.25),
            (ProcessType.FINAL_ACCEPTANCE, 0.15),
        ]
        return self._distribute_days(plan_start_date, plan_end_date, distribution)

    def get_location_type(self) -> str:
        return "stake"

    def validate_location(self, location: str) -> bool:
        if not location:
            return False
        if "管线" in location or "管廊" in location or "电力" in location or "通信" in location:
            return True
        stake_patterns = [
            r'[Kk]\d+\+\d+',
            r'[Kk]?\d+(?:\.\d+)?\s*[~～\-—]\s*[Kk]?\d+(?:\.\d+)?',
        ]
        for pat in stake_patterns:
            if re.search(pat, location):
                return True
        if "路" in location or "道" in location or "街" in location:
            return True
        return False
