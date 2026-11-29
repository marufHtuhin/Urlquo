"""Pydantic v2 schemas for Urlquo."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class UserOut(BaseModel):
    id: int
    email: str
    is_admin: bool = False


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    otp: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=1)


class ResetPasswordResponse(BaseModel):
    message: str


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=1)


class ChangePasswordResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Admin ---
class AdminStatsOut(BaseModel):
    total_users: int
    total_links: int
    total_clicks: int
    links_last_30_days: int


class AdminUserOut(BaseModel):
    id: int
    email: str
    is_active: bool
    is_admin: bool
    created_at: datetime
    link_count: int
    click_count: int


class AdminUserLinkOut(BaseModel):
    id: int
    code: str
    url: str
    click_count: int
    created_at: datetime
    expires_at: datetime | None = None


class AdminUserDetailOut(AdminUserOut):
    links: list[AdminUserLinkOut] = []


class AdminUserUpdate(BaseModel):
    is_active: bool


class AdminLinkOut(BaseModel):
    id: int
    code: str
    url: str
    short_url: str
    user_id: int
    owner_email: str | None = None
    click_count: int
    created_at: datetime
    expires_at: datetime | None = None
    max_clicks: int | None = None


class PaginatedResponse(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


# --- Seller ---
class SellerIn(BaseModel):
    title: str | None = None
    price_bdt: Decimal | None = None
    bkash_number: str | None = None
    whatsapp_number: str | None = None
    description: str | None = None


class SellerOut(BaseModel):
    title: str | None = None
    price_bdt: Decimal | None = None
    bkash_number: str | None = None
    whatsapp_number: str | None = None
    description: str | None = None


# --- Links ---
class LinkCreate(BaseModel):
    url: str
    alias: str | None = None
    expires_at: datetime | None = None
    max_clicks: int | None = None
    password: str | None = None
    seller: SellerIn | None = None


class LinkUpdate(BaseModel):
    expires_at: datetime | None = None
    max_clicks: int | None = None
    password: str | None = None
    seller: SellerIn | None = None


class LinkOut(BaseModel):
    id: int
    code: str
    url: str
    short_url: str
    expires_at: datetime | None = None
    max_clicks: int | None = None
    click_count: int
    password_required: bool
    seller_title: str | None = None
    seller_price_bdt: Decimal | None = None
    seller_bkash: str | None = None
    seller_whatsapp: str | None = None
    seller_description: str | None = None
    seller: SellerOut | None = None
    created_at: datetime
    updated_at: datetime


class PublicLinkOut(BaseModel):
    code: str
    url: str
    seller: SellerOut | None = None
    password_required: bool
    expired: bool


class UnlockRequest(BaseModel):
    password: str = Field(min_length=1)


class UnlockResponse(BaseModel):
    token: str


# --- Stats ---
class DayClicks(BaseModel):
    date: str
    clicks: int


class ReferrerItem(BaseModel):
    referrer: str
    clicks: int


class DeviceItem(BaseModel):
    device: str
    clicks: int


class BrowserItem(BaseModel):
    browser: str
    clicks: int


class CountryItem(BaseModel):
    country: str
    clicks: int


class StatsOut(BaseModel):
    total_clicks: int
    by_day: list[DayClicks]
    referrers: list[ReferrerItem]
    devices: list[DeviceItem]
    browsers: list[BrowserItem]
    countries: list[CountryItem]
