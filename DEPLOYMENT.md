# Urlquo Deployment Guide

Backend on **Render** (free tier, Docker + Blueprint), frontend on **Vercel** (free), database on **TiDB Cloud** (free Starter). The same stack as PulseWatch.

## 1. Database — TiDB Cloud

1. Create a free TiDB Cloud Starter cluster (AWS, any region — Oregon `us-west-2` is fine).
2. In the cluster, create a database named `urlquo`.
3. Create a SQL user with a strong password and note the host, port (`4000`), username and password.
4. Build the connection string (URL-encode special characters in the password):
   `mysql://<user>:<password>@<host>.tidbcloud.com:4000/urlquo`
5. The app rewrites `mysql://` to `mysql+pymysql://` automatically and configures TLS automatically when the host ends with `.tidbcloud.com`. No extra SSL parameters are needed.

## 2. Backend — Render

1. Push the repo to GitHub (see README / git steps in the delivery message).
2. In Render: **New → Blueprint** and point it at the repo. `render.yaml` creates the `urlquo-api` web service (Docker, free plan).
3. When prompted, set the secret env vars (they are `sync: false` in the Blueprint, so Render asks for them):
   - `DATABASE_URL` — the TiDB connection string from step 1.
   - `SECRET_KEY` — Render generates one automatically (`generateValue: true`); or set your own with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
   - `BREVO_API_KEY` — Brevo API key for password-reset emails (free tier, 300/day). Get it at app.brevo.com → Settings → API Keys. Optional: if unset, forgot-password still returns 200 but no email is sent.
   - `EMAIL_FROM` — the verified Brevo sender address (a verified Gmail address works — no domain needed). Required together with `BREVO_API_KEY` for reset emails to go out. If Brevo rejects Render's IP with a 401, deactivate IP blocking for API keys at app.brevo.com/security/authorised_ips.
   - `ADMIN_EMAIL` + `ADMIN_PASSWORD` — optional admin bootstrap: on startup the app creates this user as an admin (or promotes the existing account with that email), giving access to `/api/admin/*`. Leave both unset to run without an admin account.
4. After the first deploy, update these two env vars in the Render dashboard:
   - `SHORT_BASE_URL` → your real Render URL, e.g. `https://urlquo-api.onrender.com` (if Render gave the service a different name, use that URL).
   - `ALLOWED_ORIGINS` → your Vercel frontend URL, e.g. `https://urlquo.vercel.app` (comma-separated if more than one).
   Then trigger a redeploy (Manual Deploy → Deploy latest commit) so the new values take effect.
5. Migrations run automatically on every start: the Dockerfile runs `alembic upgrade head` before starting uvicorn. No manual migration step is needed.
6. Verify: `GET https://<your-render-url>/health` → `{"status":"ok",...}`. `HEAD /health` must also return 200 (UptimeRobot uses HEAD).
7. Optional: add an UptimeRobot monitor on `/health` every 5 minutes to keep the free instance warm.

## 3. Frontend — Vercel

1. In Vercel: **Add New → Project**, import the same GitHub repo.
2. Set **Root Directory** to `frontend`.
3. Framework preset: Vite. Build command `npm run build`, output directory `dist`.
4. Add the env var:
   - `VITE_API_BASE_URL` = `https://<your-render-url>/api` — **the `/api` suffix is required**.
5. Deploy. `vercel.json` in `frontend/` rewrites all routes to `index.html` (SPA routing for `/s/:code` and `/p/:code`).
6. Verify: open the Vercel URL, register an account, create a link, open the short URL (served by the Render backend) and confirm the redirect + click count.

## 4. Local development

```bash
# Backend (SQLite, no Docker needed)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
cp .env.example .env   # VITE_API_BASE_URL=http://localhost:8000/api
npm run dev
```

With Docker (MySQL 8 instead of SQLite): `docker compose up --build` from the repo root.

## 5. Common errors

| Symptom | Cause / fix |
| --- | --- |
| `RuntimeError: SECRET_KEY must be set...` on Render | `APP_ENV=production` but `SECRET_KEY` is missing or still the dev default — set a real secret in Render env vars. |
| Frontend shows "Network Error" / CORS errors | `ALLOWED_ORIGINS` on Render must contain the exact Vercel origin (no trailing slash); `VITE_API_BASE_URL` must include `/api`. Redeploy both after changing env vars (Vite bakes env vars in at build time). |
| Short links 404 on Vercel | Short URLs live on the **backend** origin, not Vercel. `SHORT_BASE_URL` must be the Render URL. |
| `alembic upgrade head` fails on TiDB | The DB user needs DDL rights on the `urlquo` database; use a Database Admin user, not a read-only one. |
| First request takes ~30s | Render free tier sleeps when idle — normal. UptimeRobot on `/health` keeps it warm. |
| Forgot-password email never arrives | `BREVO_API_KEY` / `EMAIL_FROM` missing or wrong — the endpoint still returns 200 by design; check the Render logs for the "Brevo not configured" / send-failure warning. `EMAIL_FROM` must be a sender verified in the Brevo account. |
| QR endpoint returns 500 | Pillow needs `libjpeg62-turbo` and `zlib1g` — already in the Dockerfile; if you change the base image, keep them. |
