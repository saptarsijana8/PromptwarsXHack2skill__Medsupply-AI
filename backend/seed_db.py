import sys
from app.core.config import get_settings
from app.database.seed import seed_database
from app.database.session import Base, SessionLocal, engine
from app.services.intelligence_pipeline import run_full_intelligence_pipeline


def main():
    force = "--reset" in sys.argv
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_res = seed_database(db, force_reset=force)
        pipe_res = run_full_intelligence_pipeline(db)
        print("Seed result:", seed_res)
        if not get_settings().DEMO_MODE:
            print(
                "NOTE: DEMO_MODE is off, so no demo accounts were created. Set SEED_ADMIN_EMAIL and "
                "SEED_ADMIN_PASSWORD in backend/.env and re-run with --reset to create the first administrator."
            )
        print("Pipeline result:", pipe_res)
    finally:
        db.close()


if __name__ == "__main__":
    main()
