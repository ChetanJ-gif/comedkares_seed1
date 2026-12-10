"""Read-only API for the supplied Seedwise SQLite database."""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from fastapi import FastAPI, File, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DATABASE_PATH", str(ROOT / "data" / "seedwise.sqlite3"))).expanduser()
IMAGES_DIR = ROOT / "data" / "seed_images"
MAX_UPLOAD = 20 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/avif"}

app = FastAPI(title="Seedwise API", version="1.1.0")
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)
app.mount("/media", StaticFiles(directory=IMAGES_DIR, check_dir=False), name="media")


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    """Open the existing database in SQLite read-only mode."""
    if not DB_PATH.is_file():
        raise FileNotFoundError(f"Database file not found: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH.resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def envelope(data: Any = None, meta: dict[str, Any] | None = None,
             error: dict[str, str] | None = None) -> dict[str, Any]:
    return {"data": data, "meta": meta or {}, "error": error}


def seed_json(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"], "common_name": row["common_name"],
        "scientific_name": row["scientific_name"], "category": row["category"],
        "germination_stage": row["germination_stage"],
        "germination_progress_pct": row["germination_progress_pct"],
        "confidence_score": row["confidence_score"],
        "observed_visual_traits": row["observed_visual_traits"],
        "soil_or_substrate_temp_c": row["soil_or_substrate_temp_c"],
        "moisture_and_soaking_tip": row["moisture_and_soaking_tip"],
        "light_and_depth_tip": row["light_and_depth_tip"],
        "troubleshooting_tip": row["troubleshooting_tip"],
        "image_url": f"/media/{Path(row['image_reference']).name}",
    }


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content=envelope(error={
        "code": "INVALID_REQUEST", "message": "One or more request fields are invalid."
    }))


@app.exception_handler(Exception)
async def internal_error(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content=envelope(error={
        "code": "INTERNAL_ERROR", "message": "The request could not be completed."
    }))


@app.get("/health")
def health() -> dict[str, Any]:
    with connection() as db:
        db.execute("SELECT 1").fetchone()
        count = db.execute("SELECT COUNT(*) FROM seeds").fetchone()[0]
    return envelope({"status": "ok", "database": "connected", "seed_records": count})


@app.get("/api/seeds")
def list_seeds(
    search: str | None = Query(None, max_length=100),
    category: str | None = Query(None, max_length=40),
    stage: str | None = Query(None, max_length=40),
    page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
) -> dict[str, Any] | JSONResponse:
    if any(value is not None and not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", value)
           for value in (category, stage)):
        return JSONResponse(status_code=400, content=envelope(error={
            "code": "INVALID_FILTER", "message": "category and stage may contain only letters, numbers, underscores, and hyphens."
        }))
    clauses: list[str] = []
    params: list[Any] = []
    if search and search.strip():
        clauses.append("(common_name LIKE ? OR scientific_name LIKE ? OR observed_visual_traits LIKE ?)")
        params.extend([f"%{search.strip()}%"] * 3)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if stage:
        clauses.append("germination_stage = ?")
        params.append(stage)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with connection() as db:
        total = db.execute("SELECT COUNT(*) FROM seeds" + where, params).fetchone()[0]
        rows = db.execute(
            "SELECT * FROM seeds" + where + " ORDER BY common_name LIMIT ? OFFSET ?",
            [*params, limit, (page - 1) * limit],
        ).fetchall()
    return envelope([seed_json(row) for row in rows], {
        "page": page, "limit": limit, "total": total,
        "pages": (total + limit - 1) // limit,
    })


@app.get("/api/seeds/{seed_id}")
def get_seed(seed_id: str) -> dict[str, Any] | JSONResponse:
    with connection() as db:
        row = db.execute("SELECT * FROM seeds WHERE id = ?", (seed_id,)).fetchone()
    if row is None:
        return JSONResponse(status_code=404, content=envelope(error={
            "code": "SEED_NOT_FOUND", "message": "Seed record not found."
        }))
    return envelope(seed_json(row))


@app.get("/api/filters")
def filters() -> dict[str, Any]:
    with connection() as db:
        categories = [row[0] for row in db.execute("SELECT DISTINCT category FROM seeds ORDER BY category")]
        stages = [row[0] for row in db.execute("SELECT DISTINCT germination_stage FROM seeds ORDER BY germination_stage")]
    return envelope({"categories": categories, "stages": stages})


@app.get("/api/metrics")
def metrics() -> dict[str, Any]:
    with connection() as db:
        row = db.execute(
            "SELECT COUNT(*) total, COUNT(DISTINCT category) categories, "
            "ROUND(AVG(germination_progress_pct),1) avg_progress FROM seeds"
        ).fetchone()
    return envelope(dict(row))


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)) -> dict[str, Any] | JSONResponse:
    if file.content_type not in ALLOWED_TYPES:
        return JSONResponse(status_code=400, content=envelope(error={
            "code": "UNSUPPORTED_MEDIA_TYPE", "message": "Upload a JPEG, PNG, WEBP, or AVIF sample image."
        }))
    content = await file.read(MAX_UPLOAD + 1)
    await file.close()
    if not content or len(content) > MAX_UPLOAD:
        return JSONResponse(status_code=400, content=envelope(error={
            "code": "INVALID_FILE_SIZE", "message": "The image must be non-empty and no larger than 20 MB."
        }))
    digest = hashlib.sha256(content).hexdigest()
    with connection() as db:
        row = db.execute("SELECT * FROM seeds WHERE image_sha256 = ?", (digest,)).fetchone()
    if row is None:
        return JSONResponse(status_code=404, content=envelope(error={
            "code": "SAMPLE_NOT_FOUND", "message": "This image does not match a sample in the seed database."
        }))
    # No history is written: every endpoint leaves the supplied SQLite file untouched.
    return envelope({"id": digest[:16], "seed": seed_json(row)}, {"source": "sqlite", "persistent": False})


@app.get("/api/analyses")
def list_analyses(page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100)) -> dict[str, Any]:
    with connection() as db:
        total = db.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
        rows = db.execute(
            "SELECT a.id,a.created_at,s.* FROM analyses a JOIN seeds s ON s.id=a.seed_id "
            "ORDER BY a.created_at DESC LIMIT ? OFFSET ?", (limit, (page - 1) * limit),
        ).fetchall()
    return envelope([{"id": row["id"], "created_at": row["created_at"], "seed": seed_json(row)} for row in rows], {
        "page": page, "limit": limit, "total": total,
        "pages": (total + limit - 1) // limit,
    })


@app.get("/api/analyses/{analysis_id}")
def get_analysis(analysis_id: str) -> dict[str, Any] | JSONResponse:
    with connection() as db:
        row = db.execute(
            "SELECT a.id,a.created_at,s.* FROM analyses a JOIN seeds s ON s.id=a.seed_id WHERE a.id = ?",
            (analysis_id,),
        ).fetchone()
    if row is None:
        return JSONResponse(status_code=404, content=envelope(error={
            "code": "ANALYSIS_NOT_FOUND", "message": "Analysis record not found."
        }))
    return envelope({"id": row["id"], "created_at": row["created_at"], "seed": seed_json(row)})
