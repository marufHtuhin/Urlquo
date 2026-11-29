"""Urlquo FastAPI application entrypoint.

Lifespan: create tables, then bootstrap the admin user (unless TESTING).
Importing this module never starts anything network-facing.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from .config import settings, validate_secret_key
from .database import init_db
from .deps import bootstrap_admin
from .rate_limit import limiter
from .routers import admin, auth, links, public

validate_secret_key()


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    init_db()
    # Create/promote the admin user when ADMIN_EMAIL + ADMIN_PASSWORD
    # are set. No-op when the vars are unset, and never breaks startup
    # (see bootstrap_admin). Skipped entirely when TESTING.
    bootstrap_admin()
    yield


app = FastAPI(
    title="Urlquo",
    description="URL shortener + analytics",
    version="1.0.0",
    lifespan=lifespan,
)

# slowapi keeps its limiter on app.state; the rate-limit decorators read
# it from there.
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):  # noqa: ARG001
    """slowapi's default 429 is plain text; the API speaks JSON."""
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded. Please try again later."},
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(links.router)
app.include_router(admin.router)


@app.get("/")
def root():
    return {"status": "ok", "app": "Urlquo", "version": "1.0.0"}


@app.head("/")
def root_head():
    return Response(status_code=200)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.head("/health")
def health_head():
    return Response(status_code=200)


# Public router LAST: its GET /{code} redirect must not shadow /health, /, /docs, etc.
app.include_router(public.router)
