"""x402 payment protocol helpers for USDC on Base Sepolia testnet.

Prototype notes:
- Uses Base Sepolia (eip155:84532) testnet USDC by default.
- Never uses real funds or server-held payer private keys.
- Supports two verification modes:
  * "prototype" (default): validates the x402 payment header structure, network,
    asset, payTo address, and minimum amount locally without settling on-chain.
  * "facilitator": forwards payment verification to X402_FACILITATOR_URL.
"""

from __future__ import annotations

import base64
import json
import sqlite3
import uuid
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import Response
from fastapi.responses import JSONResponse

from app.config import Settings
from app.database import utc_now_iso


@dataclass(frozen=True)
class PaymentRequirement:
    resource: str
    description: str
    amount_usdc: float
    amount_atomic: str
    network: str
    network_name: str
    asset: str
    pay_to: str

    def to_x402_accept(self) -> dict[str, Any]:
        return {
            "scheme": "exact",
            "network": self.network,
            "maxAmountRequired": self.amount_atomic,
            "resource": self.resource,
            "description": self.description,
            "mimeType": "application/json",
            "payTo": self.pay_to,
            "maxTimeoutSeconds": 300,
            "asset": self.asset,
            "extra": {
                "name": "USDC",
                "version": "2",
                "networkName": self.network_name,
                "amountUsdc": self.amount_usdc,
                "testnetOnly": True,
            },
        }


def build_402_response(req: PaymentRequirement) -> JSONResponse:
    """Return a standards-aligned HTTP 402 Payment Required response."""
    payload = {
        "x402Version": 2,
        "error": "Payment required via x402 (USDC on Base Sepolia testnet).",
        "accepts": [req.to_x402_accept()],
    }
    encoded_header = base64.b64encode(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    return JSONResponse(
        status_code=402,
        content=payload,
        headers={
            "PAYMENT-REQUIRED": encoded_header,
            "X-Payment-Required": encoded_header,
        },
    )


def decode_payment_header(raw_header: str) -> dict[str, Any]:
    """Decode base64 JSON or raw JSON from X-PAYMENT / PAYMENT-SIGNATURE."""
    text = raw_header.strip()
    if text.startswith("{"):
        return json.loads(text)
    decoded = base64.b64decode(text).decode("utf-8")
    return json.loads(decoded)


@dataclass(frozen=True)
class VerifiedPayment:
    payment_id: str
    payer_address: str
    tx_reference: str
    network: str
    asset: str
    amount_usdc: float
    amount_atomic: str
    verify_mode: str


def verify_and_record_x402_payment(
    conn: sqlite3.Connection,
    settings: Settings,
    raw_header: str,
    requirement: PaymentRequirement,
    resource_type: str,
    resource_id: str,
) -> VerifiedPayment:
    """Validate an incoming x402 payment header and persist the transaction record."""
    try:
        payload = decode_payment_header(raw_header)
    except Exception as exc:
        raise ValueError(f"Malformed x402 payment header: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError("x402 payment payload must be a JSON object.")

    network = str(payload.get("network") or requirement.network)
    if network not in (requirement.network, requirement.network_name):
        raise ValueError(
            f"Unsupported network {network!r}; expected {requirement.network!r}."
        )

    asset = str(payload.get("asset") or requirement.asset)
    if asset.lower() != requirement.asset.lower():
        raise ValueError(
            f"Unsupported asset {asset!r}; expected USDC contract {requirement.asset!r}."
        )

    pay_to = str(payload.get("payTo") or payload.get("to") or requirement.pay_to)
    if pay_to.lower() != requirement.pay_to.lower():
        raise ValueError(
            f"Invalid payTo address {pay_to!r}; expected {requirement.pay_to!r}."
        )

    amount_atomic_str = str(
        payload.get("amount")
        or payload.get("value")
        or payload.get("maxAmountRequired")
        or "0"
    )
    try:
        amount_atomic = int(amount_atomic_str)
    except ValueError as exc:
        raise ValueError("Payment amount must be an integer in USDC atomic units (6 decimals).") from exc

    if amount_atomic < int(requirement.amount_atomic):
        raise ValueError(
            f"Insufficient x402 payment: got {amount_atomic} atomic units, need >= {requirement.amount_atomic}."
        )

    payer = str(payload.get("payer") or payload.get("from") or "0xPrototypePayer")
    tx_ref = str(payload.get("txHash") or payload.get("signature") or f"sim_tx_{uuid.uuid4().hex[:16]}")

    if settings.x402_verify_mode == "facilitator" and settings.x402_facilitator_url:
        resp = httpx.post(
            f"{settings.x402_facilitator_url.rstrip('/')}/verify",
            json={
                "x402Version": payload.get("x402Version", 2),
                "paymentHeader": raw_header,
                "paymentRequirements": requirement.to_x402_accept(),
            },
            timeout=15.0,
        )
        if resp.status_code != 200 or not resp.json().get("isValid"):
            raise ValueError(f"Facilitator rejected x402 payment: {resp.text[:200]}")

    payment_id = f"pay_{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO x402_payments (
            id, resource_type, resource_id, payer_address, network, asset,
            amount_usdc, amount_atomic, tx_reference, verify_mode, raw_payload_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payment_id,
            resource_type,
            resource_id,
            payer,
            requirement.network,
            requirement.asset,
            round(amount_atomic / 1_000_000.0, 6),
            str(amount_atomic),
            tx_ref,
            settings.x402_verify_mode,
            json.dumps(payload),
            utc_now_iso(),
        ),
    )
    conn.commit()
    return VerifiedPayment(
        payment_id=payment_id,
        payer_address=payer,
        tx_reference=tx_ref,
        network=requirement.network,
        asset=requirement.asset,
        amount_usdc=round(amount_atomic / 1_000_000.0, 6),
        amount_atomic=str(amount_atomic),
        verify_mode=settings.x402_verify_mode,
    )


def attach_payment_response_header(response: Response, payment: VerifiedPayment) -> None:
    """Attach x402 PAYMENT-RESPONSE header confirming settlement/verification."""
    receipt = {
        "success": True,
        "paymentId": payment.payment_id,
        "transaction": payment.tx_reference,
        "network": payment.network,
        "payer": payment.payer_address,
        "verifyMode": payment.verify_mode,
    }
    encoded = base64.b64encode(json.dumps(receipt).encode("utf-8")).decode("ascii")
    response.headers["PAYMENT-RESPONSE"] = encoded
    response.headers["X-Payment-Response"] = encoded
