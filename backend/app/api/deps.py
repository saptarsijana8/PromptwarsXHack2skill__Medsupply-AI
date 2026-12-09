from typing import List
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise credentials_exception

    user = (
        db.query(User)
        .options(joinedload(User.facility))
        .filter(User.email == payload["sub"])
        .first()
    )
    if not user or not user.is_active:
        raise credentials_exception
    return user


def require_roles(allowed_roles: List[str]):
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Action requires one of roles: {', '.join(allowed_roles)}",
            )
        return current_user

    return role_checker


NETWORK_WIDE_ROLES = ("admin", "inventory_manager")


def ensure_facility_access(user: User, facility_id: int) -> None:
    """Enforce facility-level write permissions.

    * admin / inventory_manager operate network-wide (they approve cross-facility transfers).
    * facility_staff may only modify inventory belonging to their own assigned facility.
      Staff with no facility assignment cannot modify any facility's inventory.
    """
    if user.role in NETWORK_WIDE_ROLES:
        return
    if user.facility_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is not assigned to a facility; ask an administrator to assign one.",
        )
    if user.facility_id != facility_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only modify inventory that belongs to your own facility.",
        )
