from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, dashboard, intelligence, inventory, reports, simulation, settings as settings_routes
from app.core.config import get_settings
from app.database.seed import seed_database
from app.database.session import Base, SessionLocal, engine
from app.services.intelligence_pipeline import run_full_intelligence_pipeline

app_settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    # Only auto-seed the simulated demo network (and its published demo accounts) in DEMO_MODE.
    # Non-demo deployments seed explicitly with `python seed_db.py`.
    if app_settings.DEMO_MODE:
        db = SessionLocal()
        try:
            res = seed_database(db, force_reset=False)
            if res.get("status") == "seeded":
                run_full_intelligence_pipeline(db)
        finally:
            db.close()
    yield


app = FastAPI(
    title=app_settings.APP_NAME,
    version=app_settings.APP_VERSION,
    description="AI-Powered Medicine Supply Intelligence & Predictive Redistribution Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=app_settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

prefix = app_settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(dashboard.router, prefix=prefix)
app.include_router(inventory.router, prefix=prefix)
app.include_router(intelligence.router, prefix=prefix)
app.include_router(reports.router, prefix=prefix)
app.include_router(settings_routes.router, prefix=prefix)
app.include_router(simulation.router, prefix=prefix)


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": app_settings.APP_NAME, "version": app_settings.APP_VERSION}
