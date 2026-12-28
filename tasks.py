"""
Celery tasks for asynchronous OpenSCAD rendering.
"""

import os
import uuid
from pathlib import Path

from celery import Celery

from renderer import render_stl, render_preview

# Redis broker URL (Docker Compose service name: redis)
BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://redis:6379/0")
BACKEND_URL = os.environ.get("CELERY_RESULT_BACKEND", "redis://redis:6379/0")

celery_app = Celery("openscad", broker=BROKER_URL, backend=BACKEND_URL)
celery_app.conf.update(
    task_track_started=True,
    task_time_limit=600,   # 10 min hard limit
    task_soft_time_limit=300,  # 5 min soft limit
    worker_prefetch_multiplier=1,
)


# Same folders as in app.py, in the container as well as in a plain checkout
BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
PREVIEW_DIR = BASE_DIR / "preview"
DESIGNS_DIR = BASE_DIR / "designs"


@celery_app.task(bind=True)
def render_stl_task(self, design_name: str, params: dict) -> dict:
    """
    Asynchronous STL rendering task.
    Updates progress state: STARTED -> SUCCESS / FAILURE
    """
    token = str(uuid.uuid4())[:8]
    output_file = OUTPUT_DIR / f"{design_name}_{token}.stl"
    scad_file = DESIGNS_DIR / f"{design_name}.scad"

    self.update_state(
        state="STARTED",
        meta={"token": token, "design": design_name, "status": "rendering"},
    )

    try:
        render_stl(str(scad_file), params, str(output_file))
    except Exception as exc:
        self.update_state(
            state="FAILURE",
            meta={"token": token, "error": str(exc), "status": "error"},
        )
        raise

    return {
        "token": token,
        "status": "done",
        "download_url": f"/api/download/{token}",
        "stl_url": f"/api/stl/{token}",
        "filename": f"{design_name}_{token}.stl",
    }


@celery_app.task(bind=True)
def render_preview_task(self, design_name: str, params: dict) -> dict:
    """
    Asynchronous PNG preview rendering task.
    """
    token = str(uuid.uuid4())[:8]
    output_file = PREVIEW_DIR / f"{design_name}_{token}.png"
    scad_file = DESIGNS_DIR / f"{design_name}.scad"

    self.update_state(
        state="STARTED",
        meta={"token": token, "design": design_name, "status": "rendering"},
    )

    try:
        render_preview(
            str(scad_file), params, str(output_file), size=(640, 480), timeout=120
        )
    except Exception as exc:
        self.update_state(
            state="FAILURE",
            meta={"token": token, "error": str(exc), "status": "error"},
        )
        raise

    return {
        "token": token,
        "status": "done",
        "preview_url": f"/api/preview/{token}.png",
    }