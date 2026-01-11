import sys
from pathlib import Path
import pytest


ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.platform.telegram.handlers_navigation import cmd_gpt  # noqa: E402
from apps.bot.src.platform.telegram.messages import M  # noqa: E402
from apps.bot.src.platform.telegram.keyboards import kb_start_terms  # noqa: E402
from apps.bot.src.services.users import has_accepted_terms, set_terms_accepted  # noqa: E402
from apps.api.src.domain.models import User  # noqa: E402
from apps.bot.src.config.tortoise import get_tortoise_config  # noqa: E402
from tortoise import Tortoise  # noqa: E402


class DummyUser:
    def __init__(self, id_: int) -> None:
        self.id = id_


class DummyMessage:
    def __init__(self, uid: int) -> None:
        self.from_user = DummyUser(uid)
        self.text = ""
        self.reply_markup = None

    async def answer(self, text, reply_markup=None):
        self.text = text
        self.reply_markup = reply_markup


@pytest.mark.asyncio
async def test_terms_guard_blocks_until_accepted(tmp_path):
    # init DB
    config = get_tortoise_config(db_url="sqlite://:memory:")
    await Tortoise.init(config=config)
    await Tortoise.generate_schemas()

    uid = 555
    # ensure no user yet
    assert await has_accepted_terms(uid) is False

    # command must show terms_required
    msg = DummyMessage(uid)
    await cmd_gpt(msg)
    assert msg.text == M["terms_required"]
    assert msg.reply_markup.__class__ == kb_start_terms().__class__

    # accept
    await set_terms_accepted(uid)
    assert await has_accepted_terms(uid) is True

    # now command proceeds
    msg2 = DummyMessage(uid)
    await cmd_gpt(msg2)
    assert msg2.text == M["txt_intro"]

    await Tortoise.close_connections()


