from typing import Dict, Any, Optional
from pydantic import BaseModel

class PricingConfig(BaseModel):
    base: float
    supplement: float = 0
    variant_parameter: Optional[str] = None
    variant_prices: Optional[Dict[str, float]] = None

class ImageModelConfig(BaseModel):
    id: str
    name: str
    pricing: PricingConfig


IMAGE_MODELS = {
    "gemini-3-pro-image-preview": ImageModelConfig(
        id="gemini-3-pro-image-preview",
        name="Gemini 3 Pro Image Preview",
        pricing=PricingConfig(
            base=13,  # Example price
            supplement=0
        )
    )
}

def calculate_image_price_cents(model_id: str, settings: Dict[str, Any]) -> int:
    """
    Calculate estimated price in cents.
    """
    config = IMAGE_MODELS.get(model_id)
    if not config:
        return 0
        
    pricing = config.pricing
    price = pricing.base
    
    if pricing.variant_parameter and pricing.variant_prices:
        value = settings.get(pricing.variant_parameter)
        if value and value in pricing.variant_prices:
            price = pricing.variant_prices[value]
            
    return int(price)
