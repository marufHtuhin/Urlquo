"""Shared link serialization helpers."""
from __future__ import annotations

from decimal import Decimal

from .config import settings
from .models import Link
from .schemas import LinkOut, SellerOut


def short_url_for(code: str) -> str:
    return f"{settings.SHORT_BASE_URL.rstrip('/')}/{code}"


def seller_out(link: Link) -> SellerOut | None:
    fields = (
        link.seller_title,
        link.seller_price_bdt,
        link.seller_bkash,
        link.seller_whatsapp,
        link.seller_description,
    )
    if all(v is None for v in fields):
        return None
    price = link.seller_price_bdt
    if price is not None and not isinstance(price, Decimal):
        price = Decimal(str(price))
    return SellerOut(
        title=link.seller_title,
        price_bdt=price,
        bkash_number=link.seller_bkash,
        whatsapp_number=link.seller_whatsapp,
        description=link.seller_description,
    )


def link_out(link: Link) -> LinkOut:
    price = link.seller_price_bdt
    if price is not None and not isinstance(price, Decimal):
        price = Decimal(str(price))
    return LinkOut(
        id=link.id,
        code=link.code,
        url=link.url,
        short_url=short_url_for(link.code),
        expires_at=link.expires_at,
        max_clicks=link.max_clicks,
        click_count=link.click_count,
        password_required=link.password_hash is not None,
        seller_title=link.seller_title,
        seller_price_bdt=price,
        seller_bkash=link.seller_bkash,
        seller_whatsapp=link.seller_whatsapp,
        seller_description=link.seller_description,
        seller=seller_out(link),
        created_at=link.created_at,
        updated_at=link.updated_at,
    )


def apply_seller(link: Link, seller) -> None:
    """Apply a SellerIn onto a Link (only non-None fields overwrite)."""
    if seller is None:
        return
    if seller.title is not None:
        link.seller_title = seller.title
    if seller.price_bdt is not None:
        link.seller_price_bdt = seller.price_bdt
    if seller.bkash_number is not None:
        link.seller_bkash = seller.bkash_number
    if seller.whatsapp_number is not None:
        link.seller_whatsapp = seller.whatsapp_number
    if seller.description is not None:
        link.seller_description = seller.description
