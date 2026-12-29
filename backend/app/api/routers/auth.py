from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.config import settings
from app.core.database import get_db
from app.core.rbac import ROLE_OWNER
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.auth import BusinessSetting, RefreshToken, Role, User
from app.schemas.schemas import (
    LoginRequest,
    OwnerSetupRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role_name=user.role.name if user.role else "worker",
        role_display_name=user.role.display_name if user.role else "Worker",
        is_active=user.is_active,
        employee_id=user.employee.id if user.employee else None,
    )


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    access_token = create_access_token(
        subject=str(user.id),
        role=user.role.name if user.role else "worker",
        extra={"email": user.email, "name": user.full_name},
    )
    raw_refresh, refresh_hash, expires_at = create_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=refresh_hash, expires_at=expires_at))
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=_user_out(user),
    )


@router.get("/setup-status")
def get_setup_status(db: Session = Depends(get_db)):
    """Checks whether the first-time Business Owner (Super Admin) account has been created."""
    owner_role = db.query(Role).filter(Role.name == ROLE_OWNER).first()
    owner_exists = False
    if owner_role:
        owner_exists = db.query(User).filter(User.role_id == owner_role.id, User.is_active.is_(True)).count() > 0
    cfg = db.query(BusinessSetting).first()
    return {
        "needs_owner_setup": not owner_exists,
        "company_name": cfg.company_name if cfg else "SolarCare Pro",
        "owner_name": cfg.owner_name if cfg else "Basavaraj Biradar",
    }


@router.post("/owner-setup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def complete_owner_setup(payload: OwnerSetupRequest, request: Request, db: Session = Depends(get_db)):
    """One-time secure onboarding for the official business owner (Basavaraj Biradar)."""
    owner_role = db.query(Role).filter(Role.name == ROLE_OWNER).first()
    if not owner_role:
        raise HTTPException(status_code=500, detail="System roles not initialized")

    if db.query(User).filter(User.role_id == owner_role.id, User.is_active.is_(True)).count() > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Business owner account is already configured. Please sign in.",
        )

    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match")

    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email is already registered")

    owner = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        role_id=owner_role.id,
        is_active=True,
    )
    db.add(owner)
    db.flush()

    cfg = db.query(BusinessSetting).first()
    if not cfg:
        cfg = BusinessSetting()
        db.add(cfg)
    cfg.owner_name = owner.full_name
    cfg.company_email = owner.email
    cfg.company_phone = owner.phone
    if payload.company_address:
        cfg.company_address = payload.company_address.strip()
    if payload.company_gstin:
        cfg.company_gstin = payload.company_gstin.strip().upper()

    log_audit(
        db,
        user_id=owner.id,
        action="owner_initial_setup",
        entity_type="user",
        entity_id=owner.id,
        details={"owner_name": owner.full_name, "email": owner.email},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    owner = db.query(User).options(joinedload(User.role), joinedload(User.employee)).filter(User.id == owner.id).first()
    return _issue_tokens(db, owner)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("settings:write")),
):
    """Creates a staff user account. Restricted to Owner / Administrator."""
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered")

    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail=f"Invalid role '{payload.role_name}'")

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    log_audit(
        db,
        user_id=current_user.id,
        action="staff_user_registered",
        entity_type="user",
        entity_id=user.id,
        details={"email": user.email, "role": role.name},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    user = db.query(User).options(joinedload(User.role), joinedload(User.employee)).filter(User.id == user.id).first()
    return _issue_tokens(db, user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.role), joinedload(User.employee))
        .filter(User.email == payload.email.lower())
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    log_audit(
        db,
        user_id=user.id,
        action="user_login",
        entity_type="user",
        entity_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    return _issue_tokens(db, user)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    thash = hash_token(payload.refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == thash, RefreshToken.revoked.is_(False)).first()
    if not rt:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    exp = rt.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        rt.revoked = True
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    rt.revoked = True
    user = db.query(User).options(joinedload(User.role), joinedload(User.employee)).filter(User.id == rt.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User unavailable")
    return _issue_tokens(db, user)


@router.post("/logout")
def logout(payload: RefreshRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    thash = hash_token(payload.refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == thash, RefreshToken.user_id == current_user.id).first()
    if rt:
        rt.revoked = True
    log_audit(db, user_id=current_user.id, action="user_logout", entity_type="user", entity_id=current_user.id)
    db.commit()
    return {"message": "Logged out successfully"}


@router.post("/password-reset")
def reset_password(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="No account found with that email")
    user.password_hash = hash_password(payload.new_password)
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({"revoked": True})
    log_audit(db, user_id=user.id, action="password_reset", entity_type="user", entity_id=user.id)
    db.commit()
    return {"message": "Password updated successfully"}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _user_out(current_user)


@router.get("/roles")
def list_roles(db: Session = Depends(get_db)):
    roles = db.query(Role).order_by(Role.id).all()
    return [{"id": r.id, "name": r.name, "display_name": r.display_name, "description": r.description} for r in roles]
