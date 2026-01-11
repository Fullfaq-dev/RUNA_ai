from __future__ import annotations

from typing import Literal, Union

from .base import TextProvider, ImageProvider, VideoProvider
from .factory import get_text_provider, get_image_provider, get_video_provider


Modality = Literal["text", "image", "video"]
ProviderUnion = Union[TextProvider, ImageProvider, VideoProvider]


def get_provider_by_modality(
    modality: Modality,
    kind: str | None = None,
    model_id: str | None = None,
    model_settings: dict | None = None
) -> ProviderUnion:
    print("\n🚦 === DEBUG: PROVIDER ROUTER ===")
    print(f"📡 Router - Getting provider by modality")
    print(f"🎯 Modality: {modality}")
    print(f"🔧 Kind: {kind}")
    print(f"🤖 Model ID: {model_id}")
    print(f"⚙️  Model settings: {model_settings}")
    
    if modality == "text":
        print("📝 Routing to text provider")
        result = get_text_provider(kind, model_id=model_id, model_settings=model_settings)
        print(f"✅ Text provider created: {type(result).__name__}")
        print("🚦 === END DEBUG ROUTER ===\n")
        return result
    if modality == "image":
        print("🎨 Routing to image provider")
        result = get_image_provider(kind)
        print("🚦 === END DEBUG ROUTER ===\n")
        return result
    if modality == "video":
        print("🎬 Routing to video provider")
        result = get_video_provider(kind)
        print("🚦 === END DEBUG ROUTER ===\n")
        return result
    raise ValueError(f"Unknown modality: {modality}")
