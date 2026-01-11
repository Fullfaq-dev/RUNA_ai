import os
import sys

import pytest

# Ensure /apps/api/src is importable when running tests from /apps/api
CURRENT_DIR = os.path.dirname(__file__)
SRC_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from domain.providers import (
    FakeTextProvider,
    FakeImageProvider,
    FakeVideoProvider,
)
from domain.providers.factory import (
    get_text_provider,
    get_image_provider,
    get_video_provider,
)


@pytest.mark.asyncio
async def test_fake_text_provider_generate() -> None:
    provider = FakeTextProvider()
    result = await provider.generate("Hello")
    assert result.startswith("FAKE_TEXT:")
    assert ":Hello" in result


@pytest.mark.asyncio
async def test_fake_text_provider_max_tokens_hint() -> None:
    provider = FakeTextProvider()
    result = await provider.generate("Hello", max_tokens=64)
    assert "/mt64" in result


@pytest.mark.asyncio
async def test_fake_image_provider_generate() -> None:
    provider = FakeImageProvider()
    result = await provider.generate("A cat", width=512, height=512)
    assert result.startswith("s3://fake-bucket/uploads/fake/img/")
    assert "_512x512_" in result
    assert result.endswith(".png")


@pytest.mark.asyncio
async def test_fake_video_provider_generate() -> None:
    provider = FakeVideoProvider()
    result = await provider.generate("A dog", duration_seconds=3)
    assert result.startswith("s3://fake-bucket/uploads/fake/vid/")
    assert "_3s_" in result
    assert result.endswith(".mp4")


@pytest.mark.asyncio
async def test_get_text_provider_fake() -> None:
    provider = get_text_provider("fake")
    assert isinstance(provider, FakeTextProvider)
    res = await provider.generate("hi")
    assert ":hi" in res


@pytest.mark.asyncio
async def test_get_image_provider_fake() -> None:
    provider = get_image_provider("fake")
    assert isinstance(provider, FakeImageProvider)
    url = await provider.generate("img")
    assert url.startswith("s3://")


@pytest.mark.asyncio
async def test_get_video_provider_fake() -> None:
    provider = get_video_provider("fake")
    assert isinstance(provider, FakeVideoProvider)
    url = await provider.generate("vid")
    assert url.startswith("s3://")
