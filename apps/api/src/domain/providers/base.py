from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, AsyncIterator


class TextProvider(ABC):
    @abstractmethod
    async def generate(self, prompt: str, max_tokens: int | None = None) -> str:
        """Generate a text completion for the given prompt."""
        raise NotImplementedError

    async def stream(self, prompt: str, max_tokens: int | None = None) -> AsyncIterator[str]:
        """Optionally stream partial text chunks. Default delegates to generate once."""
        text = await self.generate(prompt=prompt, max_tokens=max_tokens)
        yield text


class ImageProvider(ABC):
    @abstractmethod
    async def generate(self, prompt: str, width: int = 1024, height: int = 1024, **kwargs: Any) -> str:
        """Generate an image and return a URL or storage key."""
        raise NotImplementedError


class VideoProvider(ABC):
    @abstractmethod
    async def generate(self, prompt: str, duration_seconds: int = 5, **kwargs: Any) -> str:
        """Generate a video and return a URL or storage key."""
        raise NotImplementedError
