# Seedwise

Seedwise is a Next.js frontend and a FastAPI backend backed by the supplied SQLite database. The backend reads the database in read-only mode; the project does not migrate, seed, or write to it. The included upload flow performs an exact lookup against the seven sample images rather than AI visual recognition.

## Requirements

- Node.js 20.9 or newer
- Python 3.10 or newer

## Start the backend

In a terminal from this project folder:

```powershell
cd seedwise-backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn server:app --reload --env-file .env --port 8000
```

The backend uses `seedwise-backend/data/seedwise.sqlite3` as-is. No database initialization step is needed. Open http://localhost:8000/docs for the API reference.

## Start the frontend

In a second terminal, from the project folder:

```powershell
cd seedwise-frontend
npm ci
$env:NEXT_PUBLIC_API_URL = "http://localhost:8000"
npm run dev
```

Open http://localhost:3000. For deployment, set `NEXT_PUBLIC_API_URL` to the backend's public URL and set the backend's `CORS_ORIGINS` to the frontend origin.

## Keep the archive small

The ZIP intentionally excludes generated `.next`, `node_modules`, Python virtual environments, bytecode caches, local `.env` secrets, and duplicate copies of the sample images. Recreate dependencies with the commands above.

