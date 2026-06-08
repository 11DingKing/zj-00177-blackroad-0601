from datetime import date, timedelta
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from ...models import ProcessStatus, ProjectStatus
from ...repositories import ProcessNodeRepository, ProjectRepository


class ProcessStateService:
    def __init__(self, db: Session):
        self.db = db
        self.node_repo = ProcessNodeRepository(db)
        self.project_repo = ProjectRepository(db)

    def recalculate_all_statuses(self, project_id: int) -> None:
        today = date.today()
        nodes = self.node_repo.list_by_project(project_id)

        cumulative_delay = 0

        for node in nodes:
            if cumulative_delay > 0 and node.status in (ProcessStatus.PENDING, ProcessStatus.DELAYED):
                node.plan_start_date = node.plan_start_date + timedelta(days=cumulative_delay)
                node.plan_end_date = node.plan_end_date + timedelta(days=cumulative_delay)

            if node.status == ProcessStatus.COMPLETED:
                if node.actual_end_date and node.actual_end_date > node.plan_end_date:
                    new_delay = (node.actual_end_date - node.plan_end_date).days
                    if new_delay > node.delay_days:
                        extra_delay = new_delay - node.delay_days
                        cumulative_delay += extra_delay
                    node.is_delayed = True
                    node.delay_days = new_delay
                else:
                    if node.delay_days > 0:
                        cumulative_delay -= node.delay_days
                    node.is_delayed = False
                    node.delay_days = 0
                continue

            if node.status == ProcessStatus.IN_PROGRESS:
                if today > node.plan_end_date:
                    new_delay = (today - node.plan_end_date).days
                    if new_delay > node.delay_days:
                        extra_delay = new_delay - node.delay_days
                        cumulative_delay += extra_delay
                    node.is_delayed = True
                    node.delay_days = new_delay
                    node.status = ProcessStatus.DELAYED
                else:
                    if node.delay_days > 0:
                        cumulative_delay -= node.delay_days
                    node.is_delayed = False
                    node.delay_days = 0
                continue

            if node.status == ProcessStatus.PENDING:
                if today > node.plan_end_date:
                    new_delay = (today - node.plan_end_date).days
                    if new_delay > node.delay_days:
                        extra_delay = new_delay - node.delay_days
                        cumulative_delay += extra_delay
                    node.is_delayed = True
                    node.delay_days = new_delay
                    node.status = ProcessStatus.DELAYED
                else:
                    if node.delay_days > 0:
                        cumulative_delay -= node.delay_days
                    node.is_delayed = False
                    node.delay_days = 0

            if node.status == ProcessStatus.DELAYED:
                ref_date = node.actual_end_date or today
                if ref_date > node.plan_end_date:
                    new_delay = (ref_date - node.plan_end_date).days
                    if new_delay > node.delay_days:
                        extra_delay = new_delay - node.delay_days
                        cumulative_delay += extra_delay
                    node.is_delayed = True
                    node.delay_days = new_delay
                else:
                    if node.delay_days > 0:
                        cumulative_delay -= node.delay_days
                    node.is_delayed = False
                    node.delay_days = 0
                    if node.actual_end_date:
                        node.status = ProcessStatus.COMPLETED
                    elif node.actual_start_date:
                        node.status = ProcessStatus.IN_PROGRESS
                    else:
                        node.status = ProcessStatus.PENDING

        self._update_project_status_from_nodes(project_id)
        self.db.flush()

    def shift_subsequent_nodes(
        self, project_id: int, from_order_index: int, delay_days: int
    ) -> None:
        if delay_days <= 0:
            return

        nodes = self.node_repo.list_subsequent(project_id, from_order_index)

        for node in nodes:
            if node.status in (ProcessStatus.PENDING, ProcessStatus.DELAYED):
                node.plan_start_date = node.plan_start_date + timedelta(days=delay_days)
                node.plan_end_date = node.plan_end_date + timedelta(days=delay_days)

        self._update_project_end_date(project_id)
        self.db.flush()

    def apply_node_update(
        self, node_id: int, update_data: dict
    ) -> Tuple[Optional[object], int]:
        db_node = self.node_repo.get_by_id(node_id)
        if not db_node:
            return None, 0

        old_delay_days = db_node.delay_days

        for key, value in update_data.items():
            setattr(db_node, key, value)

        if db_node.status == ProcessStatus.IN_PROGRESS and db_node.actual_start_date is None:
            db_node.actual_start_date = date.today()

        if db_node.status == ProcessStatus.COMPLETED and db_node.actual_end_date is None:
            db_node.actual_end_date = date.today()

        today = date.today()
        ref_date = None
        if db_node.status == ProcessStatus.COMPLETED:
            ref_date = db_node.actual_end_date
        elif db_node.status in (ProcessStatus.IN_PROGRESS, ProcessStatus.DELAYED):
            ref_date = today

        current_delay = 0
        if ref_date and ref_date > db_node.plan_end_date:
            current_delay = (ref_date - db_node.plan_end_date).days

        if current_delay > 0:
            db_node.is_delayed = True
            db_node.delay_days = current_delay
            if db_node.status == ProcessStatus.IN_PROGRESS:
                db_node.status = ProcessStatus.DELAYED
        else:
            db_node.is_delayed = False
            db_node.delay_days = 0
            if db_node.status == ProcessStatus.DELAYED:
                if db_node.actual_end_date:
                    db_node.status = ProcessStatus.COMPLETED
                elif db_node.actual_start_date:
                    db_node.status = ProcessStatus.IN_PROGRESS
                else:
                    db_node.status = ProcessStatus.PENDING

        delay_delta = db_node.delay_days - old_delay_days
        return db_node, delay_delta

    def _update_project_status_from_nodes(self, project_id: int) -> None:
        project = self.project_repo.get_by_id(project_id)
        if not project:
            return

        all_nodes = self.node_repo.list_by_project(project_id)
        if not all_nodes:
            return

        any_delayed = any(n.is_delayed for n in all_nodes)
        all_completed = all(n.status == ProcessStatus.COMPLETED for n in all_nodes)
        any_in_progress = any(
            n.status in (ProcessStatus.IN_PROGRESS, ProcessStatus.DELAYED)
            for n in all_nodes
        )

        if all_completed:
            project.status = ProjectStatus.COMPLETED
            if not project.actual_end_date:
                completed_dates = [
                    n.actual_end_date for n in all_nodes
                    if n.actual_end_date is not None
                ]
                if completed_dates:
                    project.actual_end_date = max(completed_dates)
        elif any_delayed:
            project.status = ProjectStatus.DELAYED
        elif any_in_progress or any(n.status != ProcessStatus.PENDING for n in all_nodes):
            project.status = ProjectStatus.IN_PROGRESS

        self._update_project_end_date(project_id)

    def _update_project_end_date(self, project_id: int) -> None:
        project = self.project_repo.get_by_id(project_id)
        if not project:
            return

        all_nodes = self.node_repo.list_by_project(project_id)
        if not all_nodes:
            return

        last_node = max(all_nodes, key=lambda n: n.order_index)
        if last_node.plan_end_date > project.plan_end_date:
            project.plan_end_date = last_node.plan_end_date

    def recalculate_all_projects_statuses(self) -> None:
        all_projects = self.project_repo.list_all()
        for p in all_projects:
            self.recalculate_all_statuses(p.id)
        self.db.flush()

    def find_current_node(self, project_id: int) -> Optional[object]:
        nodes = self.node_repo.list_by_project(project_id)

        current_node = None
        last_completed_index = -1
        for i, node in enumerate(nodes):
            if node.status == ProcessStatus.COMPLETED:
                last_completed_index = i

        for i, node in enumerate(nodes):
            if i > last_completed_index and node.status != ProcessStatus.COMPLETED:
                current_node = node
                break

        if not current_node:
            for node in nodes:
                if node.status in (ProcessStatus.IN_PROGRESS, ProcessStatus.DELAYED):
                    current_node = node
                    break
            if not current_node:
                for node in nodes:
                    if node.status == ProcessStatus.PENDING:
                        current_node = node
                        break

        return current_node

    def update_project_status_after_node_change(self, project_id: int, triggering_node_actual_start: Optional[date] = None) -> None:
        project = self.project_repo.get_by_id(project_id)
        if not project:
            return

        all_nodes = self.node_repo.list_by_project(project_id)
        if not all_nodes:
            return

        all_completed = all(n.status == ProcessStatus.COMPLETED for n in all_nodes)
        any_delayed = any(n.is_delayed for n in all_nodes)
        any_in_progress = any(
            n.status in (ProcessStatus.IN_PROGRESS, ProcessStatus.DELAYED)
            for n in all_nodes
        )

        if all_completed:
            project.status = ProjectStatus.COMPLETED
            if not project.actual_end_date:
                last_completed = max(
                    (n.actual_end_date for n in all_nodes if n.actual_end_date),
                    default=date.today()
                )
                project.actual_end_date = last_completed
        elif any_delayed:
            project.status = ProjectStatus.DELAYED
        elif any_in_progress or any(n.status != ProcessStatus.PENDING for n in all_nodes):
            project.status = ProjectStatus.IN_PROGRESS
            if not project.actual_start_date and triggering_node_actual_start:
                project.actual_start_date = triggering_node_actual_start

        self._update_project_end_date(project_id)
        self.db.flush()
