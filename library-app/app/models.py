"""Pydantic models for API requests and responses."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(..., examples=["producer@example.com"])
    password: str = Field(..., min_length=1)

class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8)
    display_name: str | None = Field(default=None, max_length=120)


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str
    created_at: str


class LoginResponse(BaseModel):
    user: UserOut
    session_token: str
    auth_mode: str = "prototype-email-session"


class ClipOut(BaseModel):
    clip_length: str
    target_duration_seconds: float
    sha256: str
    preview_url: str


class VoiceOut(BaseModel):
    """One sample set: English spoken with one ethnic group's accent."""

    id: str
    sample_id: str
    name: str
    spoken_language: str
    spoken_language_iso639_3: str
    bcp47: str
    bcp47_private_use: str
    country: str
    country_iso3166: str
    region: str
    pilot_role: str
    ethnic_group: str
    gender: str
    age_group: str
    age_range: str
    city: str
    latitude: float
    longitude: float
    sample_duration_seconds: float
    sample_sha256: str
    clips: list[ClipOut]
    consent_status: str
    id_verification_status: str
    approval_status: str
    provenance: dict[str, Any]
    licence_terms: str
    licence_type: str = "buyout"
    price_per_minute_usdc: float
    sample_price_usdc: float
    is_example_data: bool = True
    preview_url: str


class RegionOut(BaseModel):
    """Coverage of one country in the catalogue."""

    country: str
    country_iso3166: str
    region: str
    pilot_role: str
    city: str
    latitude: float
    longitude: float
    ethnic_groups: list[str]
    set_count: int
    voice_ids: list[str]


class MinutePurchaseRequest(BaseModel):
    minutes: float = Field(..., gt=0, le=1000, examples=[10.0])
    checkout_mode: str = Field(
        default="stub",
        description="Use 'stub' for prototype web checkout or 'x402' for x402 Base Sepolia USDC payment.",
    )


class MinuteBalanceOut(BaseModel):
    voice_id: str
    voice_name: str
    ethnic_group: str
    country: str
    minutes_remaining: float
    updated_at: str


class RenderRequest(BaseModel):
    voice_id: str = Field(..., examples=["en-ZM-x-bemba-f-adult-lusaka-20261229-001"])
    script_text: str = Field(..., min_length=1, max_length=12000)


class LicenceOut(BaseModel):
    id: str
    licence_type: str
    voice_id: str
    holder_id: str
    content_sha256: str
    terms: str
    payment_ref: str
    metadata: dict[str, Any]
    issued_at: str


class RenderOut(BaseModel):
    id: str
    voice_id: str
    voice_name: str
    rendered_language: str = "en"
    accent: str
    script_text: str
    duration_seconds: float
    minutes_deducted: float
    minutes_remaining: float
    sha256_hash: str
    renderer_name: str
    is_stub_renderer: bool
    audio_url: str
    licence: LicenceOut
    created_at: str


class SamplePurchaseOut(BaseModel):
    voice_id: str
    sample_id: str
    voice_name: str
    ethnic_group: str
    country: str
    bcp47: str
    clips: list[ClipOut]
    sample_url: str
    sample_sha256: str
    payment_ref: str
    network: str
    amount_usdc: float
    licence: LicenceOut
