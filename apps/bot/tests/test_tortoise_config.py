import sys
from pathlib import Path
import pytest
import pytest_asyncio
from tortoise import Tortoise

# Поднять корень репозитория в PYTHONPATH
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.config.tortoise import get_tortoise_config  # noqa: E402


@pytest_asyncio.fixture
async def tortoise_conn():
	config = get_tortoise_config(db_url="sqlite://:memory:")
	await Tortoise.init(config=config)
	await Tortoise.generate_schemas()
	yield
	await Tortoise.close_connections()


@pytest.mark.asyncio
async def test_get_tortoise_config_sqlite_memory(tortoise_conn):
	config = get_tortoise_config(db_url="sqlite://:memory:")
	assert config["connections"]["default"].startswith("sqlite://")
	apps = config["apps"]["models"]["models"]
	assert "apps.bot.src.db.models" in apps
	assert "apps.api.src.domain.models" in apps


@pytest.mark.asyncio
async def test_flux_prediction_model_registered(tortoise_conn):
	"""Проверка, что модель FluxPrediction из API доступна в боте"""
	from apps.api.src.domain.models import FluxPrediction
	
	# Проверяем, что модель имеет подключение к БД
	assert FluxPrediction._meta.default_connection == "default"
	
	# Проверяем, что можем создать запись (база в памяти)
	from apps.api.src.domain.models import User
	
	# Создаем тестового пользователя
	user = await User.create(
		tg_id=12345,
		first_name="Test",
		last_name="User",
		username="testuser",
		locale="ru"
	)
	
	# Создаем FluxPrediction
	prediction = await FluxPrediction.create(
		prediction_id="test_pred_123",
		user_id=user.id,
		tg_id=user.tg_id,
		chat_id=12345,
		prompt="test prompt",
		model_id="flux-schnell",
		status="starting"
	)
	
	assert prediction.id is not None
	assert prediction.prediction_id == "test_pred_123"
