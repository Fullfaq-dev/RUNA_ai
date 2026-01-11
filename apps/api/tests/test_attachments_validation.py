import importlib

from apps.api.src.services.attachments import AttachmentMeta, validate_attachment, AttachmentValidationError


def test_validate_attachment_ok(monkeypatch):
	monkeypatch.setenv("MITAI_ATTACHMENT_MAX_MB", "20")
	monkeypatch.setenv("MITAI_ATTACHMENT_ALLOWED_MIME", "image/png,image/jpeg")
	monkeypatch.setenv("MITAI_ATTACHMENT_ALLOWED_EXT", "png,jpg")

	runtime = importlib.import_module("apps.api.src.config.runtime")
	importlib.reload(runtime)
	attachments = importlib.import_module("apps.api.src.services.attachments")
	importlib.reload(attachments)

	meta = attachments.AttachmentMeta(filename="pic.png", mime="image/png", size_bytes=1024)
	attachments.validate_attachment(meta)  # не должно кидать


def test_validate_attachment_too_large(monkeypatch):
	monkeypatch.setenv("MITAI_ATTACHMENT_MAX_MB", "1")
	runtime = importlib.import_module("apps.api.src.config.runtime")
	importlib.reload(runtime)
	attachments = importlib.import_module("apps.api.src.services.attachments")
	importlib.reload(attachments)

	meta = attachments.AttachmentMeta(filename="a.jpg", mime="image/jpeg", size_bytes=2 * 1024 * 1024)
	try:
		attachments.validate_attachment(meta)
		assert False, "must raise"
	except attachments.AttachmentValidationError:
		pass


def test_validate_attachment_bad_mime_ext(monkeypatch):
	monkeypatch.setenv("MITAI_ATTACHMENT_ALLOWED_MIME", "image/png")
	monkeypatch.setenv("MITAI_ATTACHMENT_ALLOWED_EXT", "png")
	runtime = importlib.import_module("apps.api.src.config.runtime")
	importlib.reload(runtime)
	attachments = importlib.import_module("apps.api.src.services.attachments")
	importlib.reload(attachments)

	# плохой mime
	meta1 = attachments.AttachmentMeta(filename="pic.png", mime="image/jpeg", size_bytes=100)
	try:
		attachments.validate_attachment(meta1)
		assert False, "must raise"
	except attachments.AttachmentValidationError:
		pass

	# плохое расширение
	meta2 = attachments.AttachmentMeta(filename="doc.pdf", mime="image/png", size_bytes=100)
	try:
		attachments.validate_attachment(meta2)
		assert False, "must raise"
	except attachments.AttachmentValidationError:
		pass
