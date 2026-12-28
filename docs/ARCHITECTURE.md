# SolarCare Pro — System Architecture & Design Specification

## 1. Engineering Organization & Ownership
- **CTO / Solution Architect**: Monorepo architecture (`backend/`, `web/`, `mobile_flutter/`, `deploy/`, `docs/`), API contracts, offline conflict resolution, security boundaries.
- **Product & Business Analysis**: Commercial ground-mounted solar farm cleaning lifecycle — Customer → Solar Plant & Blocks → Contract → Job Scheduling → Team & Tractor Assignment → Daily Production → Quality Control → Invoicing → Payment Collection → P&L & Analytics.
- **UI/UX Design System**: Mobile-first high-contrast design system with Solar Emerald (`#059669` → `#0D9488`), Sky Azure (`#0284C7` → `#38BDF8`), Amber Sun (`#F59E0B`), and Royal Violet (`#7C3AED`) accents on clean `#FFFFFF` / `#F8FAFC` surfaces.
- **Database Engineering**: 32 normalized relational tables with strict foreign keys, unique constraints, indexes, and Alembic migrations targeting PostgreSQL 16+ (with SQLite compatibility for local/CI testing).
- **Backend Engineering**: FastAPI, SQLAlchemy 2.0, JWT (access + refresh tokens), RBAC across 6 roles, WebSocket real-time event hub, PDF (ReportLab) & Excel (OpenPyXL) export engine, offline idempotent sync endpoint.
- **Frontend & Mobile Engineering**:
  - **Mobile-First PWA (`web/`)**: React 18 + TypeScript + Vite + Tailwind CSS + Recharts + IndexedDB Offline Sync Queue + WebSocket live updates (immediately runnable on Android, iOS, tablet, and desktop browsers).
  - **Native Mobile (`mobile_flutter/`)**: Complete Flutter 3 / Dart project configured for Android & iOS with Riverpod, Dio, SQLite (`sqflite`) offline sync, Material 3 design system, and all 12 business modules.
- **QA & DevOps**: Automated `pytest` integration & unit test suite, GitHub Actions CI/CD, Docker Compose (PostgreSQL + FastAPI + Nginx), automated backup scripts.

## 2. Database Schema (32 Core Tables)
1. `users`
2. `roles`
3. `permissions`
4. `employees`
5. `teams`
6. `team_members`
7. `customers`
8. `solar_plants`
9. `solar_plant_sections`
10. `solar_modules`
11. `contracts`
12. `contract_pricing`
13. `cleaning_schedules`
14. `cleaning_jobs`
15. `job_assignments`
16. `daily_production`
17. `quality_inspections`
18. `attendance`
19. `leave_records`
20. `tractors`
21. `equipment`
22. `fuel_records`
23. `maintenance_records`
24. `invoices`
25. `invoice_items`
26. `payments`
27. `expenses`
28. `documents`
29. `photographs`
30. `notifications`
31. `audit_logs`
32. `media_library`
*(Plus `role_permissions` junction table, `refresh_tokens`, and `business_settings` for dynamic configuration of cleaning rates, working hours, GST rates, and company details.)*

## 3. Role-Based Access Control (RBAC) Matrix
| Module | Owner | Admin | Supervisor | Team Leader | Worker | Accountant |
|---|---|---|---|---|---|---|
| Owner Dashboard (Full Financial) | R/W | R | Ops Only | Ops Only | Self Only | Financial |
| Customers & Solar Plants | R/W/D | R/W | R | R | R (Assigned) | R |
| Contracts | R/W/D | R/W | R | - | - | R |
| Cleaning Jobs & Scheduling | R/W/D | R/W | R/W | Update Status | R (Assigned) | R |
| Teams, Workers & Attendance | R/W/D | R/W | R/W | Attendance | Self Attendance | R |
| Daily Production | R/W/D | R/W | R/W | Create/Update | R (Assigned) | R |
| Quality Control | R/W/D | R/W | R/W/Approve | R | R | R |
| Tractors & Equipment | R/W/D | R/W | R/W | Fuel/Usage | R | R |
| Invoices & Payments | R/W/D | R/W | - | - | - | R/W |
| Expenses & Accounting | R/W/D | R/W | - | - | - | R/W |
| Financial Reports & Exports | R/W | R | Ops Reports | - | - | R/W |
| Media Library & Settings | R/W/D | R/W | R | R | R | R |

## 4. Job Lifecycle State Machine
`scheduled` → `assigned` → `work_started` → `in_progress` → `quality_check` → `completed` → `approved` → `invoiced`
(Any non-invoiced job may transition to `cancelled` with a mandatory `cancellation_reason`.)

**Business Integrity Rules:**
- Duplicate job creation for the same `(solar_plant_id, section_id, scheduled_date)` (excluding cancelled jobs) is blocked.
- Conflicting team or tractor assignments on the same date are blocked.
- A job **cannot** be invoiced until `status == 'approved'` and a verified `quality_inspections` record exists with `accepted_panels > 0`.
- Production entries use client-generated `idempotency_key` to prevent duplicate offline sync submissions.
