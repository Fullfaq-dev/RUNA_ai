import pytest
from pydantic import ValidationError
from uuid import uuid4
from datetime import datetime, UTC

from apps.bot.src.schemas.user import UserOut, UserCreate
from apps.bot.src.schemas.dialog import DialogOut, DialogCreate
from apps.bot.src.schemas.message import MessageIn, MessageOut
from apps.bot.src.schemas.storage import PresignRequest, AttachmentMeta


def test_user_schemas():
    uid = uuid4()
    uo = UserOut(id=uid, tg_id=1001, username="alice", lang="ru", accepted_terms_at=None, balance_tokens=10)
    assert uo.id == uid
    uc = UserCreate(tg_id=1002, username=None, lang="en")
    assert uc.tg_id == 1002
    with pytest.raises(ValidationError):
        UserCreate(tg_id=0)


def test_dialog_schemas():
    did = uuid4()
    uid = uuid4()
    do = DialogOut(id=did, user_id=uid, title="t", provider_hint=None, created_at=datetime.now(UTC), last_message_at=None)
    assert do.user_id == uid
    dc = DialogCreate(user_id=uid, title="Hello")
    assert dc.title == "Hello"
    with pytest.raises(ValidationError):
        DialogCreate(user_id=uid, title="")


def test_message_schemas():
    did = uuid4()
    mi = MessageIn(dialog_id=did, role="user", text="hi")
    assert mi.role == "user"
    mo = MessageOut(id=1, dialog_id=did, role="assistant", text="ok", tokens_in=None, tokens_out=None, created_at=datetime.now(UTC))
    assert mo.id == 1
    with pytest.raises(ValidationError):
        MessageIn(dialog_id=did, role="", text="")


def test_storage_schemas():
    pr = PresignRequest(message_id=1, file_name="a.png", mime="image/png", size=10)
    assert pr.size == 10
    am = AttachmentMeta(s3_key="k", mime="text/plain", size=0)
    assert am.size == 0
    with pytest.raises(ValidationError):
        PresignRequest(message_id=1, file_name="a.png", mime="image/png", size=-1)
