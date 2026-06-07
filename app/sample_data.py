from datetime import date, timedelta
from sqlalchemy.orm import Session

from . import models, schemas, crud
from .models import (
    ProjectCategory, ProjectStatus, ProcessType, ProcessStatus
)


def init_sample_data(db: Session):
    existing = db.query(models.Project).first()
    if existing:
        return

    today = date.today()

    project1 = schemas.ProjectCreate(
        name="环岛北路路面白改黑工程",
        category=ProjectCategory.PAVEMENT_BLACKENING,
        location="环岛北路",
        start_stake="K0+000",
        end_stake="K3+500",
        construction_unit="海岛市政建设有限公司",
        plan_start_date=today - timedelta(days=90),
        plan_end_date=today + timedelta(days=30),
        estimated_investment=1250.0,
        used_investment=870.0,
        status=ProjectStatus.IN_PROGRESS,
        description="对环岛北路3.5公里原有水泥路面进行沥青混凝土摊铺改造，同步完善排水设施",
        process_nodes=crud.generate_default_process_nodes(
            today - timedelta(days=90), today + timedelta(days=30)
        ),
    )
    db_project1 = crud.create_project(db, project1)
    _set_project1_nodes(db, db_project1.id, today)
    _add_project1_reports(db, db_project1.id, today)
    _add_project1_traffic(db, db_project1.id, today)

    project2 = schemas.ProjectCreate(
        name="上岛码头泊位升级改造工程",
        category=ProjectCategory.DOCK_RENOVATION,
        location="上岛客货运码头",
        start_stake="1#泊位",
        end_stake="3#泊位",
        construction_unit="港航工程建设集团",
        plan_start_date=today - timedelta(days=60),
        plan_end_date=today + timedelta(days=60),
        estimated_investment=3800.0,
        used_investment=1520.0,
        status=ProjectStatus.IN_PROGRESS,
        description="1-3#泊位升级改造，包括趸船更换、栈桥加固、候船厅翻新",
        process_nodes=crud.generate_default_process_nodes(
            today - timedelta(days=60), today + timedelta(days=60)
        ),
    )
    db_project2 = crud.create_project(db, project2)
    _set_project2_nodes(db, db_project2.id, today)
    _add_project2_reports(db, db_project2.id, today)
    _add_project2_traffic(db, db_project2.id, today)

    project3 = schemas.ProjectCreate(
        name="镇区主干道管线下地工程",
        category=ProjectCategory.UTILITY_UNDERGROUND,
        location="镇区主干道",
        start_stake="K0+000",
        end_stake="K1+800",
        construction_unit="海岛电力工程有限公司",
        plan_start_date=today - timedelta(days=150),
        plan_end_date=today - timedelta(days=10),
        estimated_investment=680.0,
        used_investment=665.0,
        status=ProjectStatus.DELAYED,
        description="镇区主干道1.8公里电力、通信用管线入地改造，含综合管廊建设",
        process_nodes=crud.generate_default_process_nodes(
            today - timedelta(days=150), today - timedelta(days=10)
        ),
    )
    db_project3 = crud.create_project(db, project3)
    _set_project3_nodes(db, db_project3.id, today)
    _add_project3_reports(db, db_project3.id, today)
    _add_project3_traffic(db, db_project3.id, today)

    project4 = schemas.ProjectCreate(
        name="下岛码头候船区改造工程",
        category=ProjectCategory.DOCK_RENOVATION,
        location="下岛客运码头",
        start_stake="候船大厅",
        end_stake="出入口广场",
        construction_unit="海岛建筑工程公司",
        plan_start_date=today - timedelta(days=120),
        plan_end_date=today - timedelta(days=5),
        estimated_investment=420.0,
        used_investment=405.0,
        status=ProjectStatus.COMPLETED,
        description="下岛码头候船区整体翻新，包括无障碍设施升级和旅客服务中心改造",
        process_nodes=crud.generate_default_process_nodes(
            today - timedelta(days=120), today - timedelta(days=5)
        ),
    )
    db_project4 = crud.create_project(db, project4)
    _set_project4_nodes(db, db_project4.id, today)
    _add_project4_reports(db, db_project4.id, today)

    project5 = schemas.ProjectCreate(
        name="滨海观光道黑化工程",
        category=ProjectCategory.PAVEMENT_BLACKENING,
        location="滨海观光道",
        start_stake="K0+000",
        end_stake="K5+200",
        construction_unit="交通建设第三工程局",
        plan_start_date=today + timedelta(days=15),
        plan_end_date=today + timedelta(days=120),
        estimated_investment=2100.0,
        used_investment=0.0,
        status=ProjectStatus.NOT_STARTED,
        description="新建滨海观光道5.2公里沥青路面，配套景观照明和自行车道",
        process_nodes=crud.generate_default_process_nodes(
            today + timedelta(days=15), today + timedelta(days=120)
        ),
    )
    db_project5 = crud.create_project(db, project5)
    _set_project5_nodes(db, db_project5.id, today)

    db.commit()


def _set_project1_nodes(db: Session, project_id: int, today: date):
    nodes = crud.get_process_nodes(db, project_id)
    for i, node in enumerate(nodes):
        if i == 0:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=88),
                "actual_end_date": today - timedelta(days=60),
                "is_delayed": False,
                "delay_days": 0,
            })
        elif i == 1:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.IN_PROGRESS,
                "actual_start_date": today - timedelta(days=58),
                "actual_end_date": None,
                "is_delayed": False,
                "delay_days": 0,
            })
        elif i == 2:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.PENDING,
            })
        elif i == 3:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.PENDING,
            })
    db.commit()


def _set_project2_nodes(db: Session, project_id: int, today: date):
    nodes = crud.get_process_nodes(db, project_id)
    for i, node in enumerate(nodes):
        if i == 0:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=58),
                "actual_end_date": today - timedelta(days=35),
                "is_delayed": False,
                "delay_days": 0,
            })
        elif i == 1:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=33),
                "actual_end_date": today - timedelta(days=5),
                "is_delayed": True,
                "delay_days": 7,
                "remark": "受台风天气影响，趸船安装拖期7天",
            })
        elif i == 2:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.PENDING,
                "plan_start_date": today + timedelta(days=3),
                "plan_end_date": today + timedelta(days=35),
            })
        elif i == 3:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.PENDING,
                "plan_start_date": today + timedelta(days=38),
                "plan_end_date": today + timedelta(days=67),
            })
    db.commit()


def _set_project3_nodes(db: Session, project_id: int, today: date):
    nodes = crud.get_process_nodes(db, project_id)
    for i, node in enumerate(nodes):
        if i == 0:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=148),
                "actual_end_date": today - timedelta(days=100),
                "is_delayed": False,
                "delay_days": 0,
            })
        elif i == 1:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=98),
                "actual_end_date": today - timedelta(days=45),
                "is_delayed": True,
                "delay_days": 12,
                "remark": "地下管线迁改协调难度大，工期延误12天",
            })
        elif i == 2:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.DELAYED,
                "actual_start_date": today - timedelta(days=43),
                "actual_end_date": None,
                "is_delayed": True,
                "delay_days": 25,
                "remark": "受建材供应紧张影响，路面恢复施工滞后",
            })
        elif i == 3:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.PENDING,
                "plan_start_date": today + timedelta(days=15),
                "plan_end_date": today + timedelta(days=30),
            })
    db.commit()


def _set_project4_nodes(db: Session, project_id: int, today: date):
    nodes = crud.get_process_nodes(db, project_id)
    for i, node in enumerate(nodes):
        if i == 0:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=118),
                "actual_end_date": today - timedelta(days=85),
                "is_delayed": False,
                "delay_days": 0,
            })
        elif i == 1:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=83),
                "actual_end_date": today - timedelta(days=40),
                "is_delayed": False,
                "delay_days": 0,
            })
        elif i == 2:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=38),
                "actual_end_date": today - timedelta(days=12),
                "is_delayed": False,
                "delay_days": 0,
            })
        elif i == 3:
            db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
                "status": ProcessStatus.COMPLETED,
                "actual_start_date": today - timedelta(days=10),
                "actual_end_date": today - timedelta(days=5),
                "is_delayed": False,
                "delay_days": 0,
            })
    db.commit()


def _set_project5_nodes(db: Session, project_id: int, today: date):
    nodes = crud.get_process_nodes(db, project_id)
    for node in nodes:
        db.query(models.ProcessNode).filter(models.ProcessNode.id == node.id).update({
            "status": ProcessStatus.PENDING,
        })
    db.commit()


def _add_project1_reports(db: Session, project_id: int, today: date):
    reports = [
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=75),
            mileage_or_location="K0+000 ~ K1+200",
            image_progress=15.0,
            used_investment=180.0,
            description="完成K0+000至K1+200段路基开挖和基层处理",
        ),
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=45),
            mileage_or_location="K0+000 ~ K2+500",
            image_progress=45.0,
            used_investment=380.0,
            description="完成K0+000至K2+500段路基工程，K0+000至K1+200段开始沥青下面层摊铺",
        ),
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=15),
            mileage_or_location="K0+000 ~ K3+500",
            image_progress=70.0,
            used_investment=310.0,
            description="全线路基工程完工，K0+000至K2+500段沥青下面层完成，开始上面层摊铺",
        ),
    ]
    db.add_all(reports)
    db.commit()


def _add_project2_reports(db: Session, project_id: int, today: date):
    reports = [
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=50),
            mileage_or_location="1#泊位",
            image_progress=20.0,
            used_investment=620.0,
            description="1#泊位旧设施拆除及基础加固完成",
        ),
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=20),
            mileage_or_location="1#~3#泊位",
            image_progress=42.0,
            used_investment=900.0,
            description="1#泊位新趸船安装就位，2#、3#泊位正在进行基础施工",
        ),
    ]
    db.add_all(reports)
    db.commit()


def _add_project3_reports(db: Session, project_id: int, today: date):
    reports = [
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=120),
            mileage_or_location="K0+000 ~ K0+800",
            image_progress=20.0,
            used_investment=130.0,
            description="K0+000至K0+800段沟槽开挖完成",
        ),
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=75),
            mileage_or_location="K0+000 ~ K1+400",
            image_progress=50.0,
            used_investment=245.0,
            description="K0+000至K1+400段管廊主体浇筑完成",
        ),
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=30),
            mileage_or_location="K0+000 ~ K1+800",
            image_progress=78.0,
            used_investment=290.0,
            description="管线敷设完成，正在进行路面恢复施工",
        ),
    ]
    db.add_all(reports)
    db.commit()


def _add_project4_reports(db: Session, project_id: int, today: date):
    reports = [
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=95),
            mileage_or_location="候船大厅",
            image_progress=25.0,
            used_investment=95.0,
            description="候船大厅旧装修拆除完成",
        ),
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=55),
            mileage_or_location="候船大厅及出入口",
            image_progress=60.0,
            used_investment=180.0,
            description="水电管线改造完成，开始内部装修施工",
        ),
        models.ProgressReport(
            project_id=project_id,
            report_date=today - timedelta(days=15),
            mileage_or_location="全部区域",
            image_progress=100.0,
            used_investment=130.0,
            description="工程全部完工，通过竣工验收",
        ),
    ]
    db.add_all(reports)
    db.commit()


def _add_project1_traffic(db: Session, project_id: int, today: date):
    controls = [
        models.TrafficControl(
            project_id=project_id,
            control_type="半幅封闭施工",
            closed_location="环岛北路K0+000 ~ K1+500",
            plan_start_date=today - timedelta(days=60),
            plan_end_date=today + timedelta(days=10),
            detour_arrangement="施工期间保持单向通行，对向车辆经海滨路绕行",
            is_active=True,
        ),
    ]
    db.add_all(controls)
    db.commit()


def _add_project2_traffic(db: Session, project_id: int, today: date):
    controls = [
        models.TrafficControl(
            project_id=project_id,
            control_type="泊位停用",
            closed_location="上岛码头2#泊位",
            plan_start_date=today - timedelta(days=30),
            plan_end_date=today + timedelta(days=30),
            detour_arrangement="2#泊停运期间，客船靠泊调整至1#、3#泊位，发船班次不变",
            is_active=True,
        ),
    ]
    db.add_all(controls)
    db.commit()


def _add_project3_traffic(db: Session, project_id: int, today: date):
    controls = [
        models.TrafficControl(
            project_id=project_id,
            control_type="全封闭施工",
            closed_location="镇区主干道K0+500 ~ K1+200",
            plan_start_date=today - timedelta(days=40),
            plan_end_date=today + timedelta(days=15),
            detour_arrangement="封闭段请绕行环镇街，行人可经临时便道通行",
            is_active=True,
        ),
    ]
    db.add_all(controls)
    db.commit()
