from datetime import date
from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.config import settings
from app.core.database import get_db
from app.models.auth import User
from app.models.media import MediaLibrary, Photograph

router = APIRouter(prefix="/api/v1/media", tags=["Media Library & Photos"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".webm", ".pdf"}


@router.get("/library")
def list_media_library(
    placement: str | None = None,
    active_only: bool = True,
    db: Session = Depends(get_db),
):
    today = date.today()
    q = db.query(MediaLibrary)
    if placement:
        q = q.filter(MediaLibrary.placement == placement)
    if active_only:
        q = q.filter(MediaLibrary.is_active.is_(True))
    rows = q.order_by(MediaLibrary.sort_order.asc(), MediaLibrary.created_at.desc()).all()
    results = []
    for m in rows:
        if active_only:
            if m.display_start_date and m.display_start_date > today:
                continue
            if m.display_end_date and m.display_end_date < today:
                continue
        results.append(
            {
                "id": m.id,
                "title": m.title,
                "media_type": m.media_type,
                "placement": m.placement,
                "file_url": m.file_url,
                "thumbnail_url": m.thumbnail_url,
                "description": m.description,
                "display_start_date": m.display_start_date.isoformat() if m.display_start_date else None,
                "display_end_date": m.display_end_date.isoformat() if m.display_end_date else None,
                "is_active": m.is_active,
                "sort_order": m.sort_order,
            }
        )
    return results


@router.post("/library/upload", status_code=status.HTTP_201_CREATED)
async def upload_media_asset(
    title: str = Form(...),
    placement: str = Form("dashboard_banner"),
    description: str | None = Form(None),
    display_start_date: date | None = Form(None),
    display_end_date: date | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("media:write")),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'")

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit")

    fname = f"{uuid.uuid4().hex}{ext}"
    dest = settings.upload_path / "media" / fname
    dest.write_bytes(content)

    media_type = "video" if ext in (".mp4", ".webm") else "image"
    file_url = f"/uploads/media/{fname}"

    item = MediaLibrary(
        title=title.strip(),
        media_type=media_type,
        placement=placement,
        file_url=file_url,
        thumbnail_url=file_url if media_type == "image" else None,
        description=description,
        display_start_date=display_start_date,
        display_end_date=display_end_date,
        is_active=True,
        uploaded_by_user_id=current_user.id,
    )
    db.add(item)
    db.flush()
    log_audit(db, user_id=current_user.id, action="upload_media", entity_type="media_library", entity_id=item.id)
    db.commit()
    db.refresh(item)
    return {"id": item.id, "title": item.title, "media_type": item.media_type, "file_url": item.file_url}


@router.patch("/library/{media_id}/toggle")
def toggle_media_active(
    media_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("media:write")),
):
    m = db.query(MediaLibrary).filter(MediaLibrary.id == media_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Media item not found")
    m.is_active = not m.is_active
    log_audit(db, user_id=current_user.id, action="toggle_media", entity_type="media_library", entity_id=m.id, details={"is_active": m.is_active})
    db.commit()
    return {"id": m.id, "is_active": m.is_active}


@router.post("/photos/upload", status_code=status.HTTP_201_CREATED)
async def upload_field_photo(
    entity_type: str = Form(...),
    entity_id: int = Form(...),
    photo_stage: str = Form("after"),
    caption: str | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=400, detail="Only JPG, PNG, and WEBP photos are allowed")
    content = await file.read()
    fname = f"{uuid.uuid4().hex}{ext}"
    dest = settings.upload_path / "photos" / fname
    dest.write_bytes(content)

    photo = Photograph(
        entity_type=entity_type,
        entity_id=entity_id,
        photo_stage=photo_stage,
        caption=caption,
        file_url=f"/uploads/photos/{fname}",
        uploaded_by_user_id=current_user.id,
    )
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return {"id": photo.id, "file_url": photo.file_url, "photo_stage": photo.photo_stage}
