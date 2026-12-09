from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.security import create_access_token, get_password_hash, verify_password
from app.database.session import get_db
from app.models.models import Facility, User
from app.schemas.schemas import TokenResponse, UserCreate, UserLogin, UserOut, UserUpdate

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        facility_id=user.facility_id,
        facility_name=user.facility.name if user.facility else None,
        is_active=user.is_active,
        notification_preferences=user.notification_preferences,
        created_at=user.created_at,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.facility))
        .filter(User.email == payload.email.lower().strip())
        .first()
    )
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )
    token = create_access_token({"sub": user.email, "role": user.role})
    return TokenResponse(access_token=token, user=_to_user_out(user))


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="Email is already registered")

    if payload.facility_id is not None:
        if not db.query(Facility).filter(Facility.id == payload.facility_id).first():
            raise HTTPException(status_code=404, detail="Selected facility does not exist")

    # Public registration may ONLY create facility_staff accounts. Elevated roles
    # (inventory_manager / admin) can only be granted by an administrator afterwards.
    if payload.role not in (None, "", "facility_staff"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration can only create facility_staff accounts. "
            "Ask an administrator to grant additional roles.",
        )
    safe_role = "facility_staff"
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=get_password_hash(payload.password),
        role=safe_role,
        facility_id=payload.facility_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    user_loaded = db.query(User).options(joinedload(User.facility)).filter(User.id == user.id).first()
    token = create_access_token({"sub": user.email, "role": user.role})
    return TokenResponse(access_token=token, user=_to_user_out(user_loaded))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _to_user_out(current_user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.facility_id is not None and payload.facility_id != current_user.facility_id:
        # Facility assignment drives facility-level permissions, so only administrators may change it.
        if current_user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an administrator can change a facility assignment.",
            )
        if not db.query(Facility).filter(Facility.id == payload.facility_id).first():
            raise HTTPException(status_code=404, detail="Facility not found")
        current_user.facility_id = payload.facility_id
    if payload.notification_preferences is not None:
        current_user.notification_preferences = payload.notification_preferences

    db.commit()
    db.refresh(current_user)
    user_loaded = db.query(User).options(joinedload(User.facility)).filter(User.id == current_user.id).first()
    return _to_user_out(user_loaded)
