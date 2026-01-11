from typing import Dict, Any, Optional
from pydantic import BaseModel

class PricingConfig(BaseModel):
    base: float
    supplement: float
    variant_parameter: Optional[str] = None
    variant_prices: Optional[Dict[str, float]] = None

class VideoModelConfig(BaseModel):
    id: str
    name: str
    pricing: PricingConfig


# Must match apps/miniapp/src/config/videoModels.ts
EXCHANGE_RATE = 80

VIDEO_MODELS = {
    "veo-3": VideoModelConfig(
        id="veo-3",
        name="Google Veo 3.1",
        pricing=PricingConfig(
            base=8,
            supplement=1
        )
    ),
    "openai/sora-2": VideoModelConfig(
        id="openai/sora-2",
        name="OpenAI Sora 2",
        pricing=PricingConfig(
            base=8,
            supplement=1
        )
    ),
    "sora-2-enhanced": VideoModelConfig(
        id="sora-2-enhanced",
        name="Sora 2 Enhanced",
        pricing=PricingConfig(
            base=8,
            supplement=1
        )
    ),
    "veo-3.1-fast-fl": VideoModelConfig(
        id="veo-3.1-fast-fl",
        name="Veo 3.1 Fast FL",
        pricing=PricingConfig(
            base=8,
            supplement=1
        )
    ),
    "kwaivgi/kling-v2.1": VideoModelConfig(
        id="kwaivgi/kling-v2.1",
        name="Kling v2.1",
        pricing=PricingConfig(
            base=4,
            supplement=1,
            variant_parameter="mode",
            variant_prices={
                "standard": 4,
                "pro": 7
            }
        )
    ),
    "bytedance/seedance-1-pro-fast": VideoModelConfig(
        id="bytedance/seedance-1-pro-fast",
        name="Seedance 1 Pro Fast",
        pricing=PricingConfig(
            base=1,
            supplement=1,
            variant_parameter="resolution",
            variant_prices={
                "480p": 1,
                "720p": 2,
                "1080p": 5
            }
        )
    ),
    "veo-3.1-fast-enhanced": VideoModelConfig(
        id="veo-3.1-fast-enhanced",
        name="Veo 3.1 Fast Enhanced",
        pricing=PricingConfig(
            base=8,
            supplement=1
        )
    )
}

# Маппинг (mode, orientation) -> LaoZhang endpoint для Veo 3.1
VEO_3_1_ENDPOINT_MAP = {
    ('txt2video', 'portrait'): 'veo-3.1-fast',
    ('txt2video', 'landscape'): 'veo-3.1-landscape-fast',
    ('img2video', 'portrait'): 'veo-3.1-fl',
    ('img2video', 'landscape'): 'veo-3.1-landscape-fast',
}

def resolve_veo_endpoint(model_id: str, mode: str, settings: Dict[str, Any]) -> str:
    """
    Выбирает правильный LaoZhang endpoint для Veo 3.1.
    Для других моделей возвращает model_id без изменений.
    """
    if model_id != 'veo-3.1-fast-enhanced':
        return model_id
    
    orientation = settings.get('orientation', 'portrait')
    
    if orientation not in ['portrait', 'landscape']:
        orientation = 'portrait'
    
    key = (mode, orientation)
    endpoint = VEO_3_1_ENDPOINT_MAP.get(key, 'veo-3.1-fast')
    
    return endpoint

def calculate_video_price_cents(model_id: str, settings: Dict[str, Any]) -> int:
    """
    Calculate estimated price in cents (RUB cents if exchange rate is applied).
    Matches logic in apps/miniapp/src/config/videoModels.ts
    """
    config = VIDEO_MODELS.get(model_id)
    if not config:
        return 0
        
    pricing = config.pricing
    price = pricing.base
    
    if pricing.variant_parameter and pricing.variant_prices:
        value = settings.get(pricing.variant_parameter)
        if value and value in pricing.variant_prices:
            price = pricing.variant_prices[value]
            
    # Calculate price per second
    price_per_second = price * pricing.supplement
    
    # Get duration
    duration_val = settings.get("duration")
    if not duration_val:
        # Fallback to 'seconds' parameter (used by sora-2-enhanced)
        duration_val = settings.get("seconds", 0)

    duration = 0
    
    if isinstance(duration_val, str):
        # Handle "5s" format or just string number
        try:
            duration = int(duration_val.replace('s', ''))
        except ValueError:
            duration = 0
    elif isinstance(duration_val, (int, float)):
        duration = duration_val
        
    # Sanity check for duration (prevent 100x errors if duration is passed as e.g. 400 instead of 4)
    # Most models have max duration 10-15s
    if duration > 60:
        # Assume it might be in wrong units or just wrong, cap it or fix it
        # If it's 400, maybe it means 4.00s?
        if duration >= 100:
             duration = duration / 100.0
    
    # Calculate total price
    total_price = price_per_second * duration
    
    return int(total_price)