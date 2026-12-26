"""Let tests import the project's modules, and give each test a fresh pretend Okta."""

import sys
import threading
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT), str(PROJECT.parent / "data")]

from mock_okta import TOKEN, MockOkta
from okta_client import OktaClient


@pytest.fixture
def okta():
    server = MockOkta()
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def client(okta):
    return OktaClient(okta.url, TOKEN, sleep=lambda seconds: None)


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for name in ("DRY_RUN", "GRACE_DAYS", "MAX_REMOVALS", "MAX_ACCOUNTS", "OKTA_ORG_URL", "OKTA_API_TOKEN",
                 "OKTA_LAB_MAILBOX"):
        monkeypatch.delenv(name, raising=False)
