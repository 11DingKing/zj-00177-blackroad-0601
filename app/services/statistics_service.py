from datetime import date
from typing import List, Dict, Any

from sqlalchemy.orm import Session

from .. import schemas
from ..models import (
    ProjectCategory, ProjectStatus, ProcessType, ProcessStatus, ChangeStatus
)
from ..repositories import (
    ProjectRepository, ProcessNodeRepository,
    ChangeRequestRepository, BaselineLogRepository
)
from ..domain.services import ProcessStateService


class StatisticsService:
    def __init__(self, db: Session):
        self.db = db
        self.project_repo = ProjectRepository(db)
        self.node_repo = ProcessNodeRepository(db)
        self.change_repo = ChangeRequestRepository(db)
        self.baseline_repo = BaselineLogRepository(db)
        self.process_service = ProcessStateService(db)

    def get_statistics(self) -> Dict[str, Any]:
        today = date.today()

        self.process_service.recalculate_all_projects_statuses()
        self.db.commit()

        project_counts_by_category = self.project_repo.count_by_category()

        started_projects = self.project_repo.list_by_statuses([
            ProjectStatus.IN_PROGRESS,
            ProjectStatus.DELAYED,
            ProjectStatus.COMPLETED
        ])
        total_investment = sum(p.estimated_investment for p in started_projects) or 0.0
        total_used_investment = sum(p.used_investment for p in started_projects) or 0.0
        investment_execution_rate = (
            (total_used_investment / total_investment * 100) if total_investment > 0 else 0.0
        )

        total_projects = self.project_repo.count_total()
        completed_projects = self.project_repo.count_by_status(ProjectStatus.COMPLETED)

        all_projects = self.project_repo.list_all()
        evaluable_for_completion = []
        for p in all_projects:
            if p.status == ProjectStatus.COMPLETED:
                evaluable_for_completion.append(p)
            elif p.status in (ProjectStatus.IN_PROGRESS, ProjectStatus.DELAYED):
                if p.plan_end_date and today > p.plan_end_date:
                    evaluable_for_completion.append(p)

        on_time_count = 0
        for p in evaluable_for_completion:
            if p.status == ProjectStatus.COMPLETED:
                actual_end = p.actual_end_date
                if not actual_end:
                    nodes = self.node_repo.list_by_project(p.id)
                    completed_dates = [
                        n.actual_end_date for n in nodes
                        if n.actual_end_date is not None
                    ]
                    if completed_dates:
                        actual_end = max(completed_dates)

                if actual_end and p.plan_end_date:
                    if actual_end <= p.plan_end_date:
                        on_time_count += 1
        on_time_completion_rate = (
            (on_time_count / len(evaluable_for_completion) * 100)
            if len(evaluable_for_completion) > 0 else 0.0
        )

        in_progress_candidates = self.project_repo.list_by_statuses([
            ProjectStatus.IN_PROGRESS, ProjectStatus.DELAYED
        ])

        in_progress_projects = []
        for p in in_progress_candidates:
            nodes = self.node_repo.list_by_project(p.id)
            all_nodes_completed = all(n.status == ProcessStatus.COMPLETED for n in nodes)
            has_acceptance_completed = any(
                n.process_type == ProcessType.FINAL_ACCEPTANCE
                and n.status == ProcessStatus.COMPLETED
                for n in nodes
            )
            if not all_nodes_completed and not has_acceptance_completed:
                in_progress_projects.append(p)

        progress_distribution = {
            ProcessType.SUBGRADE.value: 0,
            ProcessType.PAVING.value: 0,
            ProcessType.ACCESSORIES.value: 0,
            ProcessType.FINAL_ACCEPTANCE.value: 0,
        }

        for project in in_progress_projects:
            current_node = self.process_service.find_current_node(project.id)
            if current_node:
                progress_distribution[current_node.process_type.value] += 1

        delayed_projects = self._find_delayed_projects(today)

        return {
            "project_counts_by_category": project_counts_by_category,
            "total_investment": total_investment,
            "total_used_investment": total_used_investment,
            "investment_execution_rate": round(investment_execution_rate, 2),
            "total_projects": total_projects,
            "completed_projects": completed_projects,
            "on_time_completion_rate": round(on_time_completion_rate, 2),
            "in_progress_count": len(in_progress_projects),
            "progress_distribution": progress_distribution,
            "delayed_projects": delayed_projects,
        }

    def _find_delayed_projects(self, today: date) -> List[Any]:
        delayed_projects = []
        seen_ids = set()

        status_delayed = self.project_repo.list_by_statuses([ProjectStatus.DELAYED])
        for p in status_delayed:
            if p.id not in seen_ids:
                delayed_projects.append(p)
                seen_ids.add(p.id)

        all_in_progress = self.project_repo.list_by_statuses([
            ProjectStatus.IN_PROGRESS, ProjectStatus.DELAYED
        ])

        for p in all_in_progress:
            if p.id in seen_ids:
                continue

            should_flag = False

            if p.plan_end_date and today > p.plan_end_date:
                should_flag = True

            if not should_flag:
                nodes = self.node_repo.list_by_project(p.id)

                cumulative_delay_from_prior = 0
                for node in nodes:
                    if node.status == ProcessStatus.COMPLETED:
                        if node.actual_end_date and node.plan_end_date:
                            if node.actual_end_date > node.plan_end_date:
                                cumulative_delay_from_prior += (
                                    node.actual_end_date - node.plan_end_date
                                ).days
                    else:
                        if cumulative_delay_from_prior > 0:
                            baseline_log = self.baseline_repo.get_first_by_project(p.id)

                            original_plan_end = baseline_log.old_plan_end_date if baseline_log else p.plan_end_date

                            effective_plan_end = node.plan_end_date
                            if original_plan_end and effective_plan_end:
                                adjusted_original = original_plan_end
                                if today > adjusted_original:
                                    should_flag = True
                                    break
                        break

            if should_flag:
                delayed_projects.append(p)
                seen_ids.add(p.id)

        return delayed_projects

    def get_statistics_with_changes(self) -> Dict[str, Any]:
        base_stats = self.get_statistics()

        all_approved_changes = self.change_repo.list_approved()

        total_change_count = self.change_repo.count_total()
        total_approved_investment_delta = sum(
            c.investment_delta for c in all_approved_changes
        )
        total_approved_schedule_delta = sum(
            c.schedule_delta_days for c in all_approved_changes
        )

        from .change_service import ChangeService
        change_service = ChangeService(self.db)

        projects = self.project_repo.list_all()
        project_change_stats = []
        for p in projects:
            stats = change_service.get_project_change_stats(p.id)
            if stats:
                project_change_stats.append(stats)

        base_stats.update({
            "total_change_count": total_change_count,
            "total_approved_investment_delta": round(total_approved_investment_delta, 2),
            "total_approved_schedule_delta_days": total_approved_schedule_delta,
            "project_change_stats": project_change_stats,
        })
        return base_stats
