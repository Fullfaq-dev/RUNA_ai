import sys
from pathlib import Path
import pytest
import pytest_asyncio
from tortoise import Tortoise

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.config.tortoise import get_tortoise_config  # noqa: E402
from apps.api.src.domain.models import User, Dialog, Message  # noqa: E402


@pytest_asyncio.fixture
async def orm():
	config = get_tortoise_config(db_url="sqlite://:memory:")
	await Tortoise.init(config=config)
	await Tortoise.generate_schemas()
	yield
	await Tortoise.close_connections()


@pytest.mark.asyncio
async def test_crud_dialog_and_message(orm):
	# Create user
	user = await User.create(tg_id=12345, username="testuser")
	# Create dialog
	dialog = await Dialog.create(user=user, title="Тестовый диалог")
	assert dialog.id is not None
	# Create messages
	m1 = await Message.create(dialog=dialog, role="user", text="Привет")
	m2 = await Message.create(dialog=dialog, role="assistant", text="Здравствуйте!")
	# Query back
	dialogs = await Dialog.filter(user=user).prefetch_related("messages")
	assert len(dialogs) == 1
	msgs = await Message.filter(dialog=dialog).order_by("created_at").all()
	assert [m.role for m in msgs] == ["user", "assistant"]
	# Update
	dialog.title = "Обновлённый диалог"
	await dialog.save()
	fresh = await Dialog.get(id=dialog.id)
	assert fresh.title == "Обновлённый диалог"
	# Delete
	await m1.delete()
	left = await Message.filter(dialog=dialog).all()
	assert len(left) == 1
