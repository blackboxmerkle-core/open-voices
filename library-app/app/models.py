"""Pydantic models for API requests and responses."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254, examples=["creator@example.org"])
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


class VoiceOut(BaseModel):
    id: str
    name: str
    language: str
    language_code: str
    dialect: str
    region: str
    country: str
    city: str
    latitude: float
    longitude: float
    gender: str
    style: str
    description: str
    sample_phrase: str
    sample_duration_seconds: float
    sample_sha256: str
    licence_terms: str
    price_per_minute_usdc: float
    sample_price_usdc: float
    is_example_data: bool = True
    preview_url: str


class RegionOut(BaseModel):
    region: str
    country: str
    city: str
    latitude: float
    longitude: float
    languages: list[str]
    voice_count: int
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
    language: str
    minutes_remaining: float
    updated_at: str


class RenderRequest(BaseModel):
    voice_id: str = Field(..., examples=["ov-yor-001"])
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
    voice_name: str
    language: str
    sample_url: str
    sample_sha256: str
    sample_duration_seconds: float
    payment_ref: str
    network: str
    amount_usdc: float
    licence: LicenceOut
