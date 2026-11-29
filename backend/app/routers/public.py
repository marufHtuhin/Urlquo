"""Public (unauthenticated) routes: seller info, password unlock, redirect."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Click, Link
from ..schemas import PublicLinkOut, UnlockRequest, UnlockResponse
from ..security import create_unlock_token, decode_token, verify_password
from ..serializers import seller_out
from ..utils import parse_user_agent

router = APIRouter(tags=["public"])


def _find_by_code(db: Session, code: str) -> Link:
    link = db.query(Link).filter(Link.code == code).first()
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    return link


@router.get("/api/public/links/{code}", response_model=PublicLinkOut)
def public_link_info(code: str, db: Session = Depends(get_db)):
    link = _find_by_code(db, code)
    return PublicLinkOut(
        code=link.code,
        url=link.url,
        seller=seller_out(link),
        password_required=link.password_hash is not None,
        expired=link.is_expired,
    )


@router.post("/api/public/links/{code}/unlock", response_model=UnlockResponse)
def unlock_link(code: str, payload: UnlockRequest, db: Session = Depends(get_db)):
    link = _find_by_code(db, code)
    if link.password_hash is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This link has no password")
    if not verify_password(payload.password, link.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect password")
    return UnlockResponse(token=create_unlock_token(link.code))


@router.get("/{code}")
def redirect_short(code: str, request: Request, token: str | None = None, db: Session = Depends(get_db)):
    link = db.query(Link).filter(Link.code == code).first()
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Link not found")
    if link.is_expired:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Link has expired")
    if link.is_click_limit_reached:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Link click limit reached")
    if link.password_hash is not None:
        valid = False
        if token:
            payload = decode_token(token)
            if payload and payload.get("type") == "unlock" and payload.get("code") == link.code:
                valid = True
        if not valid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"password_required": True, "code": link.code},
            )
    parsed = parse_user_agent(request.headers.get("user-agent"))
    referrer = request.headers.get("referer")
    click = Click(
        link_id=link.id,
        referrer=referrer,
        user_agent=request.headers.get("user-agent"),
        device=parsed["device"],
        browser=parsed["browser"],
        os=parsed["os"],
        country="Unknown",
    )
    link.click_count = (link.click_count or 0) + 1
    db.add(click)
    db.commit()
    return RedirectResponse(url=link.url, status_code=302)
