from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Tractor(Base):
    __tablename__ = "tractors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    registration_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    fuel_type: Mapped[str] = mapped_column(String(30), default="diesel", nullable=False)
    total_running_hours: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    next_service_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    insurance_expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="available", nullable=False)
    # available, in_use, maintenance, retired
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    fuel_records = relationship("FuelRecord", back_populates="tractor", cascade="all, delete-orphan")
    maintenance_records = relationship("MaintenanceRecord", back_populates="tractor")


class Equipment(Base):
    __tablename__ = "equipment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    equipment_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    # water_pressure_pump, hose, sprayer, solar_brush, wiper, soft_cleaning, pipe_connector, accessory
    tractor_id: Mapped[int | None] = mapped_column(ForeignKey("tractors.id", ondelete="SET NULL"), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    condition: Mapped[str] = mapped_column(String(30), default="good", nullable=False)
    # good, fair, needs_repair, replaced
    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    purchase_cost: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    last_maintenance_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FuelRecord(Base):
    __tablename__ = "fuel_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    tractor_id: Mapped[int] = mapped_column(ForeignKey("tractors.id", ondelete="CASCADE"), nullable=False, index=True)
    record_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    running_hours: Mapped[float] = mapped_column(Numeric(6, 2), default=0)
    diesel_liters: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    cost_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    odometer_or_hour_meter: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    tractor = relationship("Tractor", back_populates="fuel_records")


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    tractor_id: Mapped[int | None] = mapped_column(ForeignKey("tractors.id", ondelete="SET NULL"), nullable=True, index=True)
    equipment_id: Mapped[int | None] = mapped_column(ForeignKey("equipment.id", ondelete="SET NULL"), nullable=True, index=True)
    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    service_type: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    vendor_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    next_due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    tractor = relationship("Tractor", back_populates="maintenance_records")
