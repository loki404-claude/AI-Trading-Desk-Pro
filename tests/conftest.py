"""Shared test setup: demo data only, a fresh temporary database per test, no real network or API keys."""
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

# Set (even to "") BEFORE config is imported: python-dotenv never overrides values that already exist,
# so a developer's real .env can never leak keys into the tests.
for _k in ("GEMINI_API_KEY", "GROQ_API_KEY", "AI_API_KEY", "AI_BASE_URL", "AI_MODEL", "NEWS_API_KEY", "MARKET_DATA_API_KEY"):
    os.environ[_k] = ""
os.environ["MARKET_DATA_PROVIDER"] = "demo"

import config  # noqa: E402


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    """Config pointing at a throw-away database/upload folder."""
    monkeypatch.setattr(config.Config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config.Config, "UPLOAD_DIR", tmp_path / "uploads")
    from services import market_data, news_service
    market_data._cache.clear()
    news_service._cache.clear()
    return config.Config


@pytest.fixture
def client(cfg):
    import app as app_module
    return app_module.create_app().test_client()


class FakeResponse:
    """Minimal stand-in for requests.Response."""
    def __init__(self, data=None, status=200, headers=None):
        self._data, self.status_code, self.headers = data, status, headers or {}

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data


@pytest.fixture
def fake():
    return FakeResponse
