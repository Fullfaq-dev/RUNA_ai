from __future__ import annotations

from pydantic import BaseModel, Field


class AttachmentMeta(BaseModel):
    s3_key: str
    mime: str
    size: int = Field(ge=0)


class PresignRequest(BaseModel):
    message_id: int
    file_name: str
    mime: str
    size: int = Field(ge=0)
