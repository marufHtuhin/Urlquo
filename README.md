# ✂️ Urlquo — URL Shortener & Analytics

Short links with free analytics, password-protected links, one-time links, QR codes, and seller mini-pages for Facebook sellers — no paywall on any of it.

> **Live demo:** coming soon — backend on Render, frontend on Vercel (see [DEPLOYMENT.md](DEPLOYMENT.md)).
> Short links on the internet already exist (bit.ly, TinyURL). Urlquo is different on purpose: analytics are free for everyone, password + one-time links cost nothing here (they are paid features elsewhere), and a link can carry a **seller page** — price in ৳, bKash number and a WhatsApp order button — built for Bangladeshi Facebook sellers.

## Features

- **Short links** — custom alias or auto-generated 6-character code; validated URLs only.
- **Free analytics for every link** — total clicks, clicks by day (30-day chart), top referrers, devices, browsers, countries. All from real recorded clicks; nothing is faked or seeded.
- **Password-protected links** — bcrypt-hashed password; visitors unlock via a short-lived token, then get redirected.
- **One-time / self-destruct links** — set `max_clicks: 1` and the link returns `410 Gone` after the first click.
- **Expiry dates** — expired links return `410 Gone`.
- **Seller mini-page** — a link can carry a title, price (BDT), bKash number, WhatsApp number and description. Visitors opening `/s/{code}` see a product page with the price, a copyable bKash number and a WhatsApp order button.
- **QR code** — server-side PNG QR for every link.
- **Auth & isolation** — JWT (HS256, 24h) + bcrypt; each user sees only their own links. Creating links requires login; redirects and seller pages are public.
- **Forgot password** — 6-digit OTP code by email (Brevo, free), 10-minute expiry, 5 wrong guesses lock the code, at most 3 codes per email per hour. The endpoint always returns the same generic 200 so it can't be used to enumerate accounts. Changing or resetting a password kills all other sessions.
- **Admin panel (API)** — `GET /api/admin/stats`, users list/search/pagination, user detail with their links, activate/deactivate, hard-delete (with all their links, clicks and reset tokens), and a read-only all-links view. The admin account is bootstrapped at startup from `ADMIN_EMAIL` + `ADMIN_PASSWORD`.
- **Rate limiting** — slowapi, per IP (X-Forwarded-For aware): login 5/min, register 10/hr, forgot-password 5/hr, reset-password 10/hr; JSON 429s. Disabled under tests.

## Tech Stack

| Layer | Tech |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2 |
| Frontend | React 19, Vite 8, JavaScript, Tailwind v3, Axios, React Router 7, Recharts |
| Database | MySQL 8 / TiDB Cloud in production (TLS auto-configured); SQLite fallback for local dev and tests |
| Auth | JWT HS256 + bcrypt |
| Deploy | Backend: Render (Docker + Blueprint); Frontend: Vercel |

## Project Structure

```
urlquo/
├── backend/                 # FastAPI app
│   ├── app/
│   │   ├── main.py          # app factory, CORS, lifespan (admin bootstrap), / and /health (GET + HEAD)
│   │   ├── config.py        # env config, TiDB TLS, SECRET_KEY fail-fast
│   │   ├── models.py        # User, Link, Click, PasswordResetToken
│   │   ├── security.py      # bcrypt + JWT (access 24h, unlock 5 min)
│   │   ├── deps.py          # get_current_user (iat / deactivation checks), require_admin, bootstrap_admin
│   │   ├── rate_limit.py    # slowapi limiter (X-Forwarded-For aware, off under TESTING)
│   │   ├── services/
│   │   │   └── email_service.py  # Brevo password-reset OTP emails
│   │   ├── routers/
│   │   │   ├── auth.py      # register / login / me / change-password / forgot-password / reset-password
│   │   │   ├── admin.py     # /api/admin/* (stats, users, links)
│   │   │   ├── links.py     # CRUD, stats, QR
│   │   │   └── public.py    # seller info, unlock, GET /{code} redirect
│   │   └── ...
│   ├── alembic/             # migrations (0001_initial, 0002_v2_auth_admin)
│   ├── tests/               # pytest suite (234 tests)
│   └── requirements.txt
├── frontend/                # React + Vite SPA
│   └── src/
│       ├── pages/           # Dashboard, LinkDetail, Login, Register,
│       │                    # SellerPage (/s/:code), PasswordPage (/p/:code)
│       ├── lib/api.js       # Axios client, short-URL helpers
│       └── context/AuthContext.jsx
├── Dockerfile               # backend image (alembic upgrade head + uvicorn)
├── docker-compose.yml       # local MySQL 8 + backend
├── render.yaml              # Render Blueprint (free tier)
└── DEPLOYMENT.md            # Render + Vercel + TiDB steps
```

## API Overview

Base URL: `{API}/api` for JSON; short redirects live at the backend root (`/{code}`).

| Method & path | Auth | Description |
| --- | --- | --- |
| `GET /`, `GET /health` (+ `HEAD`) | — | Health check (`{"status":"ok"}`) |
| `POST /api/auth/register` | — | Create account → JWT (10/hr per IP) |
| `POST /api/auth/login` | — | Login → JWT (5/min per IP) |
| `GET /api/auth/me` | ✓ | Current user (includes `is_admin`) |
| `POST /api/auth/forgot-password` | — | Request a 6-digit reset code by email (5/hr per IP; always the same generic 200) |
| `POST /api/auth/reset-password` | — | Reset with `{email, otp, new_password}` (10/hr per IP; 5 wrong guesses lock the code) |
| `POST /api/auth/change-password` | ✓ | Change password → fresh JWT (old sessions killed) |
| `GET /api/admin/stats` | admin | Total users / links / clicks, links in last 30 days |
| `GET /api/admin/users` | admin | Paginated users, `?q=` search on email, `skip`/`limit` |
| `GET /api/admin/users/{id}` | admin | User detail + their links with click counts |
| `PATCH /api/admin/users/{id}` | admin | Activate/deactivate (`{is_active}`); cannot touch self or another admin |
| `DELETE /api/admin/users/{id}` | admin | Hard-delete user + their links, clicks, reset tokens; cannot delete self or another admin |
| `GET /api/admin/links` | admin | Read-only all links, `?user_id=` filter, `skip`/`limit`, includes owner email |
| `POST /api/links` | ✓ | Create short link (alias, expiry, max_clicks, password, seller fields) |
| `GET /api/links` | ✓ | List own links (skip/limit) |
| `GET /api/links/{id}` | ✓ | One link (own only) |
| `PATCH /api/links/{id}` | ✓ | Update expiry / max_clicks / seller / password |
| `DELETE /api/links/{id}` | ✓ | Delete link |
| `GET /api/links/{id}/stats` | ✓ | Clicks by day, referrers, devices, browsers, countries |
| `GET /api/links/{id}/qr` | ✓ | QR code PNG |
| `GET /api/public/links/{code}` | — | Public link info + seller fields |
| `POST /api/public/links/{code}/unlock` | — | Unlock a password link → 5-min token |
| `GET /{code}` | — | 302 redirect (records the click); 404 unknown, 410 expired/limit reached, 401 password required |

Redirect responses: unknown code → `404`; expired or click limit reached → `410 Gone`; password-protected without a valid `?token=` → `401 {"password_required": true}`.

## Quick Start

### Backend (local, SQLite)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # edit SECRET_KEY for real use
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### Backend (local, MySQL via Docker)

```bash
docker compose up --build
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env   # VITE_API_BASE_URL=http://localhost:8000/api
npm run dev            # http://localhost:5173
npm run build          # production build
```

### Tests

```bash
cd backend
.venv/bin/python -m pytest tests/ -q
# 234 passed
```

## Configuration

| Variable | Default | Notes |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./urlquo.db` | `mysql://` is rewritten to `mysql+pymysql://`; TiDB TLS auto-configured for `*.tidbcloud.com` |
| `SECRET_KEY` | `dev-secret-change-me` | **Required in production** — app fails fast if missing or still the dev default |
| `APP_ENV` | `development` | `production` on Render |
| `SHORT_BASE_URL` | `http://localhost:8000` | Public base used to build short URLs (Render URL in prod) |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Comma-separated CORS origins — set to the Vercel URL in prod |
| `BREVO_API_KEY` | — | Brevo API key for password-reset emails; when unset, forgot-password still returns 200 but no email is sent |
| `EMAIL_FROM` | — | Verified Brevo sender address (a verified Gmail address works — no domain needed) |
| `ADMIN_EMAIL` | — | Admin bootstrap: when set together with `ADMIN_PASSWORD`, startup creates (or promotes) this admin user |
| `ADMIN_PASSWORD` | — | Password for the bootstrapped admin account |
| `TESTING` | `0` | `1` disables rate limiting and skips the admin bootstrap (set by CI / pytest; never in production) |
| `VITE_API_BASE_URL` | `http://localhost:8000/api` | Frontend: API base, **must include `/api`** |

## Admin account

Set `ADMIN_EMAIL` + `ADMIN_PASSWORD` on Render (or in `.env` locally) and
restart — startup creates that user as an admin, or promotes the existing
account with that email. The admin can then use the `/api/admin/*`
endpoints (see the API table above). There is no demo account. Admins
cannot deactivate or delete themselves or another admin, and cannot
change another user's password.

## Honest limitations

- **Country in analytics is always "Unknown"** for now — there is no geo-IP database bundled, and inventing a country from an IP would be fake data. A MaxMind GeoLite2 lookup can be added later.
- Device / browser / OS come from simple user-agent parsing, not a full UA database.
- Rate limiting is in-memory per backend instance — with multiple Render instances each keeps its own counters, so the effective limit is N × the configured rate.
- Render free tier sleeps after inactivity — the first request after idle can take ~30s (UptimeRobot on `/health` keeps it warm).

## License

MIT
