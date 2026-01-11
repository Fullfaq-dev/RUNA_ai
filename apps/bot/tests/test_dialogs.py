import importlib
import pytest
import pytest_asyncio
from tortoise import Tortoise
from apps.api.src.domain.models import User, Dialog


@pytest_asyncio.fixture(autouse=True)
async def tortoise_conn():
    await Tortoise.init(config={
        "connections": {"default": "sqlite://:memory:"},
        "apps": {"models": {"models": ["apps.api.src.domain.models"], "default_connection": "default"}},
    })
    await Tortoise.generate_schemas()
    yield
    await Tortoise.close_connections()


class DummyUser:
    def __init__(self, id: int = 1001):
        self.id = id


class DummyMessage:
    def __init__(self, text: str = "/dialog_new"):
        self.text = text
        self.from_user = DummyUser()
        self._answers = []

    async def answer(self, text: str, reply_markup=None):
        self._answers.append(text)


@pytest.mark.asyncio
async def test_dialog_new_blocked_without_terms(monkeypatch):
    handlers = importlib.import_module("apps.bot.src.platform.telegram.handlers_menu")
    msg = DummyMessage()
    await handlers.cmd_dialog_new(msg)
    assert any("оферту" in a for a in msg._answers)


@pytest.mark.asyncio
async def test_dialog_new_creates_dialog(monkeypatch):
    # Примем оферту
    await User.create(tg_id=1001, username="alice", lang="ru", accepted_terms_at="2024-01-01T00:00:00Z")

    handlers = importlib.import_module("apps.bot.src.platform.telegram.handlers_menu")
    msg = DummyMessage()
    await handlers.cmd_dialog_new(msg)

    # Создан диалог
    dlg = await Dialog.get_or_none()
    assert dlg is not None
    assert any("Создан новый диалог" in a for a in msg._answers)
