from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AppRelease(Base):
    """Tracks real production & staging releases (Type A OTA, Type B Recommended Full, Type C Mandatory Security)."""

    __tablename__ = "app_releases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    platform: Mapped[str] = mapped_column(String(20), default="android", nullable=False, index=True)
    # android, web, ios
    channel: Mapped[str] = mapped_column(String(20), default="production", nullable=False, index=True)
    # production, staging
    release_type: Mapped[str] = mapped_column(String(30), default="ota_patch", nullable=False)
    # ota_patch, recommended_full, mandatory_security
    version_name: Mapped[str] = mapped_column(String(30), nullable=False)
    version_code: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    patch_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    min_supported_version_code: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    download_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    checksum_sha256: Mapped[str | None] = mapped_column(String(128), nullable=True)
    package_name: Mapped[str] = mapped_column(String(120), default="in.solarcarepro.app", nullable=False)
    release_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    rollout_percent: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)
    # draft, active, paused, rolled_back
    rollback_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AppDeviceStatus(Base):
    """Tracks real device version adoption and update status reported by clients."""

    __tablename__ = "app_device_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    device_id: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    role_name: Mapped[str | None] = mapped_column(String(40), nullable=True)
    platform: Mapped[str] = mapped_column(String(20), default="android", nullable=False)
    installed_version_name: Mapped[str] = mapped_column(String(30), nullable=False)
    installed_version_code: Mapped[int] = mapped_column(Integer, nullable=False)
    installed_patch_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    update_status: Mapped[str] = mapped_column(String(30), default="up_to_date", nullable=False)
    # up_to_date, available, downloading, ready, pending, completed, failed
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    wifi_only_preference: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AppRemoteConfig(Base):
    """Versioned server-driven feature & operational configuration."""

    __tablename__ = "app_remote_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    config_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    feature_flags_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    ota_auto_download: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    wifi_only_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
