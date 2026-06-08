from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from datetime import date, timedelta, datetime
from typing import List, Optional, Tuple
from fastapi import HTTPException
import re

from . import models, schemas
from .models import (
    ProjectCategory, ProjectStatus, ProcessType, ProcessStatus,
    ChangeType, ChangeStatus, ApprovalLevel
)


def create_project(db: Session, project: schemas.ProjectCreate) -> models.Project:
    if project.used_investment > project.estimated_investment:
        excess = project.used_investment - project.estimated_investment
        raise HTTPException(
            status_code=400,
            detail=f"已用投资({project.used_investment:.2f}万元)超过概算投资({project.estimated_investment:.2f}万元)，超出{excess:.2f}万元，请先办理调概手续。"
        )

    db_project = models.Project(
        name=project.name,
        category=project.category,
        location=project.location,
        start_stake=project.start_stake,
        end_stake=project.end_stake,
        construction_unit=project.construction_unit,
        plan_start_date=project.plan_start_date,
        plan_end_date=project.plan_end_date,
        actual_start_date=project.actual_start_date,
        actual_end_date=project.actual_end_date,
        estimated_investment=project.estimated_investment,
        used_investment=project.used_investment,
        status=project.status,
        description=project.description,
    )
    db.add(db_project)
    db.flush()

    if project.process_nodes:
        for node in project.process_nodes:
            db_node = models.ProcessNode(
                project_id=db_project.id,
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
            db.add(db_node)

    db.commit()
    db.refresh(db_project)
    return db_project


def get_project(db: Session, project_id: int) -> Optional[models.Project]:
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if project:
        _recalculate_process_status(db, project_id)
        db.commit()
        db.refresh(project)
    return project


def get_projects(
    db: Session,
    category: Optional[ProjectCategory] = None,
    status: Optional[ProjectStatus] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[models.Project]:
    all_projects = db.query(models.Project).all()
    for p in all_projects:
        _recalculate_process_status(db, p.id)
    db.commit()

    query = db.query(models.Project)
    if category:
        query = query.filter(models.Project.category == category)
    if status:
        query = query.filter(models.Project.status == status)
    return query.order_by(models.Project.id.desc()).offset(skip).limit(limit).all()


def update_project(
    db: Session, project_id: int, project_update: schemas.ProjectUpdate
) -> Optional[models.Project]:
    db_project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not db_project:
        return None

    update_data = project_update.model_dump(exclude_unset=True)

    new_estimated = update_data.get("estimated_investment", db_project.estimated_investment)
    new_used = update_data.get("used_investment", db_project.used_investment)

    if new_used > new_estimated:
        excess = new_used - new_estimated
        raise HTTPException(
            status_code=400,
            detail=f"已用投资({new_used:.2f}万元)超过概算投资({new_estimated:.2f}万元)，超出{excess:.2f}万元，请先办理调概手续。"
        )

    for key, value in update_data.items():
        setattr(db_project, key, value)

    db.commit()
    db.refresh(db_project)
    return db_project


def delete_project(db: Session, project_id: int) -> bool:
    db_project = get_project(db, project_id)
    if not db_project:
        return False
    db.delete(db_project)
    db.commit()
    return True


def generate_default_process_nodes(
    plan_start_date: date, plan_end_date: date
) -> List[schemas.ProcessNodeCreate]:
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


def _recalculate_process_status(db: Session, project_id: int):
    today = date.today()
    nodes = db.query(models.ProcessNode).filter(
        models.ProcessNode.project_id == project_id
    ).order_by(models.ProcessNode.order_index).all()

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

    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if project and nodes:
        all_nodes = db.query(models.ProcessNode).filter(
            models.ProcessNode.project_id == project_id
        ).all()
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

        last_node = max(all_nodes, key=lambda n: n.order_index)
        if last_node.plan_end_date > project.plan_end_date:
            project.plan_end_date = last_node.plan_end_date

    db.flush()


def _shift_subsequent_nodes(
    db: Session, project_id: int, from_order_index: int, delay_days: int
):
    if delay_days <= 0:
        return

    nodes = db.query(models.ProcessNode).filter(
        and_(
            models.ProcessNode.project_id == project_id,
            models.ProcessNode.order_index > from_order_index,
        )
    ).order_by(models.ProcessNode.order_index).all()

    for node in nodes:
        if node.status in (ProcessStatus.PENDING, ProcessStatus.DELAYED):
            node.plan_start_date = node.plan_start_date + timedelta(days=delay_days)
            node.plan_end_date = node.plan_end_date + timedelta(days=delay_days)

    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if project and nodes:
        all_nodes = db.query(models.ProcessNode).filter(
            models.ProcessNode.project_id == project_id
        ).all()
        last_node = max(all_nodes, key=lambda n: n.order_index)
        if last_node.plan_end_date > project.plan_end_date:
            project.plan_end_date = last_node.plan_end_date

    db.flush()


def update_process_node(
    db: Session, node_id: int, node_update: schemas.ProcessNodeUpdate
) -> Optional[models.ProcessNode]:
    db_node = db.query(models.ProcessNode).filter(
        models.ProcessNode.id == node_id
    ).first()
    if not db_node:
        return None

    old_delay_days = db_node.delay_days

    update_data = node_update.model_dump(exclude_unset=True)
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
    if delay_delta != 0:
        _shift_subsequent_nodes(
            db, db_node.project_id, db_node.order_index, delay_delta
        )

    project = db.query(models.Project).filter(models.Project.id == db_node.project_id).first()
    if project:
        all_nodes = db.query(models.ProcessNode).filter(
            models.ProcessNode.project_id == project.id
        ).all()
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
            if not project.actual_start_date and db_node.actual_start_date:
                project.actual_start_date = db_node.actual_start_date

        last_node = max(all_nodes, key=lambda n: n.order_index)
        if last_node.plan_end_date > project.plan_end_date:
            project.plan_end_date = last_node.plan_end_date

    db.commit()
    db.refresh(db_node)
    return db_node


def get_process_nodes(db: Session, project_id: int) -> List[models.ProcessNode]:
    return db.query(models.ProcessNode).filter(
        models.ProcessNode.project_id == project_id
    ).order_by(models.ProcessNode.order_index).all()


def create_progress_report(
    db: Session, report: schemas.ProgressReportCreate
) -> models.ProgressReport:
    project = get_project(db, report.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="工程不存在")

    total_used = project.used_investment + report.used_investment
    if total_used > project.estimated_investment:
        excess = total_used - project.estimated_investment
        raise HTTPException(
            status_code=400,
            detail=f"已用投资将超概算！超出 {excess:.2f} 万元，请先办理调概手续。"
        )

    db_report = models.ProgressReport(
        project_id=report.project_id,
        report_date=report.report_date,
        mileage_or_location=report.mileage_or_location,
        image_progress=report.image_progress,
        used_investment=report.used_investment,
        description=report.description,
    )
    db.add(db_report)

    project.used_investment = total_used
    if not project.actual_start_date:
        project.actual_start_date = report.report_date
    if project.status == ProjectStatus.NOT_STARTED:
        project.status = ProjectStatus.IN_PROGRESS

    db.commit()
    db.refresh(db_report)
    return db_report


def get_progress_reports(
    db: Session, project_id: Optional[int] = None, skip: int = 0, limit: int = 100
) -> List[models.ProgressReport]:
    query = db.query(models.ProgressReport)
    if project_id:
        query = query.filter(models.ProgressReport.project_id == project_id)
    return query.order_by(models.ProgressReport.report_date.desc()).offset(skip).limit(limit).all()


def _parse_stake_value(s: str) -> Optional[float]:
    s = s.strip()
    m = re.match(r'^[Kk]?(\d+)\+(\d+(?:\.\d+)?)$', s)
    if m:
        return int(m.group(1)) * 1000 + float(m.group(2))
    m2 = re.match(r'^[Kk]?(\d+(?:\.\d+)?)$', s)
    if m2:
        return float(m2.group(1))
    return None


def _parse_stake_range(location: str) -> Optional[Tuple[str, Optional[float], Optional[float]]]:
    patterns = [
        r'^(.+?)\s*([Kk]?\d+\+\d+(?:\.\d+)?)\s*[~～\-—]\s*([Kk]?\d+\+\d+(?:\.\d+)?)\s*$',
        r'^(.+?)\s*([Kk]?\d+(?:\.\d+)?)\s*[~～\-—]\s*([Kk]?\d+(?:\.\d+)?)\s*$',
    ]
    for pat in patterns:
        m = re.match(pat, location)
        if m:
            road = m.group(1).strip()
            start = _parse_stake_value(m.group(2))
            end = _parse_stake_value(m.group(3))
            if start is not None and end is not None:
                if start > end:
                    start, end = end, start
                return (road, start, end)
    return None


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


def _locations_conflict(loc_a: str, loc_b: str) -> bool:
    if loc_a == loc_b:
        return True

    stake_a = _parse_stake_range(loc_a)
    stake_b = _parse_stake_range(loc_b)
    if stake_a and stake_b:
        road_a, sa_start, sa_end = stake_a
        road_b, sb_start, sb_end = stake_b
        if road_a == road_b and sa_start is not None and sb_start is not None:
            if sa_start <= sb_end and sb_start <= sa_end:
                return True
            if abs(sa_end - sb_start) <= 50 or abs(sb_end - sa_start) <= 50:
                return True

    berth_a = _parse_berth(loc_a)
    berth_b = _parse_berth(loc_b)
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


def _check_traffic_conflict(
    db: Session,
    closed_location: str,
    plan_start_date: date,
    plan_end_date: date,
    exclude_id: Optional[int] = None,
) -> List[models.TrafficControl]:
    query = db.query(models.TrafficControl).filter(
        and_(
            models.TrafficControl.is_active == True,
            models.TrafficControl.plan_start_date <= plan_end_date,
            models.TrafficControl.plan_end_date >= plan_start_date,
        )
    )
    if exclude_id:
        query = query.filter(models.TrafficControl.id != exclude_id)

    candidates = query.all()
    conflicts = []
    for c in candidates:
        if _locations_conflict(closed_location, c.closed_location):
            conflicts.append(c)
    return conflicts


def _conflict_type(loc_a: str, loc_b: str) -> str:
    if loc_a == loc_b:
        return "同一路段/泊位"
    stake_a = _parse_stake_range(loc_a)
    stake_b = _parse_stake_range(loc_b)
    if stake_a and stake_b:
        road_a, sa_start, sa_end = stake_a
        road_b, sb_start, sb_end = stake_b
        if road_a == road_b and sa_start is not None and sb_start is not None:
            if sa_start <= sb_end and sb_start <= sa_end:
                return "路段桩号重叠"
            if abs(sa_end - sb_start) <= 50 or abs(sb_end - sa_start) <= 50:
                return "相邻路段（间距≤50米）"
    berth_a = _parse_berth(loc_a)
    berth_b = _parse_berth(loc_b)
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


def create_traffic_control(
    db: Session, control: schemas.TrafficControlCreate
) -> models.TrafficControl:
    project = get_project(db, control.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="工程不存在")

    conflicts = _check_traffic_conflict(
        db, control.closed_location, control.plan_start_date, control.plan_end_date
    )
    if conflicts:
        conflict_info = "; ".join([
            f"ID:{c.id}[{_conflict_type(control.closed_location, c.closed_location)}]{c.closed_location}({c.plan_start_date}至{c.plan_end_date})"
            for c in conflicts
        ])
        raise HTTPException(
            status_code=400,
            detail=f"封闭计划存在冲突：{conflict_info}，请调整封闭时段或路段。"
        )

    db_control = models.TrafficControl(
        project_id=control.project_id,
        control_type=control.control_type,
        closed_location=control.closed_location,
        plan_start_date=control.plan_start_date,
        plan_end_date=control.plan_end_date,
        detour_arrangement=control.detour_arrangement,
        is_active=control.is_active,
        remark=control.remark,
    )
    db.add(db_control)
    db.commit()
    db.refresh(db_control)
    return db_control


def update_traffic_control(
    db: Session, control_id: int, control_update: schemas.TrafficControlUpdate
) -> Optional[models.TrafficControl]:
    db_control = db.query(models.TrafficControl).filter(
        models.TrafficControl.id == control_id
    ).first()
    if not db_control:
        return None

    update_data = control_update.model_dump(exclude_unset=True)

    new_location = update_data.get("closed_location", db_control.closed_location)
    new_start = update_data.get("plan_start_date", db_control.plan_start_date)
    new_end = update_data.get("plan_end_date", db_control.plan_end_date)

    if "closed_location" in update_data or "plan_start_date" in update_data or "plan_end_date" in update_data:
        conflicts = _check_traffic_conflict(
            db, new_location, new_start, new_end, exclude_id=control_id
        )
        if conflicts:
            conflict_info = "; ".join([
                f"ID:{c.id}[{_conflict_type(new_location, c.closed_location)}]{c.closed_location}({c.plan_start_date}至{c.plan_end_date})"
                for c in conflicts
            ])
            raise HTTPException(
                status_code=400,
                detail=f"封闭计划存在冲突：{conflict_info}，请调整封闭时段或路段。"
            )

    for key, value in update_data.items():
        setattr(db_control, key, value)

    db.commit()
    db.refresh(db_control)
    return db_control


def get_traffic_controls(
    db: Session,
    project_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[models.TrafficControl]:
    query = db.query(models.TrafficControl)
    if project_id:
        query = query.filter(models.TrafficControl.project_id == project_id)
    if is_active is not None:
        query = query.filter(models.TrafficControl.is_active == is_active)
    return query.order_by(models.TrafficControl.plan_start_date.desc()).offset(skip).limit(limit).all()


def delete_traffic_control(db: Session, control_id: int) -> bool:
    db_control = db.query(models.TrafficControl).filter(
        models.TrafficControl.id == control_id
    ).first()
    if not db_control:
        return False
    db.delete(db_control)
    db.commit()
    return True


def get_statistics(db: Session) -> dict:
    today = date.today()

    for project in db.query(models.Project).all():
        _recalculate_process_status(db, project.id)
    db.commit()

    project_counts_by_category = {}
    for cat in ProjectCategory:
        count = db.query(func.count(models.Project.id)).filter(
            models.Project.category == cat
        ).scalar()
        project_counts_by_category[cat.value] = count

    # ========== 修复1：总投资执行率 ==========
    # 只统计已开工工程（在建+拖期+已完），排除未开工工程
    started_projects = db.query(models.Project).filter(
        models.Project.status.in_([
            ProjectStatus.IN_PROGRESS,
            ProjectStatus.DELAYED,
            ProjectStatus.COMPLETED
        ])
    ).all()
    total_investment = sum(p.estimated_investment for p in started_projects) or 0.0
    total_used_investment = sum(p.used_investment for p in started_projects) or 0.0
    investment_execution_rate = (
        (total_used_investment / total_investment * 100) if total_investment > 0 else 0.0
    )

    total_projects = db.query(func.count(models.Project.id)).scalar() or 0
    completed_projects = db.query(func.count(models.Project.id)).filter(
        models.Project.status == ProjectStatus.COMPLETED
    ).scalar() or 0

    # ========== 修复2：按期完工率 ==========
    # 分母：所有"已到计划完工日"的工程（已完工 + 已过计划完工日但未完工的拖期工程）
    # 排除：还在施工且未到计划完工日的工程、未开工工程
    all_projects = db.query(models.Project).all()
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
                nodes = db.query(models.ProcessNode).filter(
                    models.ProcessNode.project_id == p.id
                ).all()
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

    # ========== 修复3：在建工程进度分布 ==========
    # 严格排除已竣工验收（所有节点完成）的工程，仅保留真正在建的
    in_progress_candidates = db.query(models.Project).filter(
        models.Project.status.in_([ProjectStatus.IN_PROGRESS, ProjectStatus.DELAYED])
    ).all()

    in_progress_projects = []
    for p in in_progress_candidates:
        nodes = db.query(models.ProcessNode).filter(
            models.ProcessNode.project_id == p.id
        ).all()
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
        nodes = db.query(models.ProcessNode).filter(
            models.ProcessNode.project_id == project.id
        ).order_by(models.ProcessNode.order_index).all()

        # 找当前节点：最后一个已完成节点之后的第一个非COMPLETED节点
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

        if current_node:
            progress_distribution[current_node.process_type.value] += 1

    # ========== 修复4：拖期清单 ==========
    # 除了 status==DELAYED 的工程，还要包含：
    # - IN_PROGRESS 但已过项目计划完工日的工程
    # - 因前序节点拖期导致后续节点计划被被动顺延、实际已滞后的工程
    delayed_projects = []
    seen_ids = set()

    status_delayed = db.query(models.Project).filter(
        models.Project.status == ProjectStatus.DELAYED
    ).all()
    for p in status_delayed:
        if p.id not in seen_ids:
            delayed_projects.append(p)
            seen_ids.add(p.id)

    all_in_progress = db.query(models.Project).filter(
        models.Project.status.in_([ProjectStatus.IN_PROGRESS, ProjectStatus.DELAYED])
    ).all()

    for p in all_in_progress:
        if p.id in seen_ids:
            continue

        should_flag = False

        if p.plan_end_date and today > p.plan_end_date:
            should_flag = True

        if not should_flag:
            nodes = db.query(models.ProcessNode).filter(
                models.ProcessNode.project_id == p.id
            ).order_by(models.ProcessNode.order_index).all()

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
                        baseline_log = db.query(models.InvestmentBaselineLog).filter(
                            models.InvestmentBaselineLog.project_id == p.id
                        ).order_by(models.InvestmentBaselineLog.created_at.asc()).first()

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


def _determine_approval_level(investment_delta: float) -> ApprovalLevel:
    abs_delta = abs(investment_delta)
    if abs_delta < 10:
        return ApprovalLevel.PROJECT_MANAGER
    elif abs_delta < 50:
        return ApprovalLevel.DEPARTMENT_HEAD
    elif abs_delta < 200:
        return ApprovalLevel.CHIEF_ENGINEER
    else:
        return ApprovalLevel.DIRECTOR


def _get_approval_level_order(level: ApprovalLevel) -> int:
    order = {
        ApprovalLevel.PROJECT_MANAGER: 1,
        ApprovalLevel.DEPARTMENT_HEAD: 2,
        ApprovalLevel.CHIEF_ENGINEER: 3,
        ApprovalLevel.DIRECTOR: 4,
    }
    return order.get(level, 0)


def _generate_change_no(db: Session, project_id: int, submit_date: date) -> str:
    year_month = submit_date.strftime("%Y%m")
    prefix = f"BG{year_month}-{project_id}-"
    last = db.query(models.ChangeRequest).filter(
        models.ChangeRequest.change_no.like(f"{prefix}%")
    ).order_by(models.ChangeRequest.change_no.desc()).first()
    seq = 1
    if last:
        try:
            seq = int(last.change_no.split("-")[-1]) + 1
        except (ValueError, IndexError):
            seq = 1
    return f"{prefix}{seq:03d}"


def create_change_request(
    db: Session, change: schemas.ChangeRequestCreate
) -> models.ChangeRequest:
    project = get_project(db, change.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="工程不存在")

    required_level = _determine_approval_level(change.investment_delta)
    change_no = _generate_change_no(db, change.project_id, change.submit_date)

    db_change = models.ChangeRequest(
        project_id=change.project_id,
        change_no=change_no,
        change_type=change.change_type,
        title=change.title,
        reason=change.reason,
        involved_process_types=change.involved_process_types,
        investment_delta=change.investment_delta,
        schedule_delta_days=change.schedule_delta_days,
        originator=change.originator,
        submit_date=change.submit_date,
        status=ChangeStatus.DRAFT,
        required_approval_level=required_level,
        remark=change.remark,
    )
    db.add(db_change)
    db.commit()
    db.refresh(db_change)
    return db_change


def get_change_request(db: Session, change_id: int) -> Optional[models.ChangeRequest]:
    return db.query(models.ChangeRequest).filter(models.ChangeRequest.id == change_id).first()


def get_change_requests(
    db: Session, project_id: Optional[int] = None, status: Optional[ChangeStatus] = None,
    skip: int = 0, limit: int = 100,
) -> List[models.ChangeRequest]:
    query = db.query(models.ChangeRequest)
    if project_id:
        query = query.filter(models.ChangeRequest.project_id == project_id)
    if status:
        query = query.filter(models.ChangeRequest.status == status)
    return query.order_by(models.ChangeRequest.created_at.desc()).offset(skip).limit(limit).all()


def update_change_request(
    db: Session, change_id: int, update: schemas.ChangeRequestUpdate
) -> Optional[models.ChangeRequest]:
    db_change = get_change_request(db, change_id)
    if not db_change:
        return None
    if db_change.status not in (ChangeStatus.DRAFT, ChangeStatus.REJECTED):
        raise HTTPException(status_code=400, detail="只有草稿或已驳回状态的变更才能修改")

    update_data = update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_change, key, value)

    if "investment_delta" in update_data:
        db_change.required_approval_level = _determine_approval_level(db_change.investment_delta)

    db.commit()
    db.refresh(db_change)
    return db_change


def submit_change_request(
    db: Session, change_id: int
) -> Optional[models.ChangeRequest]:
    db_change = get_change_request(db, change_id)
    if not db_change:
        return None
    if db_change.status != ChangeStatus.DRAFT:
        raise HTTPException(status_code=400, detail="只有草稿状态的变更才能提交审批")

    db_change.status = ChangeStatus.PENDING
    db_change.current_approval_level = ApprovalLevel.PROJECT_MANAGER

    db.commit()
    db.refresh(db_change)
    return db_change


def approve_change_request(
    db: Session, change_id: int, approval: schemas.ChangeRequestApproval
) -> Optional[models.ChangeRequest]:
    db_change = get_change_request(db, change_id)
    if not db_change:
        return None
    if db_change.status not in (ChangeStatus.PENDING, ChangeStatus.APPROVING):
        raise HTTPException(status_code=400, detail="只有待审批或审批中的变更才能审批")

    current_level = db_change.current_approval_level
    if not current_level:
        current_level = ApprovalLevel.PROJECT_MANAGER

    required_order = _get_approval_level_order(db_change.required_approval_level)
    current_order = _get_approval_level_order(current_level)

    existing_approval = db.query(models.ChangeApproval).filter(
        and_(
            models.ChangeApproval.change_request_id == change_id,
            models.ChangeApproval.approval_level == current_level,
        )
    ).first()

    if existing_approval:
        raise HTTPException(status_code=400, detail=f"{current_level.value}已审批过，不能重复审批")

    db_approval = models.ChangeApproval(
        change_request_id=change_id,
        approval_level=current_level,
        approver=approval.approver,
        approval_date=date.today(),
        decision=approval.decision,
        comment=approval.comment,
    )
    db.add(db_approval)

    if not approval.decision:
        db_change.status = ChangeStatus.REJECTED
        db.commit()
        db.refresh(db_change)
        return db_change

    if current_order >= required_order:
        _apply_change_and_adjust_baseline(db, db_change)
        db_change.status = ChangeStatus.APPROVED
        db_change.current_approval_level = None
    else:
        db_change.status = ChangeStatus.APPROVING
        levels = [ApprovalLevel.PROJECT_MANAGER, ApprovalLevel.DEPARTMENT_HEAD,
                  ApprovalLevel.CHIEF_ENGINEER, ApprovalLevel.DIRECTOR]
        for lv in levels:
            if _get_approval_level_order(lv) > current_order:
                db_change.current_approval_level = lv
                break

    db.commit()
    db.refresh(db_change)
    return db_change


def _apply_change_and_adjust_baseline(db: Session, db_change: models.ChangeRequest):
    project = get_project(db, db_change.project_id)
    if not project:
        return

    old_investment = project.estimated_investment
    old_plan_end = project.plan_end_date

    new_investment = old_investment + db_change.investment_delta
    if new_investment < 0:
        new_investment = 0
    project.estimated_investment = new_investment

    schedule_delta = db_change.schedule_delta_days
    if schedule_delta != 0:
        project.plan_end_date = project.plan_end_date + timedelta(days=schedule_delta)
        for node in project.process_nodes:
            if node.status in (ProcessStatus.PENDING, ProcessStatus.DELAYED):
                node.plan_start_date = node.plan_start_date + timedelta(days=schedule_delta)
                node.plan_end_date = node.plan_end_date + timedelta(days=schedule_delta)

    baseline_log = models.InvestmentBaselineLog(
        project_id=project.id,
        change_request_id=db_change.id,
        old_estimated_investment=old_investment,
        new_estimated_investment=project.estimated_investment,
        old_plan_end_date=old_plan_end,
        new_plan_end_date=project.plan_end_date,
        adjustment_reason=f"变更签证[{db_change.change_no}]：{db_change.title}",
        effective_date=date.today(),
        operator=db_change.originator,
    )
    db.add(baseline_log)
    db.flush()


def get_baseline_logs(
    db: Session, project_id: Optional[int] = None, skip: int = 0, limit: int = 100,
) -> List[models.InvestmentBaselineLog]:
    query = db.query(models.InvestmentBaselineLog)
    if project_id:
        query = query.filter(models.InvestmentBaselineLog.project_id == project_id)
    return query.order_by(models.InvestmentBaselineLog.created_at.desc()).offset(skip).limit(limit).all()


def _get_project_original_baseline(
    db: Session, project_id: int
) -> Tuple[float, Optional[date]]:
    first_log = db.query(models.InvestmentBaselineLog).filter(
        models.InvestmentBaselineLog.project_id == project_id
    ).order_by(models.InvestmentBaselineLog.created_at.asc()).first()

    project = get_project(db, project_id)
    if not project:
        return 0.0, None

    if first_log:
        return first_log.old_estimated_investment, first_log.old_plan_end_date

    return project.estimated_investment, project.plan_end_date


def get_project_change_stats(db: Session, project_id: int) -> Optional[schemas.ProjectChangeStats]:
    project = get_project(db, project_id)
    if not project:
        return None

    all_changes = db.query(models.ChangeRequest).filter(
        models.ChangeRequest.project_id == project_id
    ).all()

    approved_changes = [c for c in all_changes if c.status == ChangeStatus.APPROVED]

    total_investment_delta = sum(c.investment_delta for c in approved_changes)
    total_schedule_delta = sum(c.schedule_delta_days for c in approved_changes)

    original_investment, original_end = _get_project_original_baseline(db, project_id)

    return schemas.ProjectChangeStats(
        project_id=project.id,
        project_name=project.name,
        change_count=len(all_changes),
        approved_change_count=len(approved_changes),
        total_investment_delta=round(total_investment_delta, 2),
        total_schedule_delta_days=total_schedule_delta,
        original_estimated_investment=original_investment,
        current_estimated_investment=project.estimated_investment,
        original_plan_end_date=original_end,
        current_plan_end_date=project.plan_end_date,
    )


def get_statistics_with_changes(db: Session) -> dict:
    base_stats = get_statistics(db)

    all_approved_changes = db.query(models.ChangeRequest).filter(
        models.ChangeRequest.status == ChangeStatus.APPROVED
    ).all()

    total_change_count = db.query(func.count(models.ChangeRequest.id)).scalar() or 0
    total_approved_investment_delta = sum(
        c.investment_delta for c in all_approved_changes
    )
    total_approved_schedule_delta = sum(
        c.schedule_delta_days for c in all_approved_changes
    )

    projects = db.query(models.Project).all()
    project_change_stats = []
    for p in projects:
        stats = get_project_change_stats(db, p.id)
        if stats:
            project_change_stats.append(stats)

    base_stats.update({
        "total_change_count": total_change_count,
        "total_approved_investment_delta": round(total_approved_investment_delta, 2),
        "total_approved_schedule_delta_days": total_approved_schedule_delta,
        "project_change_stats": project_change_stats,
    })
    return base_stats
