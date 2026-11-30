from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Solver = Literal["heat2d", "montecarlo", "beam"]
Status = Literal["submitted", "queued", "running", "done", "failed", "cancelled"]

# Which status changes are allowed. Anything else is rejected with 409.
TRANSITIONS: dict[str, set[str]] = {
    "submitted": {"queued", "failed", "cancelled"},
    "queued": {"running", "failed", "cancelled"},
    "running": {"done", "failed", "cancelled"},
    "done": set(),
    "failed": set(),
    "cancelled": set(),
}


class EdgeTemps(BaseModel):
    left: float = Field(25.0, ge=-273.15, le=2000)
    right: float = Field(25.0, ge=-273.15, le=2000)
    top: float = Field(25.0, ge=-273.15, le=2000)
    bottom: float = Field(25.0, ge=-273.15, le=2000)


class Heat2DParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plate_size_mm: float = Field(gt=0, le=2000)
    grid: str = Field(pattern=r"^\d{1,4}x\d{1,4}$")
    material: str
    initial_temp_c: float = Field(25.0, ge=-273.15, le=2000)
    edge_temp_c: EdgeTemps = EdgeTemps()
    time_steps: int = Field(ge=1, le=1_000_000)

    @model_validator(mode="after")
    def _grid_size(self):
        nx, ny = (int(v) for v in self.grid.split("x"))
        if not (3 <= nx <= 4000 and 3 <= ny <= 4000):
            raise ValueError("grid sides must be between 3 and 4000 cells")
        return self


class JobCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9][a-z0-9-]*$")
    solver: Solver
    cores: int = Field(1, ge=1, le=64)
    params: dict
    outputs: list[str] = []

    @model_validator(mode="after")
    def _check_params(self):
        if self.solver == "heat2d":
            self.params = Heat2DParams(**self.params).model_dump()
        return self


class JobUpdate(BaseModel):
    """Sent by the job agent as the job moves through Slurm."""

    status: Status
    slurm_job_id: str | None = None
    runtime_s: float | None = Field(None, ge=0)
    message: str | None = Field(None, max_length=2000)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    solver: str
    cores: int
    status: str
    spec: dict
    slurm_job_id: str | None
    runtime_s: float | None
    message: str | None
    created_at: datetime
    updated_at: datetime


class MaterialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    conductivity_w_mk: float
    diffusivity_m2_s: float
    density_kg_m3: float
    yield_strength_mpa: float
