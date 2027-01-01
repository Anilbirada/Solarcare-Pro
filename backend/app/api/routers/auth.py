from collections import defaultdict
from datetime import datetime, timedelta, timezone
import time
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.config import settings
from app.core.database import get_db
from app.core.phone import normalize_mobile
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
    ForgotPasswordRequest,
    LoginRequest,
    OwnerSetupRequest,
    PasswordResetRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

# Lightweight in-memory failed-login lockout tracker (5 failures -> 5 min cooldown)
_FAILED_LOGINS: dict[str, list[float]] = defaultdict(list)
_MAX_FAILED_ATTEMPTS = 5
_LOCKOUT_SECONDS = 300


def _check_lockout(key: str) -> None:
    if settings.APP_ENV == "test":
        return
    now = time.time()
    recent = [t for t in _FAILED_LOGINS[key] if now - t < _LOCKOUT_SECONDS]
    _FAILED_LOGINS[key] = recent
    if len(recent) >= _MAX_FAILED_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please try again after 5 minutes.",
        )


def _record_failed_login(key: str) -> None:
    _FAILED_LOGINS[key].append(time.time())


def _clear_failed_login(key: str) -> None:
    _FAILED_LOGINS.pop(key, None)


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
        extra={"email": user.email, "phone": user.phone, "name": user.full_name},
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


def _find_user_by_identifier(db: Session, mobile_number: str | None, email: str | None) -> User | None:
    q = db.query(User).options(joinedload(User.role), joinedload(User.employee))
    if mobile_number and mobile_number.strip():
        raw = mobile_number.strip()
        norm = normalize_mobile(raw)
        if "@" in raw:
            return q.filter(User.email == raw.lower()).first()
        candidates = {raw, norm, f"+91{norm}", f"+91 {norm}", f"91{norm}"}
        matched = q.filter(User.phone.in_(list(candidates))).first()
        if matched:
            return matched
        # Fallback match stripping formatting from stored phone numbers
        if len(norm) == 10:
            for u in q.filter(User.phone.isnot(None)).all():
                if normalize_mobile(u.phone) == norm:
                    return u
        return None
    if email and email.strip():
        return q.filter(User.email == email.strip().lower()).first()
    return None


@router.get("/setup-status")
def get_setup_status(db: Session = Depends(get_db)):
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

    norm_phone = normalize_mobile(payload.phone)
    if len(norm_phone) < 10:
        raise HTTPException(status_code=400, detail="Please enter a valid 10-digit mobile number")

    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email is already registered")

    owner = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        phone=norm_phone,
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
    cfg.company_phone = norm_phone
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
        details={"owner_name": owner.full_name, "phone": norm_phone},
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

    norm_phone = normalize_mobile(payload.phone) if payload.phone else None
    if norm_phone:
        for u in db.query(User).filter(User.phone.isnot(None), User.is_active.is_(True)).all():
            if normalize_mobile(u.phone) == norm_phone:
                raise HTTPException(status_code=409, detail="Mobile number is already registered to another active account")

    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail=f"Invalid role '{payload.role_name}'")

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower(),
        phone=norm_phone,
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
        details={"email": user.email, "phone": norm_phone, "role": role.name},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    user = db.query(User).options(joinedload(User.role), joinedload(User.employee)).filter(User.id == user.id).first()
    return _issue_tokens(db, user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Unified Mobile Number + Password login for Owner, Admin, Manager, and Employee.

    Also accepts email transparently for backward compatibility with older clients.
    """
    raw_id = (payload.mobile_number or payload.email or "").strip()
    if not raw_id:
        raise HTTPException(status_code=400, detail="Mobile number is required")

    lock_key = normalize_mobile(raw_id) if "@" not in raw_id else raw_id.lower()
    _check_lockout(lock_key)

    user = _find_user_by_identifier(db, payload.mobile_number, payload.email)
    if not user or not verify_password(payload.password, user.password_hash):
        _record_failed_login(lock_key)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid mobile number or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated. Contact administrator.")

    _clear_failed_login(lock_key)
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


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest):
    """Generic non-leaking password recovery request response."""
    return {
        "message": "If this mobile number is registered, please contact the business administrator (Basavaraj Biradar) or complete OTP verification to reset your password."
    }


@router.post("/password-reset")
def reset_password(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user:
        raise HTTPException(status_code=404, detail="Unable to reset password with provided details")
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
