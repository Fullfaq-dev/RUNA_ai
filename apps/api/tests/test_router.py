import os
import sys

import pytest

CURRENT_DIR = os.path.dirname(__file__)
SRC_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from domain.providers import FakeTextProvider, FakeImageProvider, FakeVideoProvider
from domain.providers.router import get_provider_by_modality


@pytest.mark.parametrize(
    "modality,expected_cls",
    [
        ("text", FakeTextProvider),
        ("image", FakeImageProvider),
        ("video", FakeVideoProvider),
    ],
)
def test_router_returns_fake_by_default(monkeypatch: pytest.MonkeyPatch, modality, expected_cls) -> None:
    monkeypatch.delenv("PROVIDER_TEXT", raising=False)
    monkeypatch.delenv("PROVIDER_IMAGE", raising=False)
    monkeypatch.delenv("PROVIDER_VIDEO", raising=False)
    provider = get_provider_by_modality(modality)
    assert isinstance(provider, expected_cls)


def test_router_invalid_modality_raises() -> None:
    with pytest.raises(ValueError):
        _ = get_provider_by_modality("audio")  # type: ignore[arg-type]
