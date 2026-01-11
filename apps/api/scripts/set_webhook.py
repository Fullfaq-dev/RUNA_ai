from __future__ import annotations

import asyncio
import os
from urllib.parse import urljoin

import httpx


async def set_webhook() -> int:
	token = os.environ.get("TELEGRAM_TOKEN", "").strip()
	secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "").strip()
	# Приоритет WEBAPP_BASE_URL; fallback на PUBLIC_BASE_URL
	base_url = os.environ.get("WEBAPP_BASE_URL", "").strip()
	if not token or not base_url:
		print("TELEGRAM_TOKEN and WEBAPP_BASE_URL are required")
		return 2

	webhook_url = urljoin(base_url.rstrip("/") + "/", "api/telegram/webhook")
	api_url = f"https://api.telegram.org/bot{token}/setWebhook"
	payload = {"url": webhook_url}
	if secret:
		payload["secret_token"] = secret

	async with httpx.AsyncClient(timeout=10) as client:
		resp = await client.post(api_url, data=payload)
		try:
			data = resp.json()
		except Exception:
			print(f"Bad response: {resp.status_code} {resp.text}")
			return 3
		if not data.get("ok"):
			print(f"Failed: {data}")
			return 1
		print(f"Webhook set: {webhook_url}")
		return 0


if __name__ == "__main__":
	raise SystemExit(asyncio.run(set_webhook()))
