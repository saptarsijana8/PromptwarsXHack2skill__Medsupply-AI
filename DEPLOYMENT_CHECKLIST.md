# MedSupply AI — Deployment Checklist

## Before starting

- [ ] Docker Engine/Desktop and Docker Compose plugin installed.
- [ ] Copy `.env.example` to `.env` (never commit `.env`).
- [ ] Replace `SECRET_KEY`, `POSTGRES_PASSWORD`, and `SEED_ADMIN_PASSWORD` with unique random values.
- [ ] Set `SEED_ADMIN_EMAIL` to the administrator's email.
- [ ] Set `NEXT_PUBLIC_API_URL` to the API URL reachable from the visitor's browser, ending in `/api/v1`.
- [ ] Set `CORS_ORIGINS` to the exact frontend origin.
- [ ] For public hosting, use HTTPS and a reverse proxy/load balancer; do not expose PostgreSQL.
- [ ] Keep `DEMO_MODE=false` for public deployment.

## First deployment

```bash
docker compose up -d --build db backend
docker compose run --rm backend python seed_db.py
docker compose up -d --build frontend
docker compose ps
```

Open the frontend URL and verify `/health` on the API. Sign in with the administrator email/password configured in `.env`. Once the administrator account is created, remove `SEED_ADMIN_PASSWORD` from `.env` and recreate the backend container:

```bash
docker compose up -d --force-recreate backend
```

## Before sharing publicly

- [ ] Verify login, registration, role restrictions, inventory CRUD, expiry, predictions, redistribution, procurement, reports, simulation, and AI Insights.
- [ ] Confirm the frontend is built with the correct public API URL. Changing `NEXT_PUBLIC_API_URL` requires rebuilding the frontend image.
- [ ] Confirm the CORS origin matches the deployed frontend origin exactly.
- [ ] Configure TLS, backups, monitoring, and host-level firewall rules.
- [ ] Confirm no demo accounts or demo data are enabled.
- [ ] Review the educational/simulated-data disclaimer. This is not a clinical decision-support or live procurement system.

## Important

The project creates its initial SQLAlchemy schema with `Base.metadata.create_all()`; Alembic migration scripts are not currently supplied. Treat schema upgrades to an existing production database as a planned migration task and take a backup first. The project uses simulated facility and workflow data and should be presented as a demonstration, not a live healthcare deployment.
