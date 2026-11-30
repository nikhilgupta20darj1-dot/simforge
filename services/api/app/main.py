"""SimForge jobs API.

POST  /api/v1/jobs        submit a job (validated, saved as 'submitted')
GET   /api/v1/jobs        list jobs, optional ?status=
GET   /api/v1/jobs/{id}   one job
PATCH /api/v1/jobs/{id}   status update from the job agent (queued/running/done/...)
GET   /api/v1/materials   reference materials
GET   /health             liveness + database check
"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from . import models, schemas
from .db import Base, SessionLocal, engine, get_db
from .seed import seed_materials


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)  # Alembic migrations come later
    with SessionLocal() as db:
        seed_materials(db)
    yield


app = FastAPI(title="SimForge API", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # report, don't crash
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"database: {exc}")
    return {"status": "ok"}


@app.get("/api/v1/materials", response_model=list[schemas.MaterialOut])
def list_materials(db: Session = Depends(get_db)):
    return db.scalars(select(models.Material).order_by(models.Material.name)).all()


@app.post("/api/v1/jobs", response_model=schemas.JobOut, status_code=201)
def create_job(job: schemas.JobCreate, db: Session = Depends(get_db)):
    material = job.params.get("material")
    if material is not None:
        found = db.scalar(select(models.Material).where(models.Material.name == material))
        if not found:
            raise HTTPException(422, f"unknown material '{material}'")
    row = models.Job(name=job.name, solver=job.solver, cores=job.cores,
                     status="submitted", spec=job.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@app.get("/api/v1/jobs", response_model=list[schemas.JobOut])
def list_jobs(
    status_: schemas.Status | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = select(models.Job).order_by(models.Job.id.desc()).limit(limit)
    if status_:
        q = q.where(models.Job.status == status_)
    return db.scalars(q).all()


@app.get("/api/v1/jobs/{job_id}", response_model=schemas.JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    row = db.get(models.Job, job_id)
    if not row:
        raise HTTPException(404, "job not found")
    return row


@app.patch("/api/v1/jobs/{job_id}", response_model=schemas.JobOut)
def update_job(job_id: int, upd: schemas.JobUpdate, db: Session = Depends(get_db)):
    row = db.get(models.Job, job_id)
    if not row:
        raise HTTPException(404, "job not found")
    if upd.status != row.status and upd.status not in schemas.TRANSITIONS[row.status]:
        raise HTTPException(409, f"cannot move job from '{row.status}' to '{upd.status}'")
    for field, value in upd.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return row
