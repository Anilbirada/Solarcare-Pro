from datetime import date, datetime, timezone
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class SalaryAdvance(Base):
    """Tracks employee money/salary advances with strict double-deduction protection."""

    __tablename__ = "salary_advances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    advance_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    deducted_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), default="cash", nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    repayment_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    # pending, partially_deducted, deducted, repaid
    recorded_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PayrollPeriod(Base):
    __tablename__ = "payroll_periods"
    __table_args__ = (UniqueConstraint("year", "month", name="uq_payroll_year_month"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    period_label: Mapped[str] = mapped_column(String(40), nullable=False)  # e.g., January 2027
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)
    # draft, approved, locked, reopened
    total_gross: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    total_advances_deducted: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    total_other_deductions: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    total_net_payable: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    total_paid: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    reopen_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    records = relationship("PayrollRecord", back_populates="period", cascade="all, delete-orphan")


class PayrollRecord(Base):
    __tablename__ = "payroll_records"
    __table_args__ = (UniqueConstraint("payroll_period_id", "employee_id", name="uq_payroll_period_employee"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    payroll_period_id: Mapped[int] = mapped_column(ForeignKey("payroll_periods.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    salary_type: Mapped[str] = mapped_column(String(30), default="fixed_monthly", nullable=False)
    base_rate: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    scheduled_shifts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attended_shifts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    morning_shifts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    evening_shifts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    absent_shifts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    leave_shifts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    working_hours: Mapped[float] = mapped_column(Numeric(8, 2), default=0, nullable=False)
    overtime_hours: Mapped[float] = mapped_column(Numeric(8, 2), default=0, nullable=False)
    basic_earnings: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    overtime_earnings: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    allowances: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    gross_salary: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    advance_deduction: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    other_deductions: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    net_payable: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    amount_paid: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    balance_due: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    payment_status: Mapped[str] = mapped_column(String(30), default="unpaid", nullable=False)
    # unpaid, partial, paid
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    period = relationship("PayrollPeriod", back_populates="records")
    items = relationship("PayrollItem", back_populates="record", cascade="all, delete-orphan")
    payments = relationship("SalaryPayment", back_populates="record", cascade="all, delete-orphan")


class PayrollItem(Base):
    __tablename__ = "payroll_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payroll_record_id: Mapped[int] = mapped_column(ForeignKey("payroll_records.id", ondelete="CASCADE"), nullable=False, index=True)
    item_type: Mapped[str] = mapped_column(String(30), nullable=False)  # earning, allowance, advance_deduction, deduction
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    reference_advance_id: Mapped[int | None] = mapped_column(ForeignKey("salary_advances.id", ondelete="SET NULL"), nullable=True)

    record = relationship("PayrollRecord", back_populates="items")


class SalaryPayment(Base):
    __tablename__ = "salary_payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    payroll_record_id: Mapped[int] = mapped_column(ForeignKey("payroll_records.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(40), default="bank_transfer", nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    record = relationship("PayrollRecord", back_populates="payments")


class Payslip(Base):
    __tablename__ = "payslips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    payroll_record_id: Mapped[int] = mapped_column(ForeignKey("payroll_records.id", ondelete="CASCADE"), unique=True, nullable=False)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False, index=True)
    payslip_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    generated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    shared_via_whatsapp: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
