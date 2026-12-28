from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    contact_person: Mapped[str] = mapped_column(String(120), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[str | None] = mapped_column(String(150), nullable=True)
    company_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    billing_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    gstin: Mapped[str | None] = mapped_column(String(30), nullable=True)
    category: Mapped[str] = mapped_column(String(60), default="commercial_solar_farm", nullable=False)
    payment_terms: Mapped[str] = mapped_column(String(60), default="Net 15 Days", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    solar_plants = relationship("SolarPlant", back_populates="customer")
    contracts = relationship("Contract", back_populates="customer")
    invoices = relationship("Invoice", back_populates="customer")


class SolarPlant(Base):
    __tablename__ = "solar_plants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    plant_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    gps_lat: Mapped[float | None] = mapped_column(Numeric(10, 6), nullable=True)
    gps_lng: Mapped[float | None] = mapped_column(Numeric(10, 6), nullable=True)
    capacity_kw: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    total_modules: Mapped[int] = mapped_column(Integer, nullable=False)
    default_module_wattage: Mapped[int] = mapped_column(Integer, default=550, nullable=False)
    site_contact_person: Mapped[str | None] = mapped_column(String(120), nullable=True)
    site_contact_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    access_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    safety_requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    cleaning_rate_per_panel: Mapped[float] = mapped_column(Numeric(10, 2), default=1.30, nullable=False)
    cleaning_frequency: Mapped[str] = mapped_column(String(50), default="monthly", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    customer = relationship("Customer", back_populates="solar_plants")
    sections = relationship("SolarPlantSection", back_populates="solar_plant", cascade="all, delete-orphan")
    modules = relationship("SolarModule", back_populates="solar_plant", cascade="all, delete-orphan")
    contracts = relationship("Contract", back_populates="solar_plant")


class SolarPlantSection(Base):
    __tablename__ = "solar_plant_sections"
    __table_args__ = (UniqueConstraint("solar_plant_id", "name", name="uq_plant_section_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    solar_plant_id: Mapped[int] = mapped_column(ForeignKey("solar_plants.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)  # e.g., Block A, Block B
    module_count: Mapped[int] = mapped_column(Integer, nullable=False)
    module_wattage: Mapped[int] = mapped_column(Integer, default=550, nullable=False)
    last_cleaned_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    solar_plant = relationship("SolarPlant", back_populates="sections")


class SolarModule(Base):
    """Supports mixed module wattages & verified module inventory per plant/section."""

    __tablename__ = "solar_modules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    solar_plant_id: Mapped[int] = mapped_column(ForeignKey("solar_plants.id", ondelete="CASCADE"), nullable=False, index=True)
    section_id: Mapped[int | None] = mapped_column(ForeignKey("solar_plant_sections.id", ondelete="SET NULL"), nullable=True)
    manufacturer: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    wattage: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    verified_at_site: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    verified_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    solar_plant = relationship("SolarPlant", back_populates="modules")


class Contract(Base):
    __tablename__ = "contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    contract_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    solar_plant_id: Mapped[int] = mapped_column(ForeignKey("solar_plants.id", ondelete="RESTRICT"), nullable=False, index=True)
    contract_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # one_time, weekly, monthly, quarterly, annual_amc, custom
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    cleaning_frequency: Mapped[str] = mapped_column(String(50), nullable=False)
    contract_price: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    rate_per_panel: Mapped[float] = mapped_column(Numeric(10, 2), default=1.30)
    rate_per_kw: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    fixed_service_charge: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    additional_charges: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    gst_percent: Mapped[float] = mapped_column(Numeric(5, 2), default=18.0)
    payment_terms: Mapped[str] = mapped_column(String(80), default="Net 15 Days")
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)
    # draft, active, expiring_soon, expired, terminated
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    customer = relationship("Customer", back_populates="contracts")
    solar_plant = relationship("SolarPlant", back_populates="contracts")
    pricing_tiers = relationship("ContractPricing", back_populates="contract", cascade="all, delete-orphan")


class ContractPricing(Base):
    __tablename__ = "contract_pricing"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    pricing_model: Mapped[str] = mapped_column(String(40), default="per_panel", nullable=False)
    # per_panel, per_kw, fixed_cycle
    min_panels: Mapped[int] = mapped_column(Integer, default=0)
    max_panels: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit_rate: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)

    contract = relationship("Contract", back_populates="pricing_tiers")
