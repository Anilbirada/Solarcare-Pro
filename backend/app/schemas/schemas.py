from datetime import date, datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Auth & Settings ----------
class OwnerSetupRequest(BaseModel):
    full_name: str = Field(default="Basavaraj Biradar", min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    company_address: str | None = None
    company_gstin: str | None = None


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str | None = None
    password: str = Field(min_length=8, max_length=128)
    role_name: str = "worker"


class LoginRequest(BaseModel):
    mobile_number: str | None = None
    email: str | None = None
    password: str


class ForgotPasswordRequest(BaseModel):
    mobile_number: str = Field(min_length=7, max_length=30)


class RefreshRequest(BaseModel):
    refresh_token: str


class PasswordResetRequest(BaseModel):
    email: EmailStr
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(ORMModel):
    id: int
    full_name: str
    email: str
    phone: str | None
    role_name: str
    role_display_name: str
    is_active: bool
    employee_id: int | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class BusinessSettingsUpdate(BaseModel):
    company_name: str | None = None
    owner_name: str | None = None
    company_gstin: str | None = None
    company_address: str | None = None
    company_phone: str | None = None
    company_email: str | None = None
    currency_symbol: str | None = None
    currency_code: str | None = None
    timezone: str | None = None
    date_format: str | None = None
    default_cleaning_rate_per_panel: float | None = Field(default=None, gt=0)
    default_working_hours_per_day: float | None = Field(default=None, gt=0, le=24)
    default_working_days_per_month: int | None = Field(default=None, ge=1, le=31)
    default_team_size: int | None = Field(default=None, ge=1)
    default_gst_rate_percent: float | None = Field(default=None, ge=0, le=100)
    invoice_prefix: str | None = None


# ---------- Customers ----------
class CustomerCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=180)
    contact_person: str = Field(min_length=2, max_length=120)
    mobile_number: str = Field(min_length=7, max_length=30)
    email: EmailStr | None = None
    company_address: str | None = None
    billing_address: str | None = None
    gstin: str | None = None
    category: str = "commercial_solar_farm"
    payment_terms: str = "Net 15 Days"
    notes: str | None = None


class CustomerUpdate(BaseModel):
    company_name: str | None = None
    contact_person: str | None = None
    mobile_number: str | None = None
    email: EmailStr | None = None
    company_address: str | None = None
    billing_address: str | None = None
    gstin: str | None = None
    category: str | None = None
    payment_terms: str | None = None
    notes: str | None = None
    is_active: bool | None = None


# ---------- Solar Plants & Sections ----------
class SectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    module_count: int = Field(gt=0)
    module_wattage: int = Field(default=550, gt=0)
    notes: str | None = None


class ModuleInventoryCreate(BaseModel):
    section_id: int | None = None
    manufacturer: str | None = None
    model_number: str | None = None
    wattage: int = Field(gt=0)
    quantity: int = Field(gt=0)
    verified_at_site: bool = True
    verified_date: date | None = None


class SolarPlantCreate(BaseModel):
    customer_id: int
    name: str = Field(min_length=2, max_length=180)
    location: str = Field(min_length=2, max_length=255)
    gps_lat: float | None = None
    gps_lng: float | None = None
    capacity_kw: float = Field(gt=0)
    total_modules: int = Field(gt=0)
    default_module_wattage: int = Field(default=550, gt=0)
    site_contact_person: str | None = None
    site_contact_phone: str | None = None
    access_instructions: str | None = None
    safety_requirements: str | None = None
    cleaning_rate_per_panel: float = Field(default=1.30, gt=0)
    cleaning_frequency: str = "monthly"
    sections: list[SectionCreate] = Field(default_factory=list)


class SolarPlantUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    gps_lat: float | None = None
    gps_lng: float | None = None
    capacity_kw: float | None = Field(default=None, gt=0)
    total_modules: int | None = Field(default=None, gt=0)
    default_module_wattage: int | None = Field(default=None, gt=0)
    site_contact_person: str | None = None
    site_contact_phone: str | None = None
    access_instructions: str | None = None
    safety_requirements: str | None = None
    cleaning_rate_per_panel: float | None = Field(default=None, gt=0)
    cleaning_frequency: str | None = None
    is_active: bool | None = None


# ---------- Contracts ----------
class ContractCreate(BaseModel):
    customer_id: int
    solar_plant_id: int
    contract_type: str = "monthly"
    start_date: date
    expiry_date: date
    cleaning_frequency: str = "monthly"
    contract_price: float = Field(default=0, ge=0)
    rate_per_panel: float = Field(default=1.30, gt=0)
    rate_per_kw: float | None = Field(default=None, ge=0)
    fixed_service_charge: float = Field(default=0, ge=0)
    additional_charges: float = Field(default=0, ge=0)
    gst_percent: float = Field(default=18.0, ge=0, le=100)
    payment_terms: str = "Net 15 Days"
    notes: str | None = None


class ContractUpdate(BaseModel):
    contract_type: str | None = None
    expiry_date: date | None = None
    cleaning_frequency: str | None = None
    contract_price: float | None = None
    rate_per_panel: float | None = None
    fixed_service_charge: float | None = None
    additional_charges: float | None = None
    gst_percent: float | None = None
    payment_terms: str | None = None
    status: str | None = None
    notes: str | None = None


# ---------- Workforce ----------
class EmployeeCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    mobile_number: str = Field(min_length=7, max_length=30)
    address: str | None = None
    joining_date: date
    monthly_salary: float = Field(default=0, ge=0)
    responsibility_role: str
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    user_id: int | None = None


class EmployeeUpdate(BaseModel):
    full_name: str | None = None
    mobile_number: str | None = None
    address: str | None = None
    monthly_salary: float | None = Field(default=None, ge=0)
    responsibility_role: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    is_active: bool | None = None


class TeamMemberAssign(BaseModel):
    employee_id: int
    assigned_role: str


class TeamCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    leader_employee_id: int | None = None
    default_tractor_id: int | None = None
    notes: str | None = None
    members: list[TeamMemberAssign] = Field(default_factory=list)


class AttendanceCreate(BaseModel):
    employee_id: int
    attendance_date: date
    status: str = "present"
    clock_in: datetime | None = None
    clock_out: datetime | None = None
    break_hours: float = Field(default=0, ge=0, le=12)
    working_hours: float = Field(default=8.0, ge=0, le=24)
    overtime_hours: float = Field(default=0, ge=0, le=16)
    gps_lat: float | None = None
    gps_lng: float | None = None
    gps_consent: bool = False
    remarks: str | None = None
    idempotency_key: str | None = None


class LeaveCreate(BaseModel):
    employee_id: int
    start_date: date
    end_date: date
    leave_type: str = "casual"
    reason: str | None = None


# ---------- Cleaning Jobs ----------
class JobCreate(BaseModel):
    customer_id: int
    solar_plant_id: int
    section_id: int | None = None
    contract_id: int | None = None
    team_id: int | None = None
    tractor_id: int | None = None
    scheduled_date: date
    planned_panels: int = Field(gt=0)
    applicable_rate: float | None = Field(default=None, gt=0)
    instructions: str | None = None


class JobStatusUpdate(BaseModel):
    status: str
    cancellation_reason: str | None = None


class JobAssignUpdate(BaseModel):
    team_id: int | None = None
    tractor_id: int | None = None


# ---------- Daily Production & Quality Control ----------
class ProductionCreate(BaseModel):
    job_id: int
    shift_id: int | None = None
    table_id: int | None = None
    cleaning_cycle_id: int | None = None
    employee_ids: list[int] = Field(default_factory=list)
    production_date: date
    start_time: str | None = None
    end_time: str | None = None
    actual_working_hours: float = Field(gt=0, le=24)
    panels_cleaned: int = Field(ge=0)
    panels_inspected: int = Field(default=0, ge=0)
    accepted_panels: int = Field(default=0, ge=0)
    rejected_panels: int = Field(default=0, ge=0)
    reclean_panels: int = Field(default=0, ge=0)
    water_tanks_used: float = Field(default=0, ge=0)
    water_consumption_liters: float = Field(default=0, ge=0)
    downtime_minutes: int = Field(default=0, ge=0)
    delay_reason: str | None = None
    worker_remarks: str | None = None
    idempotency_key: str | None = None


class QualityInspectionCreate(BaseModel):
    job_id: int
    table_id: int | None = None
    cleaning_cycle_id: int | None = None
    shift_id: int | None = None
    inspector_name: str = Field(min_length=2, max_length=120)
    inspection_date: date
    all_panels_cleaned: bool
    dirt_removed: bool
    no_panel_damage: bool
    soft_cleaning_completed: bool
    photos_uploaded: bool
    inspection_completed: bool
    supervisor_approved: bool = False
    accepted_panels: int = Field(ge=0)
    rejected_panels: int = Field(default=0, ge=0)
    reclean_panels: int = Field(default=0, ge=0)
    reclean_required: bool = False
    qci_status: str = "approved"
    remarks: str | None = None
    idempotency_key: str | None = None


# ---------- Tractors & Equipment ----------
class TractorCreate(BaseModel):
    registration_number: str = Field(min_length=3, max_length=40)
    model: str = Field(min_length=2, max_length=120)
    purchase_date: date | None = None
    fuel_type: str = "diesel"
    total_running_hours: float = Field(default=0, ge=0)
    next_service_due_date: date | None = None
    insurance_expiry_date: date | None = None
    status: str = "available"
    notes: str | None = None


class EquipmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: str
    tractor_id: int | None = None
    quantity: int = Field(default=1, ge=1)
    condition: str = "good"
    purchase_date: date | None = None
    purchase_cost: float = Field(default=0, ge=0)
    last_maintenance_date: date | None = None
    notes: str | None = None


class FuelRecordCreate(BaseModel):
    tractor_id: int
    record_date: date
    running_hours: float = Field(default=0, ge=0)
    diesel_liters: float = Field(gt=0)
    cost_amount: float = Field(gt=0)
    odometer_or_hour_meter: float | None = None
    remarks: str | None = None


class MaintenanceRecordCreate(BaseModel):
    tractor_id: int | None = None
    equipment_id: int | None = None
    service_date: date
    service_type: str
    description: str | None = None
    cost_amount: float = Field(default=0, ge=0)
    vendor_name: str | None = None
    next_due_date: date | None = None


# ---------- Billing, Payments & Expenses ----------
class InvoiceGenerateRequest(BaseModel):
    customer_id: int
    solar_plant_id: int | None = None
    contract_id: int | None = None
    job_ids: list[int] = Field(min_length=1)
    billing_cycle: str = "job"
    invoice_date: date
    due_date: date
    additional_charges: float = Field(default=0, ge=0)
    discount_amount: float = Field(default=0, ge=0)
    gst_percent: float | None = Field(default=None, ge=0, le=100)
    is_interstate: bool = False
    notes: str | None = None


class PaymentCreate(BaseModel):
    invoice_id: int
    payment_date: date
    amount: float = Field(gt=0)
    payment_method: str = "bank_transfer"
    reference_number: str | None = None
    notes: str | None = None


class ExpenseCreate(BaseModel):
    expense_date: date
    category: str
    description: str = Field(min_length=2, max_length=255)
    amount: float = Field(gt=0)
    vendor_name: str | None = None
    payment_method: str = "bank_transfer"
    tractor_id: int | None = None
    solar_plant_id: int | None = None
    receipt_url: str | None = None


# ---------- Offline Sync ----------
class OfflineSyncOperation(BaseModel):
    operation_id: str
    entity_type: str  # daily_production, attendance, quality_inspection, job_status
    payload: dict[str, Any]


class OfflineSyncBatchRequest(BaseModel):
    operations: list[OfflineSyncOperation]
