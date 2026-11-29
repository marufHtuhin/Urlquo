"""Authenticated link CRUD, stats, and QR routes."""
from __future__ import annotations

import io
from datetime import date, datetime, timedelta, timezone

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Click, Link, User
from ..schemas import (
    BrowserItem,
    CountryItem,
    DayClicks,
    DeviceItem,
    LinkCreate,
    LinkOut,
    LinkUpdate,
    ReferrerItem,
    StatsOut,
)
from ..security import hash_password
from ..serializers import apply_seller, link_out, short_url_for
from ..utils import generate_code, is_valid_alias, is_valid_url

router = APIRouter(prefix="/api/links", tags=["links"])


def _get_own_link(db: Session, link_id: int, user: User) -> Link:
    link = db.query(Link).filter(Link.id == link_id, Link.user_id == user.id).first()
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    return link


def _normalize_expires(expires_at: datetime | None) -> datetime | None:
    if expires_at is None:
        return None
    if expires_at.tzinfo is not None:
        return expires_at.astimezone(timezone.utc).replace(tzinfo=None)
    return expires_at


@router.post("", response_model=LinkOut, status_code=status.HTTP_201_CREATED)
def create_link(payload: LinkCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not is_valid_url(payload.url):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid URL: must be a valid http:// or https:// URL")
    if payload.max_clicks is not None and payload.max_clicks < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="max_clicks must be >= 1")
    if payload.password is not None and len(payload.password) < 4:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must be at least 4 characters")

    if payload.alias is not None:
        if not is_valid_alias(payload.alias):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid alias: 3-30 characters, letters, digits, '-' and '_' only",
            )
        if db.query(Link).filter(Link.code == payload.alias).first() is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Alias already in use")
        code = payload.alias
    else:
        code = None
        for _ in range(10):
            candidate = generate_code(6)
            if db.query(Link).filter(Link.code == candidate).first() is None:
                code = candidate
                break
        if code is None:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not generate a unique code")

    link = Link(
        user_id=current_user.id,
        code=code,
        url=payload.url,
        password_hash=hash_password(payload.password) if payload.password else None,
        expires_at=_normalize_expires(payload.expires_at),
        max_clicks=payload.max_clicks,
        click_count=0,
    )
    if payload.seller is not None:
        link.seller_title = payload.seller.title
        link.seller_price_bdt = payload.seller.price_bdt
        link.seller_bkash = payload.seller.bkash_number
        link.seller_whatsapp = payload.seller.whatsapp_number
        link.seller_description = payload.seller.description
    db.add(link)
    db.commit()
    db.refresh(link)
    return link_out(link)


@router.get("", response_model=list[LinkOut])
def list_links(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    links = (
        db.query(Link)
        .filter(Link.user_id == current_user.id)
        .order_by(Link.created_at.desc(), Link.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [link_out(l) for l in links]


@router.get("/{link_id}", response_model=LinkOut)
def get_link(link_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return link_out(_get_own_link(db, link_id, current_user))


@router.patch("/{link_id}", response_model=LinkOut)
def update_link(
    link_id: int,
    payload: LinkUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    link = _get_own_link(db, link_id, current_user)
    if payload.max_clicks is not None and payload.max_clicks < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="max_clicks must be >= 1")
    # Use model_fields_set so explicit nulls (clearing) are honoured.
    fields = payload.model_fields_set
    if "expires_at" in fields:
        link.expires_at = _normalize_expires(payload.expires_at)
    if "max_clicks" in fields:
        link.max_clicks = payload.max_clicks
    if "password" in fields:
        if payload.password is None or payload.password == "":
            link.password_hash = None
        elif len(payload.password) < 4:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password must be at least 4 characters")
        else:
            link.password_hash = hash_password(payload.password)
    if "seller" in fields and payload.seller is not None:
        apply_seller(link, payload.seller)
    db.commit()
    db.refresh(link)
    return link_out(link)


@router.delete("/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_link(link_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    link = _get_own_link(db, link_id, current_user)
    db.delete(link)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{link_id}/stats", response_model=StatsOut)
def link_stats(link_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    link = _get_own_link(db, link_id, current_user)
    clicks = db.query(Click).filter(Click.link_id == link.id).all()

    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(29, -1, -1)]
    per_day: dict[date, int] = {d: 0 for d in days}
    for c in clicks:
        d = c.clicked_at.date() if c.clicked_at else None
        if d in per_day:
            per_day[d] += 1
    by_day = [DayClicks(date=d.isoformat(), clicks=per_day[d]) for d in days]

    def _group(attr: str, key_name: str, model, limit: int | None = None):
        counts: dict[str, int] = {}
        for c in clicks:
            val = getattr(c, attr) or "Unknown"
            counts[val] = counts.get(val, 0) + 1
        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if limit is not None:
            ordered = ordered[:limit]
        return [model(**{key_name: k, "clicks": v}) for k, v in ordered]

    return StatsOut(
        total_clicks=len(clicks),
        by_day=by_day,
        referrers=_group("referrer", "referrer", ReferrerItem, limit=10),
        devices=_group("device", "device", DeviceItem),
        browsers=_group("browser", "browser", BrowserItem),
        countries=_group("country", "country", CountryItem),
    )


@router.get("/{link_id}/qr")
def link_qr(link_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    link = _get_own_link(db, link_id, current_user)
    img = qrcode.make(short_url_for(link.code))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")
