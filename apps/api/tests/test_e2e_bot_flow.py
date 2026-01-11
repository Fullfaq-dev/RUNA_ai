import os
import sys
import importlib
from types import SimpleNamespace
from pathlib import Path

import pytest
from httpx import AsyncClient, ASGITransport

# PYTHONPATH root
ROOT_DIR = Path(__file__).resolve().parents[3]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.platform.telegram.app import create_dispatcher  # noqa: E402


class FakeBot:
	def __init__(self) -> None:
		self.sent = []
		self.edited = []
		self.answered = []

	# send_message used by Message.answer
	async def send_message(self, chat_id: int, text: str, **kwargs):
		self.sent.append({"chat_id": chat_id, "text": text, "kwargs": kwargs})
		return SimpleNamespace(message_id=100, chat=SimpleNamespace(id=chat_id))

	async def edit_message_text(self, chat_id: int, message_id: int, text: str, **kwargs):
		self.edited.append({"chat_id": chat_id, "message_id": message_id, "text": text, "kwargs": kwargs})
		return True

	async def answer_callback_query(self, callback_query_id: str, **kwargs):
		self.answered.append({"callback_query_id": callback_query_id, "kwargs": kwargs})
		return True


@pytest.mark.asyncio
async def test_e2e_start_accept_menu(monkeypatch):
	# Ensure secret is required
	monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "s3cr3t")
	# Build dispatcher with i18n middleware and routers
	dp = await create_dispatcher()
	fake_bot = FakeBot()

	# Patch webhook get_dp_bot to return our dispatcher and fake bot
	app_module = importlib.import_module("apps.api.src.webhook_app")
	monkeypatch.setattr(app_module, "get_dp_bot", lambda: (dp, fake_bot))
	importlib.reload(app_module)
	app = app_module.app

	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		# 1) /start command
		update_start = {
			"update_id": 1,
			"message": {
				"message_id": 10,
				"date": 0,
				"chat": {"id": 111, "type": "private"},
				"from": {"id": 111, "is_bot": False, "first_name": "T"},
				"text": "/start",
			},
		}
		r1 = await ac.post("/api/telegram/webhook", json=update_start, headers={"X-Telegram-Bot-Api-Secret-Token": "s3cr3t"})
		assert r1.status_code == 200
		assert any("Привет!" in m["text"] for m in fake_bot.sent)

		# 2) Accept callback
		update_cb = {
			"update_id": 2,
			"callback_query": {
				"id": "cbq-1",
				"from": {"id": 111, "is_bot": False, "first_name": "T"},
				"message": {
					"message_id": 11,
					"date": 0,
					"chat": {"id": 111, "type": "private"},
					"from": {"id": 999, "is_bot": True, "first_name": "Bot"},
					"text": "..",
				},
				"data": "a=accept",
			},
		}
		r2 = await ac.post("/api/telegram/webhook", json=update_cb, headers={"X-Telegram-Bot-Api-Secret-Token": "s3cr3t"})
		assert r2.status_code == 200
		# Expect edit to main menu message
		assert any("Добро пожаловать" in e["text"] for e in fake_bot.edited)
