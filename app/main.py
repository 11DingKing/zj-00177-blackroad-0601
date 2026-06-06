from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date

from .database import engine, SessionLocal, Base, get_db
from . import models, schemas, crud
from .models import ProjectCategory, ProjectStatus
from .sample_data import init_sample_data


Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="海岛市政工程进度监控系统",
    description="岛上道路白改黑、上下岛码头改造等民生工程进度与质量监控服务端",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    db = SessionLocal()
    try:
        init_sample_data(db)
    finally:
        db.close()


@app.get("/")
def root():
    return {
        "name": "海岛市政工程进度监控系统",
        "version": "1.0.0",
        "docs": "/docs",
    }


@app.post("/projects", response_model=schemas.Project, summary="新建工程档案")
def create_project(
    project: schemas.ProjectCreate,
    db: Session = Depends(get_db),
):
    if not project.process_nodes:
        default_nodes = crud.generate_default_process_nodes(
            project.plan_start_date, project.plan_end_date
        )
        project.process_nodes = default_nodes

    return crud.create_project(db, project)


@app.get("/projects", response_model=List[schemas.Project], summary="查询工程列表")
def list_projects(
    category: Optional[ProjectCategory] = Query(None, description="工程分类"),
    status: Optional[ProjectStatus] = Query(None, description="工程状态"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    return crud.get_projects(db, category=category, status=status, skip=skip, limit=limit)


@app.get("/projects/{project_id}", response_model=schemas.ProjectWithDetails, summary="获取工程详情")
def get_project(project_id: int, db: Session = Depends(get_db)):
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="工程不存在")
    return project


@app.put("/projects/{project_id}", response_model=schemas.Project, summary="更新工程信息")
def update_project(
    project_id: int,
    project_update: schemas.ProjectUpdate,
    db: Session = Depends(get_db),
):
    project = crud.update_project(db, project_id, project_update)
    if not project:
        raise HTTPException(status_code=404, detail="工程不存在")
    return project


@app.delete("/projects/{project_id}", summary="删除工程档案")
def delete_project(project_id: int, db: Session = Depends(get_db)):
    success = crud.delete_project(db, project_id)
    if not success:
        raise HTTPException(status_code=404, detail="工程不存在")
    return {"message": "删除成功"}


@app.get(
    "/projects/{project_id}/process-nodes",
    response_model=List[schemas.ProcessNode],
    summary="获取工程工序节点",
)
def list_process_nodes(project_id: int, db: Session = Depends(get_db)):
    project = crud.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="工程不存在")
    return crud.get_process_nodes(db, project_id)


@app.put(
    "/process-nodes/{node_id}",
    response_model=schemas.ProcessNode,
    summary="更新工序节点进度（自动顺延工期+拖期预警）",
)
def update_process_node(
    node_id: int,
    node_update: schemas.ProcessNodeUpdate,
    db: Session = Depends(get_db),
):
    node = crud.update_process_node(db, node_id, node_update)
    if not node:
        raise HTTPException(status_code=404, detail="工序节点不存在")
    return node


@app.post(
    "/progress-reports",
    response_model=schemas.ProgressReport,
    summary="填报进度（超概算拦截）",
)
def create_progress_report(
    report: schemas.ProgressReportCreate,
    db: Session = Depends(get_db),
):
    return crud.create_progress_report(db, report)


@app.get(
    "/progress-reports",
    response_model=List[schemas.ProgressReport],
    summary="查询进度填报记录",
)
def list_progress_reports(
    project_id: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    return crud.get_progress_reports(db, project_id=project_id, skip=skip, limit=limit)


@app.post(
    "/traffic-controls",
    response_model=schemas.TrafficControl,
    summary="登记通行管制（自动检查冲突）",
)
def create_traffic_control(
    control: schemas.TrafficControlCreate,
    db: Session = Depends(get_db),
):
    return crud.create_traffic_control(db, control)


@app.get(
    "/traffic-controls",
    response_model=List[schemas.TrafficControl],
    summary="查询通行管制列表",
)
def list_traffic_controls(
    project_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
):
    return crud.get_traffic_controls(
        db, project_id=project_id, is_active=is_active, skip=skip, limit=limit
    )


@app.put(
    "/traffic-controls/{control_id}",
    response_model=schemas.TrafficControl,
    summary="更新通行管制",
)
def update_traffic_control(
    control_id: int,
    control_update: schemas.TrafficControlUpdate,
    db: Session = Depends(get_db),
):
    control = crud.update_traffic_control(db, control_id, control_update)
    if not control:
        raise HTTPException(status_code=404, detail="通行管制记录不存在")
    return control


@app.delete("/traffic-controls/{control_id}", summary="删除通行管制")
def delete_traffic_control(control_id: int, db: Session = Depends(get_db)):
    success = crud.delete_traffic_control(db, control_id)
    if not success:
        raise HTTPException(status_code=404, detail="通行管制记录不存在")
    return {"message": "删除成功"}


@app.get("/statistics", summary="统计分析数据")
def get_statistics(db: Session = Depends(get_db)):
    stats = crud.get_statistics(db)

    delayed_projects_schemas = [
        schemas.Project.model_validate(p) for p in stats["delayed_projects"]
    ]

    return {
        "project_counts_by_category": stats["project_counts_by_category"],
        "total_investment": stats["total_investment"],
        "total_used_investment": stats["total_used_investment"],
        "investment_execution_rate": stats["investment_execution_rate"],
        "total_projects": stats["total_projects"],
        "completed_projects": stats["completed_projects"],
        "on_time_completion_rate": stats["on_time_completion_rate"],
        "in_progress_count": stats["in_progress_count"],
        "progress_distribution": stats["progress_distribution"],
        "delayed_projects": delayed_projects_schemas,
    }
