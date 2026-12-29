"""Pytest fixtures providing an isolated SQLite DB and audio dir per test."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test_library.db"
    audio_dir = tmp_path / "audio"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("AUDIO_STORAGE_DIR", str(audio_dir))
    monkeypatch.setenv("RENDERER_BACKEND", "stub")
    monkeypatch.setenv("X402_NETWORK", "eip155:84532")
    monkeypatch.setenv("X402_NETWORK_NAME", "base-sepolia")
    monkeypatch.setenv("X402_USDC_ASSET", "0x036CbD53842c5426634e7929541eC2318f3dCF7e")
    monkeypatch.setenv("X402_PAY_TO", "0x000000000000000000000000000000000000dEaD")
    monkeypatch.setenv("X402_VERIFY_MODE", "prototype")
    monkeypatch.setenv("ALLOW_STUB_CHECKOUT", "true")

    app = create_app()
    with TestClient(app) as tc:
        yield tc
