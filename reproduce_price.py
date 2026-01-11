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

EXCHANGE_RATE = 80

VIDEO_MODELS = {
    "veo-3": VideoModelConfig(
        id="veo-3",
        name="Google Veo 3.1",
        pricing=PricingConfig(
            base=8,
            supplement=2
        )
    ),
    "bytedance/seedance-1-pro-fast": VideoModelConfig(
        id="bytedance/seedance-1-pro-fast",
        name="Seedance 1 Pro Fast",
        pricing=PricingConfig(
            base=1.2,
            supplement=2,
            variant_parameter="resolution",
            variant_prices={
                "480p": 1.2,
                "720p": 2,
                "1080p": 4.8
            }
        )
    )
}

def calculate_video_price_cents(model_id: str, settings: Dict[str, Any]) -> int:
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
    price_per_second = price * pricing.supplement * EXCHANGE_RATE
    
    # Get duration
    duration_val = settings.get("duration", 0)
    duration = 0
    
    if isinstance(duration_val, str):
        try:
            duration = int(duration_val.replace('s', ''))
        except ValueError:
            duration = 0
    elif isinstance(duration_val, (int, float)):
        duration = duration_val
        
    if duration > 60:
        if duration >= 100:
             duration = duration / 100.0
    
    # Calculate total price
    total_price = price_per_second * duration
    
    print(f"Model: {model_id}")
    print(f"Settings: {settings}")
    print(f"Price base: {price}")
    print(f"Price per sec: {price_per_second}")
    print(f"Duration: {duration}")
    print(f"Total Price (RUB): {total_price}")
    
    # Current implementation (without * 100)
    return int(total_price)

# Test cases
print("--- Seedance 4s ---")
cost = calculate_video_price_cents("bytedance/seedance-1-pro-fast", {"duration": "4s", "resolution": "480p"})
print(f"Returned Cost: {cost}")

print("\n--- Veo-3 6s ---")
cost = calculate_video_price_cents("veo-3", {"duration": "6s"})
print(f"Returned Cost: {cost}")