from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from apps.api.src.config.runtime import RuntimeSettings


@dataclass
class AttachmentMeta:
	filename: Optional[str]
	mime: Optional[str]
	size_bytes: int


class AttachmentValidationError(Exception):
	pass


def validate_attachment(meta: AttachmentMeta) -> None:
	settings = RuntimeSettings()
	max_bytes = int(settings.MITAI_ATTACHMENT_MAX_MB) * 1024 * 1024
	if meta.size_bytes > max_bytes:
		raise AttachmentValidationError(f"Attachment too large: {meta.size_bytes} bytes > {max_bytes}")

	mime = (meta.mime or '').lower()
	if mime and mime not in settings.allowed_mime_list():
		raise AttachmentValidationError(f"Mime not allowed: {mime}")

	ext = ''
	if meta.filename and '.' in meta.filename:
		ext = meta.filename.rsplit('.', 1)[-1].lower()
	if ext and ext not in settings.allowed_ext_list():
		raise AttachmentValidationError(f"Extension not allowed: .{ext}")
