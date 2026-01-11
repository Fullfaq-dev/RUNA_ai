"""Replicate Video service for video generation via various models."""
from __future__ import annotations

from typing import Optional, Dict, Any
import replicate
import logging

logger = logging.getLogger(__name__)

# Video Model version mapping to Replicate model names
VIDEO_MODEL_VERSIONS = {
    "veo-3": "google/veo-3.1",
    "openai/sora-2": "openai/sora-2",
    "kwaivgi/kling-v2.1": "kwaivgi/kling-v2.1",  # Kuaishou Kling v2.1
    "bytedance/seedance-1-pro-fast": "bytedance/seedance-1-pro-fast",
}


class ReplicateVideoService:
    """Service for generating videos via Replicate API."""
    
    def __init__(self, api_key: str):
        """Initialize Replicate client.
        
        Args:
            api_key: Replicate API key
        """
        if not api_key:
            raise ValueError("REPLICATE_API_KEY not configured")
        self.client = replicate.Client(api_token=api_key)
    
    def get_video_model_inputs(
        self, 
        model_id: str, 
        prompt: str,
        settings: Dict[str, Any],
        mode: str = "txt2video",
        input_image_url: Optional[str] = None
    ) -> dict:
        """Build inputs based on video model type and parameters.
        
        Args:
            model_id: Short model ID (e.g., "veo-3", "openai/sora-2")
            prompt: Text prompt for generation
            settings: Dict with model-specific settings (aspect_ratio, duration, etc.)
            mode: Generation mode ("txt2video" or "img2video")
            input_image_url: URL for input image (img2video mode)
            
        Returns:
            Dict with inputs for Replicate API
        """
        # Base inputs for all video models
        inputs = {
            "prompt": prompt,
        }
        
        # Model-specific inputs
        if model_id == "veo-3":
            # Google Veo 3.1 parameters
            if mode == "img2video" and input_image_url:
                inputs["image"] = input_image_url
                
            if settings.get("aspectRatio"):
                inputs["aspect_ratio"] = settings["aspectRatio"]
            if settings.get("duration"):
                # Parse duration string (e.g., "5s" -> 5)
                duration_str = settings["duration"]
                duration_val = int(duration_str.replace('s', '')) if isinstance(duration_str, str) and 's' in duration_str else duration_str
                
                # Validate duration for Veo (must be 4, 6, or 8)
                # If 5 is passed (default), round to nearest valid value (6)
                if isinstance(duration_val, int):
                    if duration_val <= 4:
                        duration_val = 4
                    elif duration_val <= 6:
                        duration_val = 6
                    else:
                        duration_val = 8
                
                inputs["duration"] = duration_val
            if settings.get("end_image"):
                inputs["image_end"] = settings["end_image"]
            
        elif model_id == "openai/sora-2":
            if mode == "img2video" and input_image_url:
                inputs["input_reference"] = input_image_url
                
            if settings.get("aspectRatio"):
                inputs["aspect_ratio"] = settings["aspectRatio"]
            if settings.get("quality"):
                inputs["quality"] = settings["quality"]
            if settings.get("input_reference"):
                inputs["input_reference"] = settings["input_reference"]
                
        elif model_id == "kwaivgi/kling-v2.1":
            # Kuaishou Kling v2.1 parameters
            if mode == "img2video" and input_image_url:
                inputs["start_image"] = input_image_url
                
            if settings.get("aspectRatio"):
                inputs["aspect_ratio"] = settings["aspectRatio"]
            if settings.get("duration"):
                inputs["duration"] = settings["duration"]  # Kling takes duration as string
            if settings.get("quality"):
                inputs["quality"] = settings["quality"]
            if settings.get("start_image"):
                inputs["start_image"] = settings["start_image"]
            if settings.get("end_image"):
                inputs["end_image"] = settings["end_image"]
            if settings.get("mode"):
                inputs["mode"] = settings["mode"]

        elif model_id == "bytedance/seedance-1-pro-fast":
            # ByteDance Seedance 1 Pro Fast parameters
            if mode == "img2video" and input_image_url:
                inputs["image"] = input_image_url
                
            if settings.get("aspectRatio"):
                inputs["aspect_ratio"] = settings["aspectRatio"]
            if settings.get("duration"):
                duration_val = settings["duration"]
                if isinstance(duration_val, str):
                    inputs["duration"] = int(duration_val.replace('s', ''))
                else:
                    inputs["duration"] = int(duration_val)
            if settings.get("resolution"):
                inputs["resolution"] = settings["resolution"]
            if settings.get("image"):
                inputs["image"] = settings["image"]
        
        # Fallback for other models (like wan-video)
        elif mode == "img2video" and input_image_url and "image" not in inputs:
            inputs["image"] = input_image_url
        
        # Generic settings that most models support
        if settings.get("seed") and not settings.get("seed_random", True):
            inputs["seed"] = settings["seed"]
            
        return inputs
    
    def create_video_prediction(
        self,
        model_id: str,
        prompt: str,
        settings: Dict[str, Any],
        mode: str = "txt2video",
        input_image_url: Optional[str] = None,
        webhook_url: Optional[str] = None,
        webhook_events: Optional[list[str]] = None
    ) -> str:
        """Create async video prediction via Replicate with webhook.
        
        Args:
            model_id: Short model ID (e.g., "veo-3", "openai/sora-2")
            prompt: Text prompt for video generation
            settings: Model-specific settings dict
            mode: Generation mode ("txt2video" or "img2video")
            input_image_url: URL for input image (img2video mode)
            webhook_url: URL to receive webhook notifications
            webhook_events: Events to notify on (default: ["completed"])
            
        Returns:
            Prediction ID from Replicate
        """
        model_config = VIDEO_MODEL_VERSIONS.get(model_id, VIDEO_MODEL_VERSIONS["veo-3"])
        
        # Parse version if present (format "owner/model:version_hash")
        version_id = None
        if ":" in model_config:
            model_name, version_id = model_config.split(":", 1)
        else:
            model_name = model_config

        inputs = self.get_video_model_inputs(model_id, prompt, settings, mode, input_image_url)
        events_filter = webhook_events or ["start", "output", "logs", "completed"]
        
        # Log parameters before sending to Replicate
        logger.info(
            f"Creating Replicate video prediction:\n"
            f"  Frontend Model: {model_id}\n"
            f"  Replicate Model: {model_name}\n"
            f"  Version: {version_id if version_id else 'latest'}\n"
            f"  Mode: {mode}\n"
            f"  Inputs: {inputs}\n"
            f"  Webhook: {webhook_url}\n"
            f"  Events filter: {events_filter}"
        )
        
        try:
            # Prepare arguments for prediction creation
            kwargs = {
                "input": inputs,
                "webhook": webhook_url,
                "webhook_events_filter": events_filter
            }
            
            if version_id:
                kwargs["version"] = version_id
                kwargs["model"] = model_name
            else:
                kwargs["model"] = model_name

            # Create prediction with webhook
            prediction = self.client.predictions.create(**kwargs)
            
            logger.info(
                f"Replicate video prediction created:\n"
                f"  Prediction ID: {prediction.id}\n"
                f"  Status: {prediction.status}\n"
                f"  URLs: {prediction.urls if hasattr(prediction, 'urls') else 'N/A'}"
            )
            
            return prediction.id
            
        except Exception as e:
            logger.error(f"Replicate video prediction failed: {e}", exc_info=True)
            raise
    
    def get_prediction_status(self, prediction_id: str) -> dict:
        """Get current status of a video prediction.
        
        Args:
            prediction_id: Replicate prediction ID
            
        Returns:
            Dict with status, output, error, logs, etc.
        """
        try:
            prediction = self.client.predictions.get(prediction_id)
            
            return {
                "id": prediction.id,
                "status": prediction.status,
                "output": prediction.output,
                "error": getattr(prediction, 'error', None),
                "logs": getattr(prediction, 'logs', None),
                "created_at": getattr(prediction, 'created_at', None),
                "completed_at": getattr(prediction, 'completed_at', None),
            }
        except Exception as e:
            logger.error(f"Failed to get prediction status for {prediction_id}: {e}")
            return {
                "id": prediction_id,
                "status": "unknown", 
                "error": str(e)
            }
    
    @staticmethod
    def get_model_display_name(model_id: str) -> str:
        """Get human-readable model name for UI display."""
        display_names = {
            "veo-3": "Google Veo 3.1",
            "openai/sora-2": "OpenAI Sora 2",
            "kwaivgi/kling-v2.1": "Kuaishou Kling v2.1",
            "bytedance/seedance-1-pro-fast": "Seedance 1 Pro Fast",
        }
        return display_names.get(model_id, model_id)