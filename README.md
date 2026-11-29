# Urlquo

A URL shortener with free analytics, password-protected links, one-time
links, QR codes, and seller mini-pages for Bangladeshi Facebook sellers.
Short links with custom aliases, click analytics for every link, links
that expire or self-destruct after one click, links locked behind a
password — and a link can carry a **seller page**: price in ৳, bKash
number, and a WhatsApp order button, so a Facebook seller gets a tiny
shop page without building a website.

No API key is required to run it. Shortening, analytics, and the
dashboard all work with zero configuration; only password-reset emails
need a (free) Brevo key.

> **Live demo:** coming soon — backend on Render, frontend on Vercel (see [DEPLOYMENT.md](DEPLOYMENT.md)).

Short links already exist (bit.ly, TinyURL). Urlquo is different on
purpose: analytics are free for everyone, password + one-time links
cost nothing here (they are paid features elsewhere), and a link can
carry a seller page built for Bangladeshi Facebook sellers.

## Features

- **Short links** — custom alias or auto-generated 6-character code;
  only valid URLs are accepted. The short link lives on the backend
  origin (`/{code}`) and redirects with a 302.
- **Free analytics for every link** — total clicks, clicks by day
  (30-day chart), top referrers, devices, browsers, and operating
  systems. All from real recorded clicks; nothing is faked or seeded.
  (Country shows as "Unknown" — no geo-IP database is bundled; see
  [Limitations](#limitations).)
- **Password-protected links** — bcrypt-hashed password; visitors
  unlock via a short-lived token (5 minutes), then get redirected.
- **One-time / self-destruct links** — set `max_clicks: 1` and the
  link returns `410 Gone` after the first click.
- **Expiry dates** — expired links return `410 Gone`.
- **Seller mini-page** — a link can carry a title, price (BDT), bKash
  number, WhatsApp number, and description. Visitors opening
  `/s/{code}` see a product page with the price, a copyable bKash
  number, and a WhatsApp order button.
- **QR code** — server-side PNG QR for every link.
- **Auth & isolation** — JWT (HS256, 24h) + bcrypt; each user sees
  only their own links. Creating links requires login; redirects and
  seller pages are public.
- **Forgot password** — 6-digit OTP code by email (Brevo, free),
  10-minute expiry, 5 wrong guesses lock the code, at most 3 codes
  per email per hour. The endpoint always returns the same generic
  200 so it can't be used to enumerate accounts. Changing or
  resetting a password kills all other sessions.
- **Admin panel** — platform stats, a user list with per-user link
  counts, activate/deactivate, hard-delete with full cascade, and a
  read-only view of every link (see [Admin](#admin)).
- **Rate limiting** — slowapi, per IP (X-Forwarded-For aware):
  login 5/min, register 10/hr, forgot-password 5/hr, reset-password
  10/hr; JSON 429s. Disabled under tests.

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2 |
| Frontend | React 19, Vite 8, JavaScript, Tailwind CSS 3, React Router 7, Recharts, Axios |
| Database | MySQL 8 / TiDB Cloud in production (TLS auto-configured); SQLite fallback for local dev and tests |
| Auth | JWT HS256 + bcrypt |
| Email | Brevo (free tier) for password-reset OTP — optional |
| Testing | pytest |
| Deployment | Docker / Docker Compose, Render (backend), Vercel (frontend) |

## Architecture

```
┌──────────────┐   HTTP/JSON    ┌──────────────────────────────────┐
│  React SPA   │ ◄────────────► │  FastAPI backend (port 8000)     │
│  (Vite, :5173)  /api/*        │                                  │
│                              │  routes: auth / links / public / │
│                              │  admin                           │
│                              │                                  │
│                              │  services:                       │
│                              │   email_service (Brevo OTP)      │
│                              │   rate_limit (slowapi)           │
│                              │   security (bcrypt + JWT)        │
│                              │                                  │
│                              │  public redirect: GET /{code}    │
│                              │  (302, records the click)        │
└──────────────┘                └──────────┬───────────────────────┘
                                           │ SQLAlchemy
                                ┌──────────▼───────────────────────┐
                                │  MySQL 8 / TiDB (prod) / SQLite  │
                                │  users · password_reset_tokens · │
                                │  links · clicks                  │
                                └──────────────────────────────────┘
```

### How one redirect works

1. A visitor opens `/{code}` on the backend origin.
2. The code is looked up. Unknown code → `404`. Expired link or
   click limit reached → `410 Gone`. Password-protected link without
   a valid `?token=` → `401 {"password_required": true}`.
3. The click is recorded: referrer, user-agent (parsed into device /
   browser / OS), and timestamp. Country is stored as "Unknown" —
   there is no geo-IP lookup (see [Limitations](#limitations)).
4. The visitor is redirected to the original URL with a 302, and the
   link's `click_count` is incremented.

## Authentication

Urlquo is multi-user. **Registration is open** — anyone can create an
account from the login page; there is no invite flow and no admin
approval step.

- **Register / log in** in the UI, or directly against the API:
  `POST /api/auth/register` (`{email, password}`, 201) and
  `POST /api/auth/login` (`{email, password}`, 200). Both return a JWT
  access token (`token_type: "bearer"`); `GET /api/auth/me` returns the
  current user. Passwords are stored as bcrypt hashes — never
  plaintext, never returned by any endpoint.
- **Tokens** are JWTs (HS256, `sub` = user id) valid for **24 hours**.
  The frontend stores the token in `localStorage` and sends it as
  `Authorization: Bearer <token>` on every API call. All `/api/*`
  endpoints require a token except the public auth endpoints
  (`register`, `login`, `forgot-password`, `reset-password`); `/`,
  `/health`, `/{code}`, and `/docs` stay public. A missing token is
  401; an invalid or expired token is 401.
- **Forgot / reset password** — `POST /api/auth/forgot-password`
  (`{email}`) emails a **6-digit code** via Brevo (10-minute expiry).
  The code itself is never stored — only its sha256 hash — and a new
  request invalidates any earlier unused code. At most **3 codes per
  email per hour**; over the cap the endpoint still returns the same
  generic 200 without sending anything. `POST
  /api/auth/reset-password` (`{email, otp, new_password}`) sets the
  new password; a code locks after **5 wrong guesses**, and every
  failure (unknown email, no code, expired, used, or wrong code)
  returns the same generic 400 so the endpoint cannot enumerate
  users. Without `BREVO_API_KEY` + `EMAIL_FROM` the app still runs,
  but no reset email is sent (a warning is logged server-side) — see
  [Configuration](#configuration).
- **Change password** — `POST /api/auth/change-password`
  (`{current_password, new_password}`, requires a token) returns a
  **fresh access token** for the current session and invalidates
  every other session: tokens issued before the change are rejected
  (401). A reset does the same — after resetting, all old sessions
  must log in again. A wrong current password is 401 and leaves the
  session untouched.
- **Rate limits** (slowapi, per IP — the first `X-Forwarded-For`
  entry, else the client IP): login **5/minute**, register
  **10/hour**, forgot-password **5/hour**, reset-password **10/hour**.
  Over the limit the API answers **429**. Limits are in-memory and
  per instance, so with multiple backend instances the effective
  limit is N× the configured rate. Rate limiting is disabled under
  pytest.
- **Per-user isolation** — links, clicks, and stats all belong to one
  account. Requesting another user's link by id returns **404**
  (not 403, so existence does not leak).
- **`SECRET_KEY` is required in production.** It signs the JWTs, and
  the app refuses to start with `APP_ENV=production` unless it is set
  to a real value (the dev default is rejected). Generate one with:

  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```

  Set it in `backend/.env` locally (see
  [`backend/.env.example`](backend/.env.example)) or as a Render
  environment variable.

## Admin

One account is the admin: the `ADMIN_EMAIL` account. On startup the
bootstrap **auto-promotes** the existing `ADMIN_EMAIL` account to
admin (`is_admin = true`); if no account with that email exists yet,
the bootstrap creates it as an admin. No new environment variables
are needed — the existing `ADMIN_EMAIL` / `ADMIN_PASSWORD` pair is
enough. The admin flag is set **only** by the bootstrap: no API
endpoint grants or revokes admin, and registration always creates a
normal user. `GET /api/auth/me` includes `is_admin` so the frontend
knows whether to show the admin panel.

The admin panel (frontend `/admin` route, backend `/api/admin/*`)
offers:

- **Platform stats** — total users, links, and clicks
  (`GET /api/admin/stats`).
- **User list** — every account with its link count, plus a detail
  view showing that user's links
  (`GET /api/admin/users`, `GET /api/admin/users/{id}`).
- **Activate / deactivate** — `PATCH /api/admin/users/{id}`
  (`{is_active: false}`) blocks the account's login immediately and
  rejects its existing tokens; reactivating restores access.
- **Delete** — `DELETE /api/admin/users/{id}` (204) hard-deletes the
  account and **all** of its data: links, clicks, and password-reset
  tokens.
- **All-links view** — a read-only list of every user's links with
  the owner's email (`GET /api/admin/links`, filterable with
  `?user_id=`).

Safety rules, enforced by the API: every `/api/admin/*` endpoint
requires an admin token (no token → 401, non-admin → 403); an admin
**cannot deactivate or delete themselves** (400); an admin **cannot
deactivate or delete another admin** (400); an unknown user id is
404.

## Database Schema

Four tables, identical on MySQL and SQLite (two dialect-agnostic
Alembic migrations: `0001_initial`, `0002_v2_auth_admin`):

| Table | Purpose | Key columns |
|---|---|---|
| `users` | Accounts (auth) | `id`, `email` (unique), `password_hash` (bcrypt), `password_changed_at` (set on change/reset — JWTs issued before it are rejected), `is_active`, `is_admin` (set only by the startup bootstrap for the `ADMIN_EMAIL` account), `created_at` |
| `password_reset_tokens` | One row per forgot-password request | `id`, `user_id` (FK → `users`, cascade), `token_hash` (sha256 of the 6-digit code — the code itself is never stored), `expires_at` (10 min), `attempts` (locks at 5), `used`, `created_at` |
| `links` | Short links | `id`, `user_id` (FK → `users`, owner), `code` (unique), `url`, `password_hash` (nullable, bcrypt), `expires_at`, `max_clicks`, `click_count`, `seller_title`, `seller_price_bdt`, `seller_bkash`, `seller_whatsapp`, `seller_description`, `created_at`, `updated_at` |
| `clicks` | One row per recorded click | `id`, `link_id` (FK → `links`, cascade), `clicked_at`, `referrer`, `user_agent`, `device`, `browser`, `os`, `country` (always "Unknown" for now — no geo-IP database) |

Deleting a user cascades to their links, clicks, and password-reset
tokens; deleting a link cascades to its clicks.

## API Overview

Base URL: `{API}/api` for JSON; short redirects live at the backend root (`/{code}`).

| Method & Path | Description |
|---|---|
| `GET /`, `GET /health` (+ `HEAD`) | Health check (`{"status":"ok"}`) |
| `POST /api/auth/register` | Register (open): `{email, password}` → 201 `{user, access_token, token_type}` |
| `POST /api/auth/login` | Log in: `{email, password}` → 200 `{access_token, token_type}` (401 on bad credentials) |
| `GET /api/auth/me` | Current user (includes `is_admin`) |
| `POST /api/auth/change-password` | Change password: `{current_password, new_password}` → 200 (fresh token; all older sessions invalidated; 401 on a wrong current password) |
| `POST /api/auth/forgot-password` | Request a reset code: `{email}` → always 200 (generic — never reveals whether the email exists); 6-digit Brevo OTP, 10-min expiry, 3/hour per email |
| `POST /api/auth/reset-password` | Reset with a code: `{email, otp, new_password}` → 200 (400 on any failure; code locks after 5 wrong guesses) |
| `GET /api/admin/stats` | Total users / links / clicks, links in last 30 days |
| `GET /api/admin/users` | Paginated users, `?q=` search on email, `skip`/`limit` |
| `GET /api/admin/users/{id}` | User detail + their links with click counts |
| `PATCH /api/admin/users/{id}` | Activate/deactivate (`{is_active}`); cannot touch self or another admin |
| `DELETE /api/admin/users/{id}` | Hard-delete user + their links, clicks, reset tokens; cannot delete self or another admin |
| `GET /api/admin/links` | Read-only all links, `?user_id=` filter, `skip`/`limit`, includes owner email |
| `POST /api/links` | Create short link (alias, expiry, max_clicks, password, seller fields) |
| `GET /api/links` | List own links (skip/limit) |
| `GET /api/links/{id}` | One link (own only) |
| `PATCH /api/links/{id}` | Update expiry / max_clicks / seller / password |
| `DELETE /api/links/{id}` | Delete link |
| `GET /api/links/{id}/stats` | Clicks by day, referrers, devices, browsers, countries |
| `GET /api/links/{id}/qr` | QR code PNG |
| `GET /api/public/links/{code}` | Public link info + seller fields |
| `POST /api/public/links/{code}/unlock` | Unlock a password link → 5-min token |
| `GET /{code}` | 302 redirect (records the click); 404 unknown, 410 expired/limit reached, 401 password required |

Redirect responses: unknown code → `404`; expired or click limit
reached → `410 Gone`; password-protected without a valid `?token=` →
`401 {"password_required": true}`.

List endpoints return `{items, total, page, page_size}` where paginated.
Errors use FastAPI's default `{detail}` shape with proper HTTP status
codes. Every `/api/*` endpoint requires a Bearer token
(`Authorization: Bearer <token>`) except the public auth ones
(`register`, `login`, `forgot-password`, `reset-password`);
unauthenticated requests get 401, and another user's object by id
gets 404.

## Project Structure

```
urlquo/
├── README.md                  # This file
├── LICENSE                    # MIT license
├── Dockerfile                 # backend image (alembic upgrade head + uvicorn)
├── docker-compose.yml         # local MySQL 8 + backend
├── render.yaml                # Render Blueprint (free tier)
├── DEPLOYMENT.md              # Render + Vercel + TiDB steps
├── backend/
│   ├── requirements.txt
│   ├── .env.example
│   ├── alembic.ini / alembic/ # Migrations (0001_initial, 0002_v2_auth_admin)
│   ├── tests/                 # pytest suite (234 tests)
│   └── app/
│       ├── main.py            # app factory, CORS, lifespan (admin bootstrap), / and /health (GET + HEAD)
│       ├── config.py          # env config, TiDB TLS, SECRET_KEY fail-fast
│       ├── models.py          # User, Link, Click, PasswordResetToken
│       ├── security.py        # bcrypt + JWT (access 24h, unlock 5 min)
│       ├── deps.py            # get_current_user (iat / deactivation checks), require_admin, bootstrap_admin
│       ├── rate_limit.py      # slowapi limiter (X-Forwarded-For aware, off under TESTING)
│       ├── services/
│       │   └── email_service.py  # Brevo password-reset OTP emails
│       └── routers/
│           ├── auth.py        # register / login / me / change-password / forgot-password / reset-password
│           ├── admin.py       # /api/admin/* (stats, users, links)
│           ├── links.py       # CRUD, stats, QR
│           └── public.py      # seller info, unlock, GET /{code} redirect
└── frontend/
    ├── package.json           # React 19 + Vite 8 + Tailwind 3
    ├── vite.config.js         # Dev server proxies /api -> :8000
    └── src/
        ├── pages/             # Dashboard, LinkDetail, Login, Register,
        │                      #   SellerPage (/s/:code), PasswordPage (/p/:code),
        │                      #   ForgotPassword, ResetPassword, Settings, Admin
        ├── lib/api.js         # Axios client, short-URL helpers
        └── context/AuthContext.jsx
```

## Quick Start

Prerequisites: **Python 3.12+**, **Node.js 18+** (for the frontend), and
— only for the MySQL path — **Docker Desktop** or a local MySQL 8 server.

> **Fastest path:** use the **SQLite quick demo** below. It needs
> nothing but Python and Node — no Docker, no MySQL, no API keys.

### Option A — SQLite quick demo (recommended first run)

**Windows (PowerShell):**

```powershell
# 1. Backend
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # optional; defaults already use SQLite
alembic upgrade head          # create the tables
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 2. Frontend (new terminal, from the project root)
cd frontend
npm install
npm run dev                   # http://127.0.0.1:5173
```

**macOS / Linux:**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# new terminal
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173 — register an account and create your first
short link. Backend API docs: http://127.0.0.1:8000/docs.
Health check: http://127.0.0.1:8000/health.

### Option B — MySQL via Docker Compose (production-like)

```powershell
# From the project root. Docker Desktop must be running.
copy backend\.env.example backend\.env
# Edit backend\.env: set DATABASE_URL=mysql+pymysql://urlquo:urlquopass@db:3306/urlquo
docker compose up --build
```

This starts MySQL 8 (`db`, port 3306) and the backend (`:8000`, runs
migrations automatically). Run the frontend separately with
`npm install && npm run dev` in `frontend/`.

| What | Command | URL |
|---|---|---|
| Backend (dev) | `uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload` (from `backend/`, venv active) | http://127.0.0.1:8000 |
| Frontend (dev) | `npm run dev` (from `frontend/`) | http://127.0.0.1:5173 |
| Frontend (production build) | `npm run build` then `npm run preview` | http://127.0.0.1:4173 |
| Full stack (Docker) | `docker compose up --build` (from project root) | backend :8000 |

The backend serves the API only; the frontend is a separate dev server
(or static build) that talks to it over `/api`.

## Configuration

All backend settings live in `backend/.env` (copy from
`backend/.env.example`). Every variable has a working default.

| Variable | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./urlquo.db` | MySQL: `mysql+pymysql://user:pass@host:3306/urlquo`; TiDB TLS auto-configured for `*.tidbcloud.com` |
| `SECRET_KEY` | `dev-secret-change-me` | **Required in production** (`APP_ENV=production` refuses to start without a real value). Signs the JWTs. Generate with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `APP_ENV` | `development` | `production` when deployed |
| `SHORT_BASE_URL` | `http://localhost:8000` | Public base used to build short URLs (your backend URL when deployed) |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Comma-separated CORS origins — set to your frontend URL when deployed |
| `BREVO_API_KEY` / `EMAIL_FROM` | _(empty)_ | Optional. Brevo credentials for forgot-password emails (the 6-digit reset code). `EMAIL_FROM` **must be a sender address verified in the Brevo account** or sends fail. Without both, the app still runs but no reset email is sent (a warning is logged server-side). |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | _(empty)_ | Optional. When **both** are set, startup creates that admin account (if missing) and promotes it to admin. See [Admin](#admin). |
| `TESTING` | `0` | Set to `1` under pytest so rate limiting is disabled and the admin bootstrap is skipped. |

Frontend: `VITE_API_BASE_URL` (build-time) overrides the API base URL
for the production build; the default is the relative `/api` path, which
the Vite dev server proxies to `http://127.0.0.1:8000`.

## Testing

Backend tests use pytest, run against a throwaway SQLite database, and
mock the email sender (no live API calls, no Brevo key needed).

```powershell
# From backend/, venv active
pytest tests/ -v
```

**234 tests, all passing**, covering:

- Auth: registration (201 + token, duplicate email 400), login
  (success, wrong password / unknown user 401 with one message),
  `/me` (missing / invalid / expired token and deactivated user all
  401), cross-user isolation (another user's link returns 404),
  change-password (fresh token returned, old token invalidated,
  wrong current password 401 with the session untouched),
  forgot/reset password (Brevo send mocked: OTP stored as a sha256
  hash only, generic replies for unknown emails, 3/hour per-email
  cap, reset success invalidating the old session, wrong/expired/
  reused/locked codes all 400 with one generic message,
  unconfigured Brevo still returning 200), and the login rate limit
  (6th login in a minute → JSON 429)
- Admin: the bootstrap promoting an existing `ADMIN_EMAIL` user to
  admin and creating a fresh admin account, `/me` including
  `is_admin`, non-admin 403 on every `/api/admin/*` endpoint and
  401 without a token, user list/detail with link counts, deactivate
  blocking login and existing tokens (reactivate restoring access),
  the 400 rules against deactivating/deleting self or another admin,
  delete cascading to links/clicks, exact stats counts, and the
  all-links list with owner email + `?user_id=` filter
- Links: create (custom alias + auto code, duplicate alias 409,
  invalid URL 422), list/detail/update/delete with ownership checks,
  expiry and max-clicks behaviour, password unlock flow (401 without
  a token, 200 with one), seller page fields, QR PNG, and stats
  (clicks by day, referrers, devices, browsers)
- Redirects: 302 with click recording, 404 unknown code, 410
  expired / limit reached, 401 password required, click-count
  increments, and referrer/device parsing

GitHub Actions (`.github/workflows/ci.yml`) runs the full backend
pytest suite (Python 3.12) and the frontend production build (Node 20)
on every push and pull request.

## Common Errors & Solutions

| Symptom | Cause / Fix |
|---|---|
| `ModuleNotFoundError: No module named 'app'` | Run uvicorn/pytest from the `backend/` directory with the venv active. |
| `alembic upgrade head` fails with a connection error | Check `DATABASE_URL` in `backend/.env`. For MySQL, confirm the server is running and the database/user exist. For the quick demo, use the default SQLite URL. |
| `Port 8000 already in use` | Another backend is running. Stop it, or use `--port 8001` (and update the Vite proxy target if you do). |
| Frontend shows errors / empty data | The backend must be running on `127.0.0.1:8000`. Start it first, then refresh. |
| Forgot-password sends no email | `BREVO_API_KEY` + `EMAIL_FROM` are not set, or `EMAIL_FROM` is not a verified sender in Brevo. The endpoint still returns 200 by design (no enumeration). |
| Admin panel returns 403 | The logged-in account is not the admin. Only the `ADMIN_EMAIL` account (set via env, see [Admin](#admin)) can use `/api/admin/*`. |
| `npm run dev` fails with missing modules | Run `npm install` in `frontend/` first. Requires Node.js 18+. |
| `pip install -r requirements.txt` fails on Windows | Make sure you use Python 3.12 (`py -3.12 -m venv`) and have a recent pip (`python -m pip install --upgrade pip`). |
| Docker Compose: backend exits, `db` unhealthy | Wait for MySQL to finish first-time init (can take ~30s), then `docker compose up` again. Check `docker compose logs db`. |

## Security

- **Passwords** — bcrypt hashes (never stored or returned as
  plaintext), for accounts and for password-protected links. Link
  passwords are verified with `hmac.compare_digest` through bcrypt.
- **Tokens** — JWT access tokens (HS256, 24h) signed with
  `SECRET_KEY` — required in production, where the dev default is
  rejected at startup. A password change or reset invalidates all
  tokens issued before it. Reset codes are stored as sha256 hashes
  only, and the auth endpoints are rate-limited (login 5/minute,
  register 10/hour, forgot-password 5/hour, reset-password 10/hour
  per IP). Per-user scoping means one account cannot read, modify,
  or delete another's links (cross-user access returns 404). CORS is
  restricted to `ALLOWED_ORIGINS`.
- **Unlock tokens** — password-protected links are unlocked with a
  short-lived (5-minute) token; the link password itself is never
  sent back to the client.
- **Secrets** — Brevo and database credentials live only in `.env`
  (never committed — `.env.example` is the template).

## Limitations

- **Auth is deliberately minimal.** Registration is open, and there
  is **no email verification, no refresh tokens, and no
  payments/subscriptions**. Password reset (Brevo email OTP) and
  rate limiting on the auth endpoints are implemented. JWTs live in
  `localStorage` (not httpOnly cookies) and expire after 24 hours,
  after which the user logs in again.
- **Country in analytics is always "Unknown"** for now — there is no
  geo-IP database bundled, and inventing a country from an IP would
  be fake data. A MaxMind GeoLite2 lookup can be added later.
- Device / browser / OS come from simple user-agent parsing, not a
  full UA database.
- Rate limiting is in-memory per backend instance — with multiple
  instances each keeps its own counters, so the effective limit is
  N × the configured rate.
- Short links are only as short as their domain — on a free hosting
  domain (e.g. `*.onrender.com`) the links are long; a short custom
  domain is needed to match bit.ly-style short links.
- **MySQL was not verified live in the sandbox** (no MySQL server
  here). The schema and migration are dialect-agnostic and the code
  paths are identical, but the first real MySQL run should be
  treated as a verification step.
- **No real Brevo key was tested live.** The forgot-password email
  path is unit-tested with a mocked sender, but no live email has
  been sent yet.
- **Not yet deployed.** Render/Vercel deployment is documented in
  [`DEPLOYMENT.md`](DEPLOYMENT.md) but has not been performed.

## Roadmap

- Geo-IP lookup for country analytics (MaxMind GeoLite2).
- Custom domains per user for truly short links.
- Link preview cards and QR code customization (colors, logo).
- Bulk link import/export (CSV/JSON).
- Frontend tests (Vitest + Testing Library) — the backend has 234
  tests; the frontend currently has none.
- Email verification, refresh tokens, httpOnly-cookie token storage.
- Dark theme (the UI is light-only today).

## License

MIT — see [LICENSE](LICENSE).
