# archi-vite-v2 — Context & Harness Guide

## Stack & Services

- **PostgreSQL 16 + pgvector** (`localhost:5436`, container `archivite_v2_postgres`)
- **Redis 7** (`localhost:6380`, container `archivite_v2_redis`)
- **FastAPI Backend** (`localhost:8001`, `backend/app/infrastructure/api/main.py`)
- **AI Worker** (`backend/app/infrastructure/ai/worker.py`, Redis queue `archivite:ai_jobs`)
- **React 19 + Vite + TypeScript Frontend** (`localhost:5174`, `frontend/src/`)

## Hexagonal Boundaries (`backend/app/`)

- `domain/`: Pure entities (`Tenant`, `User`, `Folder`, `Document`, `WorkflowState`, `WorkflowTransition`, `BackupRecord`, `IntegrationConnection`, `DocumentChunk`, `AuditLog`) and `ValidationError` / `DomainError`. Zero framework imports.
- `application/`: Ports (`ports.py`) and use cases (`auth.py`, `documents.py`, `folders.py`, `integrations.py`, `ai.py`, `workflow.py`, `admin_tools.py`).
- `infrastructure/`: FastAPI routes, SQLAlchemy + `pgvector` repositories, Alembic migrations (`0001`–`0004`), `GoogleDriveAdapter`, `WebDavDmsAdapter`, `RedisJobQueue`, `DeterministicHashEmbedder`.

## gentle-ai Harness Usage

1. Always open Antigravity directly on `C:\Users\4R13L\Documents\Codex\archi-vite-v2` so **Engram** isolates project memory under `archi-vite-v2`.
2. Refresh skill registry when adding project skills: `gentle-ai skill-registry refresh`.
3. Follow ODD/SDD for new features and verify with `docker compose run --rm backend pytest -v` and `npm run build`.
