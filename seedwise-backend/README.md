# Seedwise backend

FastAPI service for the supplied SQLite seed library. The database is opened in read-only mode. The service does not create tables, import seed data, update records, or save analysis history. Image analysis matches an uploaded file's SHA-256 hash against the existing records; it is a sample lookup, not AI image recognition.

## Run on Windows (PowerShell)

```powershell
cd seedwise-backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn server:app --reload --env-file .env --port 8000
```

`DATABASE_PATH` defaults to `data/seedwise.sqlite3`, relative to this backend. Set it to an absolute path if the unchanged database is stored elsewhere. `CORS_ORIGINS` is a comma-separated list; add the deployed frontend origin before deployment.

## API

- `GET /health`
- `GET /api/seeds?search=&category=&stage=&page=1&limit=20`
- `GET /api/seeds/{seed_id}`
- `GET /api/filters` and `GET /api/metrics`
- `POST /api/analyze` (`multipart/form-data`, `file` field; exact sample-image lookup)
- `GET /api/analyses?page=1&limit=20` and `GET /api/analyses/{analysis_id}` (reads existing history only)
- `GET /docs` (interactive API reference)

Responses use `{data,meta,error}`. Uploads must be JPEG, PNG, WEBP, or AVIF and no larger than 20 MB. Invalid requests return 400; unmatched samples and missing records return 404.

