import os
import sys
import tempfile
from pathlib import Path

import pytest

# Point the app at a throwaway SQLite file BEFORE it is imported.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:  # runs startup: create tables + seed
        yield c


@pytest.fixture
def heat_job():
    return {
        "name": "brake-disc-cooling",
        "solver": "heat2d",
        "cores": 4,
        "params": {
            "plate_size_mm": 120,
            "grid": "200x200",
            "material": "steel",
            "edge_temp_c": {"left": 300, "right": 25, "top": 25, "bottom": 25},
            "time_steps": 20000,
        },
        "outputs": ["heatmap.png", "temps.csv"],
    }
