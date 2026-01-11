"""Replicate FLUX service for image generation."""
from __future__ import annotations

from typing import Optional
import replicate


# Model version mapping to Replicate model names
MODEL_VERSIONS = {
    "flux-schnell": "black-forest-labs/flux-schnell",
    "flux-pro": "black-forest-labs/flux-pro",
    "flux-1.1-pro": "black-forest-labs/flux-1.1-pro",
    "flux-1.1-pro-ultra": "black-forest-labs/flux-1.1-pro-ultra",
    "flux-kontext-pro": "black-forest-labs/flux-kontext-pro",
    "flux-kontext-max": "black-forest-labs/flux-kontext-max",
    "flux-kontext-multi": "black-forest-labs/flux-kontext-multi",
}


class ReplicateFluxService:
    """Service for generating images via Replicate FLUX models."""
    
    def __init__(self, api_key: str):
        """Initialize Replicate client.
        
        Args:
            api_key: Replicate API key
        """
        if not api_key:
            raise ValueError("REPLICATE_API_KEY not configured")
        self.client = replicate.Client(api_token=api_key)
    
    def get_model_inputs(
        self, 
        model_id: str, 
        prompt: str, 
        aspect: str, 
        prefs: dict,
        reference_image_url: Optional[str] = None
    ) -> dict:
        """Build inputs based on model type and parameters.
        
        Args:
            model_id: Short model ID (e.g., "flux-schnell")
            prompt: Text prompt for generation
            aspect: Aspect ratio (e.g., "1:1", "16:9")
            prefs: Dict with model-specific preferences
            reference_image_url: Optional reference image URL
            
        Returns:
            Dict with inputs for Replicate API
        """
        # Base inputs for all models
        inputs = {
            "prompt": prompt,
            "aspect_ratio": aspect,
        }
        
        # Add reference image if provided
        if reference_image_url:
            inputs["image"] = reference_image_url
        
        # Model-specific inputs
        if model_id == "flux-schnell":
            # Full parameters for Schnell
            inputs.update({
                "num_outputs": prefs.get("parallel", 1),
                "guidance_scale": prefs.get("cfg", 3.5),
                "num_inference_steps": prefs.get("steps", 28),
            })
            # Add seed if not random
            if not prefs.get("seed_random", True) and prefs.get("seed") is not None:
                inputs["seed"] = prefs["seed"]
        
        elif model_id == "flux-1.1-pro-ultra":
            # Raw mode for Ultra
            inputs["raw"] = prefs.get("raw_mode", False)
        
        # Pro, Kontext models only need aspect ratio (already in inputs)
        
        return inputs
    
    def create_prediction(
        self,
        model_id: str,
        prompt: str,
        aspect: str,
        prefs: dict,
        reference_image_url: Optional[str] = None,
        webhook_url: Optional[str] = None,
        webhook_events: Optional[list[str]] = None
    ) -> str:
        """Create async prediction via Replicate with webhook.
        
        Args:
            model_id: Short model ID (e.g., "flux-schnell")
            prompt: Text prompt for generation
            aspect: Aspect ratio
            prefs: Model-specific preferences
            reference_image_url: Optional reference image URL
            webhook_url: URL to receive webhook notifications
            webhook_events: Events to notify on (default: ["completed"])
            
        Returns:
            Prediction ID
        """
        import logging
        logger = logging.getLogger(__name__)
        
        model_version = MODEL_VERSIONS.get(model_id, MODEL_VERSIONS["flux-schnell"])
        inputs = self.get_model_inputs(model_id, prompt, aspect, prefs, reference_image_url)
        events_filter = webhook_events or ["completed"]
        
        # Логируем параметры перед отправкой в Replicate
        logger.info(
            f"Calling Replicate API:\n"
            f"  Model: {model_version}\n"
            f"  Inputs: {inputs}\n"
            f"  Webhook: {webhook_url}\n"
            f"  Events filter: {events_filter}"
        )
        
        # Create prediction with webhook
        prediction = self.client.predictions.create(
            model=model_version,
            input=inputs,
            webhook=webhook_url,
            webhook_events_filter=events_filter
        )
        
        logger.info(
            f"Replicate API response:\n"
            f"  Prediction ID: {prediction.id}\n"
            f"  Status: {prediction.status}\n"
            f"  URLs: {prediction.urls if hasattr(prediction, 'urls') else 'N/A'}"
        )
        
        return prediction.id

