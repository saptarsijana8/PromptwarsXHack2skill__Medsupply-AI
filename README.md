# MedSupply AI
### AI-Powered Medicine Supply Intelligence & Predictive Redistribution Platform

MedSupply AI is a full-stack healthcare supply-chain intelligence platform designed to prevent essential medicine stockouts, detect batches approaching expiry, identify transferable surplus inventory across facilities, and recommend intelligent inter-facility redistribution and procurement proposals.

> [!IMPORTANT]
> **Educational & Demonstration Disclaimer:** MedSupply AI is an educational and portfolio demonstration platform using simulated healthcare network data. It does **not** make clinical decisions, issue prescriptions, authorize real medicine transfers, or execute real procurement orders. All AI and algorithmic recommendations remain proposals requiring human authorization.

---

## Problem Statement

Healthcare networks frequently experience simultaneous **medicine stockouts** at high-demand hospitals and **expiry wastage** at neighboring facilities holding surplus stock. Without unified batch-level visibility, demand forecasting, and safe redistribution matching, critical medicines expire unused while patients elsewhere face shortages.

## Key Features

- **Command Center Dashboard:** Live KPIs, 14-day predictive stockout forecast curves, interactive Leaflet facility health map (Green/Orange/Red markers), AI decision feed, inventory & expiry summary, redistribution preview, and expected network impact.
- **Batch-Aware Inventory Management:** Full CRUD for facility-specific medicine batches, stock adjustments, stock movement audit history, search, and multi-criteria filtering.
- **Predictive Stockout Intelligence:** Combines Weighted Moving Average (7-day / 14-day) and `scikit-learn` Linear Regression demand trends over 75 days of consumption history to estimate days remaining, stockout dates, risk levels (`Critical`, `High`, `Moderate`, `Healthy`), and confidence scores.
- **Medicine Expiry Intelligence:** Classifies batches into `Already Expired`, `Expiring within 7 days`, `Expiring within 30 days`, `Expiring within 60 days`, and `Safe`, flags projected unconsumed waste, and strictly blocks expired stock from redistribution.
- **Smart Resource Redistribution Engine:** 8-step matching algorithm that pairs shortage-risk facilities with nearby non-expired surplus hubs, protects source safety floors, computes Haversine distance & transit ETA, and supports human-in-the-loop approval workflows.
- **Intelligent Procurement Planning:** Calculates suggested reorder quantities from 30-day forecasted demand, safety stock, supplier lead times, and incoming transfers.
- **AI Decision Intelligence:** Natural-language Q&A grounded strictly in live backend database records via **Gemini API**, with an automatic **Deterministic Fallback Engine** when `GEMINI_API_KEY` is not configured.
- **Reports & Analytics:** Facility comparisons, stockout risk, expiry, redistribution, and procurement reports with **CSV export** and **print-friendly** layouts.
- **What-If Simulation:** Interactive page to model increased consumption, unexpected stock loss and delayed procurement. Stockout predictions and redistribution recommendations are recalculated with the real engines on a temporary copy of the data, compared with the original, clearly tagged *Simulated*, and resettable. The original dataset is never modified.
- **Role-Based Access Control (RBAC):** Backend-enforced roles (`admin`, `inventory_manager`, `facility_staff`) with JWT authentication. Public sign-up only creates `facility_staff`; only administrators grant `inventory_manager`/`admin`; facility staff can only change inventory of their own facility.

---

## Technology Stack

- **Frontend:** Next.js 15 (App Router), TypeScript, Tailwind CSS, Lucide React, Recharts, React Leaflet
- **Backend:** Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic
- **Database:** SQLite (local development default) / PostgreSQL & Supabase compatible via `DATABASE_URL`
- **AI & Forecasting:** Pandas, NumPy, Scikit-learn, Google Gemini API (`google-genai`) + Deterministic Fallback Engine

---

## Architecture

```text
Next.js App Router (Frontend :3000)
        │  REST API (JWT Bearer Auth)
        ▼
FastAPI Application (Backend :8000)
  ├── Auth & RBAC Middleware (JWT + Role Checks)
  ├── Inventory & Audit Service
  ├── Stockout Prediction Engine (WMA + LinearRegression)
  ├── Expiry & Waste Intelligence Service
  ├── Smart Redistribution Matching Engine (8-Step)
  ├── Procurement Planning Service
  ├── AI Decision Intelligence (Gemini API + Deterministic Fallback)
  └── CSV Reports & Analytics
        │  SQLAlchemy ORM
        ▼
Relational Database (SQLite / PostgreSQL)
```

---

## Database Structure

12 relational tables with foreign-key constraints and non-negative quantity checks:
1. `users` — Accounts, hashed passwords, RBAC roles, facility assignment, notification preferences
2. `facilities` — 5 regional healthcare facilities with lat/lon coordinates
3. `suppliers` — Medicine suppliers, lead times, reliability scores
4. `medicines` — Essential medicine catalog (SKU, category, unit price, storage conditions)
5. `inventory_batches` — Facility- and batch-specific stock, thresholds, mfg/expiry dates
6. `stock_movements` — Audit trail of every quantity adjustment
7. `consumption_history` — Daily historical dispensing records (75 days seeded)
8. `prediction_results` — Calculated demand forecasts, days remaining, risk levels
9. `redistribution_proposals` — Matched surplus-to-deficit transfer proposals
10. `procurement_orders` — Suggested supplier reorder proposals
11. `notifications` — System-generated critical stockout, expiry, and redistribution alerts
12. `simulation_adjustments` — Per-user what-if changes used by Simulation Mode (the operational tables are never altered by simulations)

---

## How Predictions & Redistribution Work

- **Stockout Prediction:** Excludes expired batches from usable stock. When ≥14 days of consumption history exist, blends a 14-day Weighted Moving Average (65% recent 7d, 35% prior 7d) with a `LinearRegression` trend over the last 30 days. Confidence is bounded (`0.58–0.92`) based on demand variance.
- **Redistribution Matching:** Identifies `Critical`/`High`/`Moderate` destinations, searches other facilities for the same medicine with expiry > 14 days away, protects the source facility's safety floor (`max(min_threshold, 7 * daily_demand)`), ranks candidates by Haversine distance, and generates a `pending` proposal requiring manager/admin review.

---

## Local Setup & Running

Requirements: Python 3.11+, Node.js 20+.

### 1. Backend (FastAPI) — run everything from `backend/`

```bash
cd backend
python -m venv .venv
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
# macOS/Linux:           source .venv/bin/activate

pip install -r requirements.txt

# create your local config (git-ignored). Windows: copy .env.example .env
cp .env.example .env

uvicorn app.main:app --reload --port 8000
```

`backend/.env` is read from the backend folder no matter where the server is started. The template ships with `DEMO_MODE=true`, so on first start the server creates `medsupply.db`, seeds the simulated network and the demo accounts. To (re)seed manually: `python seed_db.py --reset`.

API docs: http://localhost:8000/docs

### 2. Frontend (Next.js)

```bash
cd frontend
cp .env.local.example .env.local   # Windows: copy .env.local.example .env.local
npm install
npm run dev
```

Open http://localhost:3000.

### 3. Configuration reference

| Where | Variable | Purpose |
| :--- | :--- | :--- |
| `backend/.env` | `DEMO_MODE` | `true`: auto-seed demo data + published demo accounts, enable admin demo reset, allow a blank `SECRET_KEY`. `false`: production-style (see below). Default when unset: `false`. |
| `backend/.env` | `SECRET_KEY` | JWT signing secret. **Required (>= 32 random chars) when `DEMO_MODE=false`; the server refuses to start otherwise.** Generate: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `backend/.env` | `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional Gemini for AI Insights; blank = deterministic fallback. Backend only. |
| `backend/.env` | `DATABASE_URL` | Default `sqlite:///./medsupply.db` (relative to `backend/`); PostgreSQL supported. |
| `backend/.env` | `CORS_ORIGINS` | Allowed browser origins. |
| `backend/.env` | `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` | Non-demo only: create the first administrator when running `python seed_db.py --reset`. |
| `frontend/.env.local` | `NEXT_PUBLIC_API_URL` | Backend API base URL (default `http://localhost:8000/api/v1`). Public value, never put secrets here. |

**Secrets:** the Gemini key and signing secret exist only in `backend/.env`. The frontend contains no secrets (an automated test checks this), and `.env`/`.env.local` files are git-ignored; only the `*.example` templates are committed.

### 4. Non-demo (production-style) deployment

Set `DEMO_MODE=false` and a strong `SECRET_KEY`. In this mode nothing is auto-seeded, the published demo accounts do not exist, and the demo reset endpoint returns 403. Create the first administrator with `SEED_ADMIN_EMAIL`/`SEED_ADMIN_PASSWORD` + `python seed_db.py --reset` (note: `--reset` replaces existing data), then remove those two variables.

### 5. Docker Compose deployment

Docker Compose is configured for **production-style mode by default**. It does not publish demo accounts or seed demo data. The frontend API URL is embedded at build time and must be reachable from each user's browser.

1. Install Docker Desktop (Windows/macOS) or Docker Engine + the Compose plugin (Linux).
2. Copy the root template and edit it:

   ```bash
   cp .env.example .env
   ```

   On Windows PowerShell use `Copy-Item .env.example .env`.
3. Generate two different random secrets. For example, run `python -c "import secrets; print(secrets.token_urlsafe(48))"` twice. Put one in `SECRET_KEY` and the other in `POSTGRES_PASSWORD`. Set a unique strong `SEED_ADMIN_PASSWORD` and your administrator email. Never reuse the example placeholders.
4. Set `NEXT_PUBLIC_API_URL` to the public API address plus `/api/v1` (for a local demo, `http://localhost:8000/api/v1`). Set `CORS_ORIGINS` to the exact frontend origin (for local use, `http://localhost:3000`; for hosting, use your HTTPS domain). Do not include a trailing slash in the origin.
5. Start the database and API, then seed the initial network and administrator once:

   ```bash
   docker compose up -d --build db backend
   docker compose run --rm backend python seed_db.py
   docker compose up -d --build frontend
   docker compose ps
   ```

   The seed command creates the initial simulated facilities/catalog and the administrator configured by `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD`. In non-demo mode no public demo accounts are created. After confirming the administrator can sign in, remove `SEED_ADMIN_PASSWORD` from `.env` and restart the backend (`docker compose up -d --force-recreate backend`). Keep the admin email if desired; the password is only used during initial seeding.
6. Open `http://localhost:3000`. Check API health at `http://localhost:8000/health`.

Useful commands:

```bash
docker compose logs -f backend
docker compose down                 # preserves the database volume
docker compose down -v              # DELETES the database volume and all stored data
```

**Public hosting:** put the frontend and API behind HTTPS using your hosting provider's reverse proxy/load balancer. Set `NEXT_PUBLIC_API_URL` to the externally reachable HTTPS API URL and rebuild the frontend after changing it. Set `CORS_ORIGINS` to the frontend's HTTPS origin. Do not expose PostgreSQL publicly. Restrict port 8000 to your reverse proxy where possible (set `API_BIND_ADDRESS=127.0.0.1` when the proxy runs on the same host). Configure persistent storage/backups for the PostgreSQL volume. Use platform-managed secrets rather than committing `.env`.

For a local-only demo with the published sample accounts, explicitly set `DEMO_MODE=true` in `.env`; never expose demo mode to the public internet. The Compose setup now has database/API health checks, a non-root backend container, and a persistent PostgreSQL volume.

---

## Roles & Permissions

| Capability | Facility Staff | Inventory Manager | Administrator |
| :--- | :---: | :---: | :---: |
| Self-register publicly | yes (only role available) | no | no |
| View dashboards, predictions, reports, run simulations | yes | yes | yes |
| Add / edit / adjust stock | own facility only | any facility | any facility |
| Delete batches | no | yes | yes |
| Approve / reject / complete redistribution & procurement | no | yes | yes |
| Assign roles, change facility assignments, deactivate users | no | no | yes |
| Reset demo dataset | no | no | yes (`DEMO_MODE` only) |

Registration requests asking for any role other than `facility_staff` are refused (HTTP 403). Review actions follow `pending -> approved/rejected`, `approved -> completed/rejected`; final states cannot be reopened (HTTP 409).

## Simulation Mode

Open **Simulation** in the sidebar. Add one or more changes (scope: a facility and/or medicine, or the whole network):

- **Increased consumption** (+% daily demand), **Unexpected stock reduction** (-% of usable stock), **Delayed procurement** (+days of supplier lead time; pairs that would run out before delayed resupply arrives are escalated to at least High risk).
- Stockout predictions, redistribution recommendations and procurement quantities are recomputed by the real engines and shown next to the original values. Simulated rows are tagged **Simulated**; redistribution rows are marked new / changed / removed.
- **Reset simulated dataset** discards all changes. Each user has their own scenario.
- The simulation runs on a temporary in-memory copy; inventory, history, predictions, proposals and orders in the real database are never written. Only the list of what-if changes is stored (table `simulation_adjustments`).

---

## Demo Credentials (seeded accounts, `DEMO_MODE=true` only)

| Role | Email | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@medsupply.ai` | `Admin@2026` | Full access, user role management, demo dataset reset |
| **Inventory Manager** | `manager@medsupply.ai` | `Manager@2026` | Inventory CRUD (all facilities), approve/reject redistributions & procurement |
| **Facility Staff** | `staff@medsupply.ai` | `Staff@2026` | View dashboards/reports, add/adjust stock for Facility A only (cannot approve/delete) |

---

## Testing

### Backend Automated Tests
```bash
cd backend
python -m pytest -v
```
Tests use an isolated temporary SQLite database in demo mode (they never touch `medsupply.db` or your `.env`) and cover facility-level permissions, registration role restrictions, role assignment, approval permissions, redistribution safety-stock protection, expired-batch exclusion, duplicate pending-transfer prevention, simulation recalculation/isolation/reset, and environment configuration.

### Frontend Production Build
```bash
cd frontend
npm run build
```

---

## Known Limitations

- **Simulated Network & Workflows:** Facility coordinates, consumption history, transit ETAs, and approval states (`approved`, `completed`) are simulated for demonstration.
- **Forecasting Scope:** Uses a transparent statistical + linear trend baseline rather than deep seasonal/epidemic models; confidence scores reflect historical variance only.
- **Facility self-assignment:** a new account picks its facility at sign-up (unverified); afterwards only an administrator can change it.
- **Migrations:** the schema is created with `create_all`; Alembic is configured but has no migration scripts. An existing database from an earlier version gets the new `simulation_adjustments` table automatically, but the new partial unique index on pending transfers only exists on freshly created databases.
- **Gemini API Optionality:** Without `GEMINI_API_KEY`, the AI Insights page uses the built-in deterministic fallback engine.
