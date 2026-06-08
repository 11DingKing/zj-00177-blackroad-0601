from typing import Optional

from ...models import ProjectCategory
from .base import ProjectStrategy
from .pavement_strategy import PavementBlackeningStrategy
from .dock_strategy import DockRenovationStrategy
from .utility_strategy import UtilityUndergroundStrategy


_STRATEGY_MAP = {
    ProjectCategory.PAVEMENT_BLACKENING: PavementBlackeningStrategy,
    ProjectCategory.DOCK_RENOVATION: DockRenovationStrategy,
    ProjectCategory.UTILITY_UNDERGROUND: UtilityUndergroundStrategy,
}


def get_strategy(category: ProjectCategory) -> Optional[ProjectStrategy]:
    strategy_cls = _STRATEGY_MAP.get(category)
    if strategy_cls:
        return strategy_cls()
    return None
