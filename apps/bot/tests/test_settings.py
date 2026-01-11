import sys
import importlib
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))


@pytest.mark.asyncio
async def test_settings_override_env(monkeypatch):
	monkeypatch.setenv("RATE_LIMIT_RPS", "5")
	monkeypatch.setenv("REDIS_URL", "redis://localhost:6380/1")
	# Reload module to re-read env
	import apps.bot.src.config.settings as settings_module
	importlib.reload(settings_module)
	assert settings_module.settings.RATE_LIMIT_RPS == 5
	assert settings_module.settings.REDIS_URL == "redis://localhost:6380/1"
