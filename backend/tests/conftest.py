"""Test process defaults. Set before the app reads the environment."""

from __future__ import annotations

import os

os.environ["ATRIUM_TESTING"] = "1"
os.environ.setdefault("GROQ_API_KEY", "")

import pytest
from fastapi.testclient import TestClient

VALID_SESSION = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


@pytest.fixture(scope="module")
def client():
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
