import re
from datetime import date
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from ...models import TrafficControl
from ...repositories import TrafficControlRepository


class TrafficConflictService:
    def __init__(self, db: Session):
        self.db = db
        self.traffic_repo = TrafficControlRepository(db)

    @staticmethod
    def _parse_stake_value(s: str) -> Optional[float]:
        s = s.strip()
        m = re.match(r'^[Kk]?(\d+)\+(\d+(?:\.\d+)?)$', s)
        if m:
            return int(m.group(1)) * 1000 + float(m.group(2))
        m2 = re.match(r'^[Kk]?(\d+(?:\.\d+)?)$', s)
        if m2:
            return float(m2.group(1))
        return None

    @staticmethod
    def _parse_stake_range(location: str) -> Optional[Tuple[str, Optional[float], Optional[float]]]:
        patterns = [
            r'^(.+?)\s*([Kk]?\d+\+\d+(?:\.\d+)?)\s*[~～\-—]\s*([Kk]?\d+\+\d+(?:\.\d+)?)\s*$',
            r'^(.+?)\s*([Kk]?\d+(?:\.\d+)?)\s*[~～\-—]\s*([Kk]?\d+(?:\.\d+)?)\s*$',
        ]
        for pat in patterns:
            m = re.match(pat, location)
            if m:
                road = m.group(1).strip()
                start = TrafficConflictService._parse_stake_value(m.group(2))
                end = TrafficConflictService._parse_stake_value(m.group(3))
                if start is not None and end is not None:
                    if start > end:
                        start, end = end, start
                    return (road, start, end)
        return None

    @staticmethod
    def _parse_berth(location: str) -> Optional[Tuple[str, List[int]]]:
        m = re.match(r'^(.+?泊位)(\d+)\s*#?\s*[~～\-—]\s*(\d+)\s*#?\s*$', location)
        if m:
            dock = m.group(1).strip()
            n1 = int(m.group(2))
            n2 = int(m.group(3))
            start_n, end_n = min(n1, n2), max(n1, n2)
            return (dock, list(range(start_n, end_n + 1)))

        m = re.match(r'^(.+?)(\d+)\s*#?\s*[~～\-—]\s*(\d+)\s*#?\s*泊位\s*$', location)
        if m:
            dock = m.group(1).strip()
            n1 = int(m.group(2))
            n2 = int(m.group(3))
            start_n, end_n = min(n1, n2), max(n1, n2)
            return (dock, list(range(start_n, end_n + 1)))

        m = re.match(r'^(.+?泊位)(\d+)\s*#?\s*$', location)
        if m:
            dock = m.group(1).strip()
            num = int(m.group(2))
            return (dock, [num])

        m = re.match(r'^(.+?)(\d+)\s*#?\s*泊位\s*$', location)
        if m:
            dock = m.group(1).strip()
            num = int(m.group(2))
            return (dock, [num])

        return None

    @staticmethod
    def locations_conflict(loc_a: str, loc_b: str) -> bool:
        if loc_a == loc_b:
            return True

        stake_a = TrafficConflictService._parse_stake_range(loc_a)
        stake_b = TrafficConflictService._parse_stake_range(loc_b)
        if stake_a and stake_b:
            road_a, sa_start, sa_end = stake_a
            road_b, sb_start, sb_end = stake_b
            if road_a == road_b and sa_start is not None and sb_start is not None:
                if sa_start <= sb_end and sb_start <= sa_end:
                    return True
                if abs(sa_end - sb_start) <= 50 or abs(sb_end - sa_start) <= 50:
                    return True

        berth_a = TrafficConflictService._parse_berth(loc_a)
        berth_b = TrafficConflictService._parse_berth(loc_b)
        if berth_a and berth_b:
            dock_a, nums_a = berth_a
            dock_b, nums_b = berth_b
            if dock_a == dock_b:
                for na in nums_a:
                    for nb in nums_b:
                        if abs(na - nb) <= 1:
                            return True

        a_in_b = (loc_a in loc_b) or (loc_b in loc_a)
        if a_in_b:
            return True

        return False

    @staticmethod
    def conflict_type(loc_a: str, loc_b: str) -> str:
        if loc_a == loc_b:
            return "同一路段/泊位"
        stake_a = TrafficConflictService._parse_stake_range(loc_a)
        stake_b = TrafficConflictService._parse_stake_range(loc_b)
        if stake_a and stake_b:
            road_a, sa_start, sa_end = stake_a
            road_b, sb_start, sb_end = stake_b
            if road_a == road_b and sa_start is not None and sb_start is not None:
                if sa_start <= sb_end and sb_start <= sa_end:
                    return "路段桩号重叠"
                if abs(sa_end - sb_start) <= 50 or abs(sb_end - sa_start) <= 50:
                    return "相邻路段（间距≤50米）"
        berth_a = TrafficConflictService._parse_berth(loc_a)
        berth_b = TrafficConflictService._parse_berth(loc_b)
        if berth_a and berth_b:
            dock_a, nums_a = berth_a
            dock_b, nums_b = berth_b
            if dock_a == dock_b:
                for na in nums_a:
                    for nb in nums_b:
                        if na == nb:
                            return "同一泊位"
                        if abs(na - nb) == 1:
                            return f"相邻泊位（{na}#与{nb}#）"
        if (loc_a in loc_b) or (loc_b in loc_a):
            return "包含关系"
        return "位置冲突"

    def find_conflicts(
        self,
        closed_location: str,
        plan_start_date: date,
        plan_end_date: date,
        exclude_id: Optional[int] = None,
    ) -> List[TrafficControl]:
        candidates = self.traffic_repo.list_active_in_range(
            plan_start_date, plan_end_date, exclude_id
        )
        conflicts = []
        for c in candidates:
            if TrafficConflictService.locations_conflict(closed_location, c.closed_location):
                conflicts.append(c)
        return conflicts

    def format_conflict_message(
        self, closed_location: str, conflicts: List[TrafficControl]
    ) -> str:
        conflict_info = "; ".join([
            f"ID:{c.id}[{TrafficConflictService.conflict_type(closed_location, c.closed_location)}]{c.closed_location}({c.plan_start_date}至{c.plan_end_date})"
            for c in conflicts
        ])
        return f"封闭计划存在冲突：{conflict_info}，请调整封闭时段或路段。"
