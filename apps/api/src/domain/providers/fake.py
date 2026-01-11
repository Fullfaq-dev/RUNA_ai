from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from .base import TextProvider, ImageProvider, VideoProvider


def _stable_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class FakeTextProvider(TextProvider):
    async def generate(self, prompt: str, max_tokens: int | None = None) -> str:
        token_hint = f"/mt{max_tokens}" if max_tokens is not None else ""
        return f"FAKE_TEXT:{_stable_hash(prompt)}{token_hint}:{prompt}"


class FakeImageProvider(ImageProvider):
    async def generate(self, prompt: str, width: int = 1024, height: int = 1024, **kwargs) -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        key = f"uploads/fake/img/{_stable_hash(prompt)}_{width}x{height}_{stamp}.png"
        return f"s3://fake-bucket/{key}"


class FakeVideoProvider(VideoProvider):
    async def generate(self, prompt: str, duration_seconds: int = 5, **kwargs) -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        key = f"uploads/fake/vid/{_stable_hash(prompt)}_{duration_seconds}s_{stamp}.mp4"
        return f"s3://fake-bucket/{key}"
