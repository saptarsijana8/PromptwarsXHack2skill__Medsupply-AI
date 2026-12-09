from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.database.seed import seed_database
from app.database.session import get_db
from app.models.models import Facility, Notification, User
from app.schemas.schemas import (
    AdminUserUpdate,
    FacilityOut,
    FacilityUpdate,
    NotificationOut,
    UserOut,
)
from app.services.intelligence_pipeline import run_full_intelligence_pipeline

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("/users", response_model=List[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(["admin"])),
):
    users = db.query(User).options(joinedload(User.facility)).order_by(User.id.asc()).all()
    return [
        UserOut(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            facility_id=u.facility_id,
            facility_name=u.facility.name if u.facility else None,
            is_active=u.is_active,
            notification_preferences=u.notification_preferences,
            created_at=u.created_at,
        )
        for u in users
    ]


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user_role(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    """Admin-only: the ONLY way to grant inventory_manager / admin roles."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Prevent an administrator from locking themselves (and possibly everyone) out.
    if user.id == current_user.id and (
        (payload.role is not None and payload.role != "admin")
        or payload.is_active is False
    ):
        raise HTTPException(
            status_code=400,
            detail="Administrators cannot demote or deactivate their own account.",
        )
    if payload.facility_id is not None and not db.query(Facility).filter(
        Facility.id == payload.facility_id
    ).first():
        raise HTTPException(status_code=404, detail="Facility not found")

    if payload.role is not None:
        user.role = payload.role
    if payload.facility_id is not None:
        user.facility_id = payload.facility_id
    if payload.is_active is not None:
        user.is_active = payload.is_active

    db.commit()
    user_loaded = db.query(User).options(joinedload(User.facility)).filter(User.id == user.id).first()
    return UserOut(
        id=user_loaded.id,
        email=user_loaded.email,
        full_name=user_loaded.full_name,
        role=user_loaded.role,
        facility_id=user_loaded.facility_id,
        facility_name=user_loaded.facility.name if user_loaded.facility else None,
        is_active=user_loaded.is_active,
        notification_preferences=user_loaded.notification_preferences,
        created_at=user_loaded.created_at,
    )


@router.put("/facilities/{facility_id}", response_model=FacilityOut)
def update_facility_info(
    facility_id: int,
    payload: FacilityUpdate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(["admin", "inventory_manager"])),
):
    fac = db.query(Facility).filter(Facility.id == facility_id).first()
    if not fac:
        raise HTTPException(status_code=404, detail="Facility not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(fac, field, value)
    db.commit()
    db.refresh(fac)
    return fac


@router.get("/notifications", response_model=List[NotificationOut])
def list_notifications(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return db.query(Notification).order_by(Notification.created_at.desc()).all()


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    notif = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"status": "ok"}


@router.post("/reset-demo")
def reset_demo_data(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(["admin"])),
):
    # Wiping and re-seeding is a demonstration feature; never allow it on a real deployment.
    if not get_settings().DEMO_MODE:
        raise HTTPException(
            status_code=403,
            detail="Demo dataset reset is only available when DEMO_MODE=true.",
        )
    seed_res = seed_database(db, force_reset=True)
    pipe_res = run_full_intelligence_pipeline(db)
    return {"seed": seed_res, "pipeline": pipe_res}


@router.get("/app-info")
def get_app_info():
    settings = get_settings()
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "ai_mode": "Gemini API + Deterministic Fallback" if settings.GEMINI_API_KEY else "Deterministic Fallback Engine (Configure GEMINI_API_KEY for Gemini)",
        "disclaimer": "Educational and demonstration platform only. All recommendations are simulated proposals requiring human authorization.",
    }
