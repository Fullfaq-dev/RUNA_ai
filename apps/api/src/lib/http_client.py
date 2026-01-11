from __future__ import annotations

from typing import Optional

import httpx

from apps.api.src.config import proxy as proxy_config
from apps.api.src.config.runtime import runtime_settings


def _resolve_proxy(kind: Optional[str] = None) -> Optional[str]:
	k = (kind or '').strip().lower()
	ps = proxy_config.get_proxy_settings()
	return {
		'openai': ps.PROXY_OPENAI,
		'anthropic': ps.PROXY_ANTHROPIC,
		'gemini': ps.PROXY_GEMINI,
		'openrouter': ps.PROXY_OPENROUTER,
		'flux': ps.PROXY_FLUX,
		'midjourney': ps.PROXY_MIDJOURNEY,
		'veo': ps.PROXY_VEO,
	}.get(k, ps.PROXY_DEFAULT)


def resolve_proxy(kind: Optional[str] = None) -> Optional[str]:
	"""Публичная обёртка для тестов/переиспользования."""
	return _resolve_proxy(kind)


def create_http_client(kind: Optional[str] = None, timeout: Optional[float] = None) -> httpx.AsyncClient:
	proxy = _resolve_proxy(kind)
	to = timeout if timeout is not None else (runtime_settings.MITAI_ROUTE_TIMEOUT_MS / 1000.0)
	kwargs = {"timeout": to}
	if proxy:
		kwargs["proxy"] = proxy
	return httpx.AsyncClient(**kwargs)
