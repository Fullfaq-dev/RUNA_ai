import os
import sys
import importlib

import pytest

CURRENT_DIR = os.path.dirname(__file__)
SRC_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "src"))
if SRC_DIR not in sys.path:
	sys.path.insert(0, SRC_DIR)

from domain.providers.factory import get_text_provider, get_image_provider, get_video_provider  # noqa: E402
from domain.providers import FakeTextProvider, FakeImageProvider, FakeVideoProvider  # noqa: E402


@pytest.mark.asyncio
async def test_flags_force_fake_when_disabled(monkeypatch):
	# Select non-fake kinds but keep features disabled (default)
	monkeypatch.setenv("PROVIDER_TEXT", "openai")
	monkeypatch.setenv("PROVIDER_IMAGE", "flux")
	monkeypatch.setenv("PROVIDER_VIDEO", "veo")
	# Reload settings module used inside factory
	factory = importlib.import_module("domain.providers.factory")
	importlib.reload(factory)
	p_text = factory.get_text_provider()
	p_img = factory.get_image_provider()
	p_vid = factory.get_video_provider()
	assert isinstance(p_text, FakeTextProvider)
	assert isinstance(p_img, FakeImageProvider)
	assert isinstance(p_vid, FakeVideoProvider)


@pytest.mark.asyncio
async def test_flags_enabled_unknown_kind_raises(monkeypatch):
	# Enable features; unknown provider should raise
	monkeypatch.setenv("FEATURE_TEXT_ENABLED", "1")
	monkeypatch.setenv("FEATURE_IMAGE_ENABLED", "1")
	monkeypatch.setenv("FEATURE_VIDEO_ENABLED", "1")
	factory = importlib.import_module("domain.providers.factory")
	importlib.reload(factory)
	with pytest.raises(ValueError):
		factory.get_text_provider("nonexistent")
	with pytest.raises(ValueError):
		factory.get_image_provider("nonexistent")
	with pytest.raises(ValueError):
		factory.get_video_provider("nonexistent")
