# SolarCare Pro — Enterprise Commercial Solar Panel Cleaning Management System

[![CI Pipeline](https://github.com/Anilbirada/Solarcare-Pro/actions/workflows/ci.yml/badge.svg)](https://github.com/Anilbirada/Solarcare-Pro/actions/workflows/ci.yml)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%20SQLAlchemy%202.0-059669?style=flat-square)
![PostgreSQL](https://img.shields.io/badge/Database-Supabase%20PostgreSQL%2017-0284C7?style=flat-square)
![React PWA](https://img.shields.io/badge/Web%20%26%20PWA-React%2018%20%2B%20TypeScript%20%2B%20Tailwind-0D9488?style=flat-square)
![Android APK](https://img.shields.io/badge/Mobile-Signed%20Android%20Release%20APK-F59E0B?style=flat-square)

> **Official Business Owner:** Basavaraj Biradar • **Live Web App:** https://solarcare-pro.onrender.com
>
> ### Download Signed Android Release APK (v1.0.0)
> - **Direct GitHub Download:** [SolarCarePro-release.apk (6.30 MB)](https://github.com/Anilbirada/Solarcare-Pro/raw/main/releases/SolarCarePro-release.apk)
> - **Direct Production Server Download:** [SolarCarePro-release.apk](https://solarcare-pro.onrender.com/downloads/SolarCarePro-release.apk)
> - Pre-configured to connect directly to `https://solarcare-pro.onrender.com` — install on Android 8.0+ and sign in immediately.

**SolarCare Pro** is a full-stack, mobile-first enterprise operations and financial management platform purpose-built for **commercial ground-mounted solar panel cleaning businesses**.

Designed around a real-world **4-worker tractor-connected water-pressure cleaning operation** (Water-Pressure Sprayer Operator, Solar Brush Operator, Wiper Operator, and Final Soft-Cleaning & Inspection Operator), SolarCare Pro scales cleanly to hundreds of commercial solar farms, multi-block plants, multiple cleaning crews, and multiple tractor rigs.

---

## Key Capabilities & 12 Business Modules

| # | Module | Key Capabilities |
|---|---|---|
| 1 | **Executive Owner Dashboard** | Live KPIs (customers, plants, registered modules, cleaned today/week/month, revenue, outstanding receivables, expenses, net profit, active teams & tractors) + Recharts analytics + WebSocket real-time refresh (`/ws/live`). |
| 2 | **Customer Management** | Full B2B CRM with GSTIN, billing/company addresses, payment terms, search/filtering, unpaid-invoice deactivation safeguards, and complete customer history (plants, contracts, invoices, payments). |
| 3 | **Solar Plant & Block Management** | Multi-plant per customer, GPS coordinates, kW/MW capacity, mixed module wattages (e.g., 450 kW / 819 × 550W modules), independent section/block tracking (`Block A`, `Block B`, `Block C`, `Block D`), safety & access instructions. |
| 4 | **Contract Management** | One-time, weekly, monthly, quarterly, annual AMC, and custom schedules; per-panel, per-kW, and fixed-charge pricing; GST configuration; automated 30-day expiry notifications. |
| 5 | **Cleaning Job Scheduling** | End-to-end state machine (`scheduled → assigned → work_started → in_progress → quality_check → completed → approved → invoiced`, plus `cancelled` with mandatory reason). Blocks duplicate plant/section/date jobs (`409`) and conflicting team/tractor bookings (`409`). |
| 6 | **Team, Crew & Attendance** | 4-role worker assignments (reassignable), multi-team management, daily clock-in/out, working/break/overtime hours, optional employee-consented GPS attendance, and leave tracking. |
| 7 | **Daily Cleaning Production** | Field-friendly logging of cleaned, inspected, accepted, rejected, and re-clean panels, water consumption, downtime, and before/after site photos. Auto-computes `productivity = accepted_panels / actual_working_hours` and daily revenue without hardcoding fixed daily targets. |
| 8 | **Quality Control (QC)** | 7-point inspection checklist, verified accepted/rejected counts, and supervisor approval. **Hard business gate:** jobs cannot be invoiced until QC verifies accepted panels and approves the job. |
| 9 | **Tractor & Equipment Fleet** | Tractor registry, running hours, diesel fuel logs, maintenance & service reminders, insurance expiry tracking, and cleaning gear inventory (150-bar pressure pump, hoses, lances, telescopic solar brushes, silicone wipers, microfiber kits). |
| 10 | **GST Billing & Invoicing** | Auto-calculated from QC-approved jobs (`approved_modules × contract_rate`), Indian CGST/SGST (intrastate) & IGST (interstate), discounts, additional charges, partial & full payment receipts, and downloadable **ReportLab PDF tax invoices**. |
| 11 | **Expenses & Accounting** | Categorized operating expense ledger (salaries, tractor diesel, maintenance, water, transport, equipment, office) with clear accounting separation between **Recognized Revenue**, **Cash Received**, **Outstanding Receivables**, and **Net Operating Profit**. |
| 12 | **Reports, Media & Offline Sync** | Daily, weekly, and monthly operational & financial reports with **PDF** and **Excel (`.xlsx`)** exports; Admin Media Library for authorized solar visuals; idempotent offline batch synchronization (`/api/v1/sync/batch`) so field crews never lose data in rural solar farms. |

---

## System Architecture

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  CLIENTS                                                                   │
│  • Android Native App (Capacitor APK: releases/SolarCarePro.apk)           │
│  • Mobile-First PWA (React 18 + TypeScript + Tailwind + Recharts)          │
│  • Flutter Native Codebase (mobile_flutter/ for Android & iOS builds)      │
│  • Offline Queue (localStorage / SQLite) + WebSocket Live Sync             │
└───────────────────────────────┬────────────────────────────────────────────┘
                                │ HTTPS REST (/api/v1/*) + WSS (/ws/live)
┌───────────────────────────────▼────────────────────────────────────────────┐
│  BACKEND API (backend/ — Python 3.12 + FastAPI + SQLAlchemy 2.0 + Alembic) │
│  • JWT Access + Rotating Refresh Tokens • bcrypt Password Hashing          │
│  • 6-Role RBAC (Owner, Admin, Supervisor, Team Leader, Worker, Accountant) │
│  • Rate Limiting • Audit Logging • ReportLab PDF & OpenPyXL Excel Exports  │
└───────────────────────────────┬────────────────────────────────────────────┘
                                │ TLS (sslmode=require, Supavisor Pooler)
┌───────────────────────────────▼────────────────────────────────────────────┐
│  DATABASE (Supabase PostgreSQL 17 — 35 Normalized Tables + RLS Enabled)    │
└────────────────────────────────────────────────────────────────────────────┘
```

### Repository Structure
- `backend/` — FastAPI application, 35 SQLAlchemy 2.0 ORM models, Alembic migrations, PDF/Excel services, `pytest` E2E test suite, and `Dockerfile`.
- `web/` — React 18 + TypeScript + Vite + Tailwind CSS mobile-first PWA + Capacitor native Android project (`web/android/`).
- `mobile_flutter/` — Flutter 3 / Dart Android & iOS project with Material 3 Solar Design System, Dio JWT client, and SQLite (`sqflite`) offline sync.
- `releases/` — Pre-built, installable Android APK (`releases/SolarCarePro.apk`).
- `deploy/` — Production `docker-compose.yml`, 1-click Render Blueprint (`render.yaml`), and PostgreSQL backup script (`backup_postgres.sh`).
- `docs/` — [ARCHITECTURE.md](docs/ARCHITECTURE.md) & [SUPABASE_DEPLOYMENT.md](docs/SUPABASE_DEPLOYMENT.md).
- `.github/workflows/ci.yml` — Automated CI running Alembic migrations, `pytest`, and TypeScript/Vite production builds.

---

## Role-Based Access Control (RBAC)

| Role | Operational Scope | Financial Access |
|---|---|---|
| **Owner / Super Admin** | Full system, settings, media library, staff accounts | Full (Invoices, Payments, Expenses, P&L, Exports) |
| **Administrator** | Customers, plants, contracts, jobs, workforce, fleet | Full |
| **Supervisor** | Teams, job scheduling, daily production, QC approval | Operational reports only |
| **Team Leader** | Assigned jobs, start/finish workflow, production, fuel | None |
| **Field Worker** | Assigned jobs, self attendance, offline field sync | **Strictly blocked (`403` + hidden on dashboard)** |
| **Accountant** | Read-only operations visibility | Full (Invoices, Payments, Expenses, P&L, Exports) |

---

## Quick Start (Local Development)

### Option A: 1-Click Windows Launch (Backend + Web App + APK Download)
Double-click `Start_SolarCare_Pro.bat` in the project root. It starts FastAPI on `0.0.0.0:8000`, serves the built mobile web app at `http://127.0.0.1:8000`, prints your Wi-Fi LAN IP for Android phones, and exposes `/downloads/SolarCarePro.apk`.

### Option B: Manual Start
```bash
# 1. Backend API
cd backend
pip install -r requirements.txt
alembic upgrade head
python run.py

# 2. Frontend Dev Server (optional hot-reload)
cd web
npm install
npm run dev
```
- **API Swagger Docs**: `http://127.0.0.1:8000/docs`
- **Health Endpoint**: `http://127.0.0.1:8000/health`

### First-Time Production Owner Setup (Basavaraj Biradar)
- **Zero Demo Data / Zero Hardcoded Passwords**: Fresh production installations contain no dummy users, fake customers, or sample invoices.
- **First-Time Onboarding**: Open `https://solarcare-pro.onrender.com` (or the signed Android APK `releases/SolarCarePro-release.apk`). The application automatically detects first-time setup and guides **Basavaraj Biradar** to create the official **Super Admin** account with his real mobile number, business email, and strong password.
- Once created, `/api/v1/auth/owner-setup` locks permanently (`403 Forbidden`), and all additional staff accounts (Admin, Supervisor, Team Leader, Workers, Accountant) are created securely by the Owner/Admin inside **Profile → Create Staff User Account**.

---

## Cloud Deployment (Supabase + Render / Docker)

See [docs/SUPABASE_DEPLOYMENT.md](docs/SUPABASE_DEPLOYMENT.md) for the complete Supabase PostgreSQL + Render Blueprint guide:
1. Copy your **Supabase Session/Transaction Pooler** `DATABASE_URL` (`postgresql://...`).
2. Deploy `deploy/render.yaml` on Render (or `deploy/docker-compose.yml` on any Ubuntu VPS).
3. Set `APP_ENV=production`, `DEBUG=false`, `SEED_DEV_DATA=false`, and a 64-char random `JWT_SECRET_KEY`.
4. Install `releases/SolarCarePro.apk` on Android devices, tap **Configure Backend Server URL** on the login screen, and enter your live HTTPS URL.

---

## Automated Testing & Verification

```bash
# Backend end-to-end integration tests
cd backend
pytest -v

# Frontend TypeScript strict check & production bundle
cd web
npm run build
```

Verified test coverage includes: JWT auth & refresh token rotation, RBAC financial isolation for workers, configurable business settings, duplicate/conflicting job prevention (`409`), pre-QC invoice blocking (`400`), GST tax invoice math (`800 × ₹1.30 = ₹1,040 + 18% GST = ₹1,227.20`) & PDF generation, partial payment balance updates, accounting P&L separation, PDF/Excel report exports, and idempotent offline batch synchronization.
