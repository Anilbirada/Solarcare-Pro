from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


JOB_STATUS_ORDER = [
    "scheduled",
    "assigned",
    "work_started",
    "in_progress",
    "quality_check",
    "completed",
    "approved",
    "invoiced",
]


class CleaningSchedule(Base):
    __tablename__ = "cleaning_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True)
    solar_plant_id: Mapped[int] = mapped_column(ForeignKey("solar_plants.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id: Mapped[int | None] = mapped_column(ForeignKey("solar_plant_sections.id", ondelete="SET NULL"), nullable=True)
    frequency: Mapped[str] = mapped_column(String(40), default="monthly", nullable=False)
    next_run_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    default_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"), nullable=True)
    default_tractor_id: Mapped[int | None] = mapped_column(ForeignKey("tractors.id", ondelete="SET NULL"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CleaningJob(Base):
    __tablename__ = "cleaning_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    solar_plant_id: Mapped[int] = mapped_column(ForeignKey("solar_plants.id", ondelete="RESTRICT"), nullable=False, index=True)
    section_id: Mapped[int | None] = mapped_column(ForeignKey("solar_plant_sections.id", ondelete="SET NULL"), nullable=True, index=True)
    contract_id: Mapped[int | None] = mapped_column(ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True)
    schedule_id: Mapped[int | None] = mapped_column(ForeignKey("cleaning_schedules.id", ondelete="SET NULL"), nullable=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True)
    tractor_id: Mapped[int | None] = mapped_column(ForeignKey("tractors.id", ondelete="SET NULL"), nullable=True, index=True)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    planned_panels: Mapped[int] = mapped_column(Integer, nullable=False)
    applicable_rate: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="scheduled", nullable=False, index=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    assignments = relationship("JobAssignment", back_populates="job", cascade="all, delete-orphan")
    production_records = relationship("DailyProduction", back_populates="job", cascade="all, delete-orphan")
    inspections = relationship("QualityInspection", back_populates="job", cascade="all, delete-orphan")


class JobAssignment(Base):
    __tablename__ = "job_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("cleaning_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    role_on_job: Mapped[str] = mapped_column(String(80), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job = relationship("CleaningJob", back_populates="assignments")


class DailyProduction(Base):
    __tablename__ = "daily_production"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("cleaning_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    solar_plant_id: Mapped[int] = mapped_column(ForeignKey("solar_plants.id", ondelete="RESTRICT"), nullable=False, index=True)
    section_id: Mapped[int | None] = mapped_column(ForeignKey("solar_plant_sections.id", ondelete="SET NULL"), nullable=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", ondelete="SET NULL"), nullable=True)
    tractor_id: Mapped[int | None] = mapped_column(ForeignKey("tractors.id", ondelete="SET NULL"), nullable=True)
    production_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[str | None] = mapped_column(String(20), nullable=True)
    end_time: Mapped[str | None] = mapped_column(String(20), nullable=True)
    actual_working_hours: Mapped[float] = mapped_column(Numeric(5, 2), default=8.0, nullable=False)
    planned_panels: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    panels_cleaned: Mapped[int] = mapped_column(Integer, nullable=False)
    panels_inspected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    accepted_panels: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_panels: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reclean_panels: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    water_consumption_liters: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    downtime_minutes: Mapped[int] = mapped_column(Integer, default=0)
    delay_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    worker_remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    productivity_panels_per_hour: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    estimated_revenue: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)
    recorded_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job = relationship("CleaningJob", back_populates="production_records")


class QualityInspection(Base):
    __tablename__ = "quality_inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("cleaning_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    inspector_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    inspector_name: Mapped[str] = mapped_column(String(120), nullable=False)
    inspection_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    all_panels_cleaned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dirt_removed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    no_panel_damage: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    soft_cleaning_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    photos_uploaded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    inspection_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    supervisor_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    accepted_panels: Mapped[int] = mapped_column(Integer, nullable=False)
    rejected_panels: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reclean_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job = relationship("CleaningJob", back_populates="inspections")
