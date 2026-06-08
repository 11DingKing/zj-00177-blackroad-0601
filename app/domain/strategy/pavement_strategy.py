from datetime import date
from typing import List
import re

from ...models import ProcessType, ProjectCategory
from ... import schemas
from .base import ProjectStrategy


class PavementBlackeningStrategy(ProjectStrategy):
    category = ProjectCategory.PAVEMENT_BLACKENING

    def generate_default_process_nodes(
        self, plan_start_date: date, plan_end_date: date
    ) -> List[schemas.ProcessNodeCreate]:
        distribution = [
            (ProcessType.SUBGRADE, 0.3),
            (ProcessType.PAVING, 0.35),
            (ProcessType.ACCESSORIES, 0.2),
            (ProcessType.FINAL_ACCEPTANCE, 0.15),
        ]
        return self._distribute_days(plan_start_date, plan_end_date, distribution)

    def get_location_type(self) -> str:
        return "stake"

    def validate_location(self, location: str) -> bool:
        if not location:
            return False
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
