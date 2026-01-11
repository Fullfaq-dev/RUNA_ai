import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.api.src.lib.http_client import create_http_client, resolve_proxy  # noqa: E402


@pytest.mark.asyncio
async def test_create_http_client_uses_default_proxy_when_kind_unknown(monkeypatch):
	with patch("apps.api.src.config.proxy.get_proxy_settings", return_value=SimpleNamespace(PROXY_DEFAULT="http://proxy.default:8080", PROXY_OPENAI=None, PROXY_ANTHROPIC=None, PROXY_GEMINI=None, PROXY_FLUX=None, PROXY_MIDJOURNEY=None, PROXY_VEO=None, PROXY_OPENROUTER=None)):
		assert resolve_proxy("unknown") == "http://proxy.default:8080"
		client = create_http_client(kind="unknown")
		# default timeout from runtime is 25s
		assert float(client.timeout.connect) == 25.0
		await client.aclose()


@pytest.mark.asyncio
async def test_create_http_client_uses_specific_proxy(monkeypatch):
	with patch("apps.api.src.config.proxy.get_proxy_settings", return_value=SimpleNamespace(PROXY_DEFAULT=None, PROXY_OPENAI="http://proxy.openai:8080", PROXY_ANTHROPIC=None, PROXY_GEMINI=None, PROXY_FLUX=None, PROXY_MIDJOURNEY=None, PROXY_VEO=None, PROXY_OPENROUTER=None)):
		assert resolve_proxy("openai") == "http://proxy.openai:8080"
		client = create_http_client(kind="openai", timeout=10.0)
		assert float(client.timeout.connect) == 10.0
		await client.aclose()
