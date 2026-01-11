import os
import sys

import pytest

CURRENT_DIR = os.path.dirname(__file__)
SRC_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from domain.providers import FakeTextProvider, FakeImageProvider, FakeVideoProvider
from domain.providers.factory import get_text_provider, get_image_provider, get_video_provider


def test_text_provider_default_fake(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PROVIDER_TEXT", raising=False)
    provider = get_text_provider()
    assert isinstance(provider, FakeTextProvider)


def test_image_provider_default_fake(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PROVIDER_IMAGE", raising=False)
    provider = get_image_provider()
    assert isinstance(provider, FakeImageProvider)


def test_video_provider_default_fake(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PROVIDER_VIDEO", raising=False)
    provider = get_video_provider()
    assert isinstance(provider, FakeVideoProvider)


def test_text_provider_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDER_TEXT", "FAKE")
    provider = get_text_provider()
    assert isinstance(provider, FakeTextProvider)


def test_image_provider_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDER_IMAGE", " fake ")
    provider = get_image_provider()
    assert isinstance(provider, FakeImageProvider)


def test_video_provider_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDER_VIDEO", "Fake")
    provider = get_video_provider()
    assert isinstance(provider, FakeVideoProvider)


def test_text_provider_kind_argument_has_priority(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROVIDER_TEXT", "unknown")
    provider = get_text_provider("fake")
    assert isinstance(provider, FakeTextProvider)


def test_text_provider_unknown_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PROVIDER_TEXT", raising=False)
    monkeypatch.setenv("FEATURE_TEXT_ENABLED", "true")  # Нужно включить feature flag
    with pytest.raises(ValueError):
        _ = get_text_provider("unknown")
