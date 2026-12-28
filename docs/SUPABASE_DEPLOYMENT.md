# SolarCare Pro — Supabase Deployment Guide

Your dedicated Supabase PostgreSQL project is **already provisioned and migrated**:

- **Project Name**: `solarcare-pro`
- **Project Ref**: `jqvvhhujhechzrqohyvb`
- **Region**: `ap-south-1` (Mumbai, India)
- **Supabase API URL**: `https://jqvvhhujhechzrqohyvb.supabase.co`
- **Database Status**: `ACTIVE_HEALTHY` — All 35 tables, indexes, foreign keys, and Row Level Security (`ENABLE ROW LEVEL SECURITY`) are applied.

---

## Step 1: Copy Your Supabase Connection String
1. Open your Supabase Dashboard:
   https://supabase.com/dashboard/project/jqvvhhujhechzrqohyvb/settings/database
2. Click **Connect** → select **Session Pooler** (or **Transaction Pooler** — both are supported by `backend/app/core/database.py` with automatic `sslmode=require` and `prepare_threshold=None`).
3. Copy the URI and replace `[YOUR-PASSWORD]` with your Supabase database password:
   ```
   postgresql://postgres.jqvvhhujhechzrqohyvb:[YOUR-PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:5432/postgres
   ```

## Step 2: Connect Your Local Laptop Backend to Supabase (Immediate Test)
Create `backend/.env` with:
```env
APP_ENV=production
DEBUG=false
DATABASE_URL=postgresql://postgres.jqvvhhujhechzrqohyvb:[YOUR-PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:5432/postgres
JWT_SECRET_KEY=REPLACE_WITH_64_CHAR_RANDOM_SECRET
SEED_DEV_DATA=false
```
Then double-click `Start_SolarCare_Pro.bat` — on startup, FastAPI will automatically bootstrap the 6 RBAC roles, permissions, default business settings, and the initial owner account directly inside Supabase!

## Step 3: Deploy the Full-Stack App Online (Render + Supabase)
1. Push this repository to GitHub.
2. Open https://dashboard.render.com → **New → Blueprint** → select your GitHub repo (uses `deploy/render.yaml`).
3. Paste your Supabase `DATABASE_URL` when prompted and click **Apply**.
4. Once Render gives you your live HTTPS URL (e.g. `https://solarcare-pro.onrender.com`):
   - Open your Android app (`releases/SolarCarePro.apk`) → tap **Configure Backend Server URL** → enter `https://solarcare-pro.onrender.com`.
   - Your entire team, supervisors, and owners can now use SolarCare Pro from anywhere in India on mobile data or Wi-Fi!
