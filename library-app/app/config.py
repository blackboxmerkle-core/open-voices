"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    app_title: str = "Open Voices Library App"
    app_version: str = "0.1.0"
    database_path: Path = Path(os.getenv("DATABASE_PATH", "data/library.db"))
    audio_storage_dir: Path = Path(os.getenv("AUDIO_STORAGE_DIR", "data/audio"))
    renderer_backend: str = os.getenv("RENDERER_BACKEND", "stub")

    # x402 & Base Sepolia USDC settings (testnet only)
    x402_network: str = os.getenv("X402_NETWORK", "eip155:84532")
    x402_network_name: str = os.getenv("X402_NETWORK_NAME", "base-sepolia")
    x402_usdc_asset: str = os.getenv(
        "X402_USDC_ASSET", "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
    )
    x402_pay_to: str = os.getenv(
        "X402_PAY_TO", "0x000000000000000000000000000000000000dEaD"
    )
    x402_sample_price_usdc: float = float(os.getenv("X402_SAMPLE_PRICE_USDC", "0.50"))
    x402_minute_price_usdc: float = float(os.getenv("X402_MINUTE_PRICE_USDC", "0.25"))
    x402_verify_mode: str = os.getenv("X402_VERIFY_MODE", "prototype")
    x402_facilitator_url: str = os.getenv("X402_FACILITATOR_URL", "")

    allow_stub_checkout: bool = _env_bool("ALLOW_STUB_CHECKOUT", True)

    @property
    def sample_price_atomic(self) -> str:
        """USDC uses 6 decimal places."""
        return str(int(round(self.x402_sample_price_usdc * 1_000_000)))

    def minute_price_atomic(self, minutes: float) -> str:
        return str(int(round(self.x402_minute_price_usdc * minutes * 1_000_000)))


def get_settings() -> Settings:
    """Build settings freshly from current environment (supports test overrides)."""
    return Settings(
        database_path=Path(os.getenv("DATABASE_PATH", "data/library.db")),
        audio_storage_dir=Path(os.getenv("AUDIO_STORAGE_DIR", "data/audio")),
        renderer_backend=os.getenv("RENDERER_BACKEND", "stub"),
        x402_network=os.getenv("X402_NETWORK", "eip155:84532"),
        x402_network_name=os.getenv("X402_NETWORK_NAME", "base-sepolia"),
        x402_usdc_asset=os.getenv(
            "X402_USDC_ASSET", "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
        ),
        x402_pay_to=os.getenv(
            "X402_PAY_TO", "0x000000000000000000000000000000000000dEaD"
        ),
        x402_sample_price_usdc=float(os.getenv("X402_SAMPLE_PRICE_USDC", "0.50")),
        x402_minute_price_usdc=float(os.getenv("X402_MINUTE_PRICE_USDC", "0.25")),
        x402_verify_mode=os.getenv("X402_VERIFY_MODE", "prototype"),
        x402_facilitator_url=os.getenv("X402_FACILITATOR_URL", ""),
        allow_stub_checkout=_env_bool("ALLOW_STUB_CHECKOUT", True),
    )
