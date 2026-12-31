# AgriSense AI — Day 10 Security Audit

Date: 2026-12-31

> [!WARNING]
> **A code review and automated test pass do not guarantee complete security.** Treat this report as a baseline hardening checklist, not a penetration test or production security certification.

## 1. Security Controls Verified & Implemented

| Control Area | Implementation | Status | Evidence |
| --- | --- | --- | --- |
| **HTTP Security Headers (Backend)** | `add_security_headers` middleware in `backend/app/main.py` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(self), camera=()`, `Cache-Control: no-store` on `/api/v1/*` | **VERIFIED** | `test_01_security_headers_present_on_api_responses` + live `curl -si` on `:8000` |
| **HTTP Security Headers (Frontend Hosting)** | `frontend/vercel.json` sets `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` | **CONFIGURED** | Inspected `frontend/vercel.json` (not yet deployed to Vercel) |
| **Rate Limiting** | `SlidingWindowRateLimiter` (`backend/app/core/rate_limit.py`) attached to `/api/v1/crop/recommend`, `/api/v1/disease/predict`, `/api/v1/disease/explain`, `/api/v1/assistant/chat` (`60 req/min/IP` default, `429` + `Retry-After`) | **VERIFIED (unit)** | `test_02_rate_limiter_blocks_excess_requests_with_429` |
| **SQL Injection Protection** | Parameterized SQLAlchemy ORM queries across routes/services | **VERIFIED** | `test_03_sql_injection_payload_handled_safely_by_orm` (`' OR 1=1--` returns `0` rows) |
| **File Upload Validation** | MIME allowlist, `MAX_UPLOAD_SIZE_MB=10`, Pillow decode integrity check, JPEG/PNG format check, decompression-bomb pixel guard (25M px) | **VERIFIED** | `test_04`, `test_05`, `test_05b` in `backend/tests/test_api.py` |
| **Production Config Guards** | `Settings.is_production()`, `Settings.has_weak_jwt_secret()`, `DEBUG` forced off in prod, `ENABLE_API_DOCS` toggles `/docs` & `/redoc`, startup warnings | **VERIFIED** | `test_04_production_weak_secret_detector` |
| **CORS Restrictions** | Explicit `cors_origin_list`, methods `GET`/`POST`/`OPTIONS`, headers `Content-Type`/`Authorization` (no wildcard `*`) | **VERIFIED** | Inspected `backend/app/main.py` |
| **Safe Error Handling** | Global exception handler logs stack traces internally and returns generic `internal_server_error` JSON to clients | **VERIFIED** | Inspected `backend/app/main.py` |
| **Secret Hygiene** | `grep` across `frontend/src`, `backend/app`, `backend/rag` found zero secrets/keys (`model.eval()` in Grad-CAM was the only match to `eval(`); `git ls-files` has zero `.env`, `.db`, `.pt`, or `.joblib` files | **VERIFIED** | `test_05_no_secrets_committed_in_env_examples` + baseline scan |
| **Frontend Link & DOM Safety** | Both `target="_blank"` links (`WeatherPage.tsx:182`, `AssistantPage.tsx:196`) include `rel="noreferrer"`; zero `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `document.write`, `eval(`, `new Function`, or `service_role` strings | **VERIFIED** | `grep` scan on `frontend/src` |
| **API Client Timeout** | `frontend/src/api/client.ts` enforces `timeout: 15000` and safe structured error extraction | **VERIFIED** | Inspected `frontend/src/api/client.ts` |

## 2. Open Security Gaps (Must Address Before Public Multi-User Deployment)

| Severity | Finding | Current State | Recommended Fix |
| --- | --- | --- | --- |
| **HIGH** | **Authentication & User Ownership Scoping Not Implemented** | No `/auth/register`, `/auth/login`, JWT verification middleware, or frontend protected routes. `prediction_logs` are readable globally in dev mode; `auth_scoping` honestly reports `"not_implemented_dev_mode"`. | Implement JWT auth (or Supabase Auth with verified server-side JWT validation), add `owner_id` scoping to `prediction_logs`, and enforce ownership on all history/farm endpoints before exposing real user data publicly. |
| **MEDIUM** | **In-Memory Single-Replica Rate Limiter** | `SlidingWindowRateLimiter` stores per-IP deques in process memory without periodic eviction of inactive IP keys; resets on restart and does not coordinate across replicas. | Use Redis-backed rate limiting (or reverse-proxy rate limits) and periodic bucket eviction for multi-replica production deployments. |
| **MEDIUM** | **Proxy Client IP Handling** | Rate limiter reads `request.client.host`, which behind a reverse proxy (Vercel/HF/Nginx) is the proxy IP unless trusted `X-Forwarded-For` handling is configured. | Configure trusted proxy headers carefully at the ASGI/reverse-proxy layer. |
| **LOW** | **Missing Content-Security-Policy (CSP) Header** | Basic headers (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`) are set, but no CSP header is configured yet on Vercel/FastAPI. | Add a tested CSP allowing only self, deployed API origin, and Open-Meteo domains if called client-side. |
| **LOW** | **Test Suite Writes to Dev SQLite DB** | Running `pytest` against default `Settings` added 3 rows (`prediction_logs` `18` → `21`). | Override `get_db` / `DATABASE_URL` in `conftest.py` to use a temporary SQLite database. |
| **LOW** | **Container Image Not Scanned / Built Locally** | Docker is absent on local macOS, so `Dockerfile` base-image vulnerabilities have not been scanned (e.g., via Trivy/Grype). | Run container build + vulnerability scan in CI before production rollout. |

## 3. Secrets & Git Hygiene Check
- `.env` files are ignored by `.gitignore` and absent from `git ls-files`.
- `.env.example` and `.env.production.example` contain placeholders only (`test_05` passed).
- No Supabase service-role credentials exist anywhere in the codebase.
