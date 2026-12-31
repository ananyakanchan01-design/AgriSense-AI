# AgriSense AI — Day 10 Deployment & Database Backup Guide

Date: 2026-12-31

> [!IMPORTANT]
> Docker is **not installed** on the local macOS development machine (`which docker` → not found). `Dockerfile` and `docker-compose.yml` are prepared as deployment templates and have **not** been built or runtime-tested locally.

## 1. Free-Tier Hosting Reality Check (₹0 Budget)

Always re-check provider pricing/quotas before deploying, as free tiers change frequently.

| Component | Recommended Option | Important Free-Tier Limitations |
| --- | --- | --- |
| **Frontend (React/Vite SPA)** | **Vercel Hobby** (`frontend/vercel.json` included) | Static hosting; non-commercial hobby use; configure `VITE_API_BASE_URL` to your deployed backend URL. |
| **Backend (FastAPI + PyTorch + FAISS)** | **Hugging Face Spaces (Docker Space, free CPU tier)** | Free CPU tier commonly offers higher RAM than 512 MB PaaS tiers (check current quota; typically ~16 GB), sleeps after inactivity, ephemeral local disk unless persistent storage is attached. |
| **Avoid for full ML stack:** | Render Free (512 MB RAM) | Measured ML+RAG `peak_rss_mb` alone is **`443.8 MB`** before FastAPI/Uvicorn/request overhead — **high risk of OOM crashes** on 512 MB RAM containers. |
| **Database (PostgreSQL)** | **Supabase Free** (or local SQLite for single-node dev) | Supabase free projects **pause after 7 days of inactivity** and have storage/connection limits. Do not use a service-role key in frontend code. |

## 2. Deployment Files Created
- [Dockerfile](file:///Users/macsolution/Documents/AgriSense-AI/Dockerfile) — Python 3.11-slim, `libgomp1`, `curl`, CPU-only PyTorch `2.2.2` + torchvision `0.17.2`, `requirements.txt`, non-root `appuser`, `HEALTHCHECK` on `/api/v1/health`.
- [.dockerignore](file:///Users/macsolution/Documents/AgriSense-AI/.dockerignore) — Excludes `.git`, `.venv`, `.env*`, `node_modules`, `dist`, raw/processed datasets, `*.db`, logs, docs, notebooks.
- [docker-compose.yml](file:///Users/macsolution/Documents/AgriSense-AI/docker-compose.yml) — Optional local stack pairing `backend` with `postgres:16-alpine` (consistent `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` env interpolation).
- [.env.production.example](file:///Users/macsolution/Documents/AgriSense-AI/.env.production.example) — Placeholders only (`APP_ENV=production`, `DEBUG=false`, `ENABLE_API_DOCS=false`, explicit `CORS_ORIGINS`, `RATE_LIMIT_ENABLED=true`).
- [vercel.json](file:///Users/macsolution/Documents/AgriSense-AI/frontend/vercel.json) — SPA fallback rewrite to `/index.html` plus `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy` headers.

### Important PostgreSQL Driver Note
`requirements.txt` currently targets local SQLite development and does **not** include `psycopg[binary]`. Before switching `DATABASE_URL` to `postgresql+psycopg://...` in Docker Compose or Supabase/Postgres deployments:
1. Add `psycopg[binary]` to `requirements.txt` (or install it inside `Dockerfile`).
2. Rebuild the container image.
3. Verify connectivity with `GET /api/v1/health` (`"database_connected": true`).

Also note: `storage/models/` and `storage/rag_index/` are excluded from Git. When deploying via Docker or Hugging Face Spaces, mount them as a persistent volume or include/download the real artifacts during deployment.

## 3. Production Environment Checklist
1. Copy `.env.production.example` → `.env` (never commit `.env`).
2. Set `APP_ENV=production`, `DEBUG=false`, `ENABLE_API_DOCS=false`.
3. Generate a strong secret:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   and assign it to `JWT_SECRET_KEY`.
4. Set `CORS_ORIGINS` strictly to your deployed frontend origin(s), e.g., `https://your-frontend.vercel.app` (never `*`).
5. Set `VITE_API_BASE_URL` in Vercel project settings (public variable only — **never** put DB passwords, JWT secrets, or Supabase service-role keys in `VITE_*` variables).
6. Implement Day 11 JWT authentication and ownership scoping **before** exposing private user data on a public URL.

## 4. Optional Docker Compose Commands (When Docker Is Installed)
```bash
# Build and start backend + Postgres (after installing psycopg[binary] and setting strong POSTGRES_PASSWORD)
export POSTGRES_PASSWORD="replace-with-strong-password"
docker compose up --build -d

# Check logs and health
docker compose ps
docker compose logs -f backend
curl http://127.0.0.1:8000/api/v1/health

# Stop services (preserves postgres_data volume)
docker compose down
```

## 5. Database Schema, Backup & Restore Procedure

### Current Schema Summary (`backend/app/database/models.py`)
Tables created automatically on startup via `Base.metadata.create_all(bind=engine)`:
- `prediction_logs` (`id`, `module`, `model_name`, `model_version`, `predicted_label`, `confidence`, `input_summary_json`, `metadata_json`, `created_at`) — currently `18` real rows in `agrisense_dev.db` (`84 KB`).
- `saved_farm_locations` (`id`, `owner_id` nullable, `name`, `country`, `latitude`, `longitude`, `timezone`, `created_at`).
- `weather_snapshots` (`id`, `owner_id` nullable, `latitude`, `longitude`, `lat_bucket`, `lon_bucket`, `observed_hour`, unique `(lat_bucket, lon_bucket, observed_hour)`, weather fields, `raw_payload_json`, `retrieved_at`).
- `agricultural_alerts` (`id`, `snapshot_id` FK `ON DELETE CASCADE`, `owner_id` nullable, coordinates, `rule_id`, `rule_version`, `category`, `severity`, `period`, `measured_value`, `measurement_unit`, `explanation`, `created_at`).

*Note: Alembic migrations are not yet configured; adding Alembic is recommended before modifying production tables.*

### SQLite Backup & Restore (Local Dev)
```bash
# Safe online backup (do not just cp while SQLite is writing)
mkdir -p backups
sqlite3 agrisense_dev.db ".backup 'backups/agrisense_dev_$(date +%Y%m%d_%H%M%S).db'"

# Verify backup integrity
sqlite3 backups/agrisense_dev_YYYYMMDD_HHMMSS.db "PRAGMA integrity_check;"

# Restore (stop backend first!)
cp backups/agrisense_dev_YYYYMMDD_HHMMSS.db agrisense_dev.db
```

### PostgreSQL Backup & Restore (Docker / Supabase)
```bash
# Backup (plain compressed custom format)
pg_dump "$DATABASE_URL" -Fc -f "backups/agrisense_$(date +%Y%m%d_%H%M%S).dump"

# Verify archive contents without modifying DB
pg_restore --list backups/agrisense_YYYYMMDD_HHMMSS.dump

# Restore to target DB (test on a staging DB first!)
pg_restore --clean --if-exists --no-owner -d "$TARGET_DATABASE_URL" backups/agrisense_YYYYMMDD_HHMMSS.dump
```

### Data Retention & Safety Rules
- Never test destructive SQL against production or `agrisense_dev.db`.
- Weather snapshots are deduplicated per `(lat_bucket, lon_bucket, observed_hour)` and have `WEATHER_SNAPSHOT_RETENTION_DAYS=30` configured for periodic pruning.
- Store backups outside the Git repository and encrypt backups containing personal or farm-location data.
