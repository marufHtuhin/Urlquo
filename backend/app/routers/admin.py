"""Admin endpoints: platform-wide user and link management.

Every endpoint requires ``require_admin`` (401 unauthenticated, 403
non-admin). Admins can list users and links, inspect one user,
activate/deactivate non-admin users, and hard-delete non-admin users
with all their data. Admins cannot deactivate or delete themselves or
another admin, and cannot change another user's password — those are
deliberately out of scope.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_admin
from ..models import Click, Link, PasswordResetToken, User
from ..schemas import (
    AdminLinkOut,
    AdminStatsOut,
    AdminUserDetailOut,
    AdminUserLinkOut,
    AdminUserOut,
    AdminUserUpdate,
    PaginatedResponse,
)
from ..serializers import short_url_for

logger = logging.getLogger("urlquo.admin")

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User {user_id} not found")
    return user


def _link_ids(db: Session, user_id: int) -> list[int]:
    return [
        row[0]
        for row in db.query(Link.id).filter(Link.user_id == user_id).all()
    ]


def _click_count(db: Session, link_ids: list[int]) -> int:
    if not link_ids:
        return 0
    return db.query(Click).filter(Click.link_id.in_(link_ids)).count()


def _user_summary(db: Session, user: User) -> AdminUserOut:
    link_ids = _link_ids(db, user.id)
    return AdminUserOut(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        is_admin=user.is_admin,
        created_at=user.created_at,
        link_count=len(link_ids),
        click_count=_click_count(db, link_ids),
    )


@router.get("/stats", response_model=AdminStatsOut)
def get_stats(db: Session = Depends(get_db)) -> AdminStatsOut:
    thirty_days_ago = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
    return AdminStatsOut(
        total_users=db.query(User).count(),
        total_links=db.query(Link).count(),
        total_clicks=db.query(Click).count(),
        links_last_30_days=db.query(Link).filter(Link.created_at >= thirty_days_ago).count(),
    )


@router.get("/users", response_model=PaginatedResponse)
def list_users(
    q: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse:
    query = db.query(User)
    if q:
        # Users have no display name; search is on email only.
        query = query.filter(User.email.ilike(f"%{q}%"))
    total = query.count()
    users = query.order_by(User.id.asc()).offset(skip).limit(limit).all()
    return PaginatedResponse(
        items=[_user_summary(db, user) for user in users],
        total=total,
        page=skip // limit + 1,
        page_size=limit,
    )


@router.get("/users/{user_id}", response_model=AdminUserDetailOut)
def get_user(user_id: int, db: Session = Depends(get_db)) -> AdminUserDetailOut:
    user = _get_user_or_404(db, user_id)
    links = (
        db.query(Link)
        .filter(Link.user_id == user.id)
        .order_by(Link.id.asc())
        .all()
    )
    summary = _user_summary(db, user)
    return AdminUserDetailOut(
        **summary.model_dump(),
        links=[
            AdminUserLinkOut(
                id=link.id,
                code=link.code,
                url=link.url,
                click_count=link.click_count,
                created_at=link.created_at,
                expires_at=link.expires_at,
            )
            for link in links
        ],
    )


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
) -> AdminUserOut:
    user = _get_user_or_404(db, user_id)
    if user.id == current_admin.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot deactivate themselves",
        )
    if user.is_admin and user.id != current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot change another admin's status",
        )
    user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    logger.info(
        "admin user updated id=%s is_active=%s by admin_id=%s",
        user.id,
        user.is_active,
        current_admin.id,
    )
    return _user_summary(db, user)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_admin),
) -> Response:
    user = _get_user_or_404(db, user_id)
    if user.id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot delete themselves",
        )
    if user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admins cannot delete another admin",
        )
    link_ids = _link_ids(db, user.id)
    # Explicit ordered deletes — do NOT rely on DB cascade: TiDB parses
    # FK DDL but does not enforce FKs, so orphaned rows would otherwise
    # survive. Clicks go before links (clicks reference links).
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id
    ).delete(synchronize_session=False)
    if link_ids:
        db.query(Click).filter(Click.link_id.in_(link_ids)).delete(
            synchronize_session=False
        )
    db.query(Link).filter(Link.user_id == user.id).delete(
        synchronize_session=False
    )
    # Capture before deleting: the object is expired after commit and
    # its attributes can no longer be read.
    deleted_id, deleted_email = user.id, user.email
    db.delete(user)
    db.commit()
    logger.info(
        "admin user deleted id=%s email=%s by admin_id=%s",
        deleted_id,
        deleted_email,
        current_admin.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/links", response_model=PaginatedResponse)
def list_links(
    user_id: int | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse:
    query = db.query(Link)
    if user_id is not None:
        query = query.filter(Link.user_id == user_id)
    total = query.count()
    links = query.order_by(Link.id.desc()).offset(skip).limit(limit).all()
    owner_ids = {link.user_id for link in links}
    owners = {}
    if owner_ids:
        owners = {
            u.id: u.email
            for u in db.query(User).filter(User.id.in_(owner_ids)).all()
        }
    return PaginatedResponse(
        items=[
            AdminLinkOut(
                id=link.id,
                code=link.code,
                url=link.url,
                short_url=short_url_for(link.code),
                user_id=link.user_id,
                owner_email=owners.get(link.user_id),
                click_count=link.click_count,
                created_at=link.created_at,
                expires_at=link.expires_at,
                max_clicks=link.max_clicks,
            )
            for link in links
        ],
        total=total,
        page=skip // limit + 1,
        page_size=limit,
    )
