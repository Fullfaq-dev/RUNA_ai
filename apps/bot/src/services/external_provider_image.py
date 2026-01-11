"""External Provider Image service for image generation."""
from __future__ import annotations

from typing import Optional, Dict, Any
import logging
import aiohttp
import json

logger = logging.getLogger(__name__)

class ExternalProviderImageService:
    """Service for generating images via external provider API."""
    
    BASE_URL = "https://api.laozhang.ai/v1beta"
    
    def __init__(self, api_key: str):
        """Initialize external provider client.
        
        Args:
            api_key: External provider API key
        """
        if not api_key:
            logger.error("ExternalProviderImageService initialized with empty api_key. Env var LAO_API_KEY might be missing.")
            raise ValueError("LAO_API_KEY not configured")
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
    
    async def create_image_task(
        self,
        prompt: str,
        model_id: str = "gemini-3-pro-image-preview",
        aspect_ratio: str = "1:1",
        settings: Optional[Dict[str, Any]] = None,
        image_data: Optional[str] = None
    ) -> Dict[str, Any]:
        """Create image generation task.
        
        Args:
            prompt: Text prompt
            model_id: Model ID
            aspect_ratio: Aspect ratio (e.g. "1:1", "16:9")
            settings: Additional settings
            image_data: Optional base64 image data
            
        Returns:
            Response dict (containing task_id or image_url)
        """
        url = f"{self.BASE_URL}/models/{model_id}:generateContent"
        
        # Prepare payload
        image_size = "1K"
        if settings and "imageSize" in settings:
            image_size = settings["imageSize"]

        parts = [{"text": prompt}]
        
        if image_data:
            parts.append({
                "inline_data": {
                    "mime_type": "image/jpeg",
                    "data": image_data
                }
            })

        data = {
            "contents": [{"parts": parts}],
            "generationConfig": {
                "responseModalities": ["IMAGE"],
                "imageConfig": {
                    "aspectRatio": aspect_ratio,
                    "imageSize": image_size
                }
            }
        }
        
        if settings:
            # Add other settings if needed
            pass
            
        logger.info(f"Creating external provider image task: {data}")
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=self.headers, json=data) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        try:
                            error_json = json.loads(error_text)
                            msg = error_json.get("message") or error_json.get("error") or error_text
                            code = error_json.get("code")
                            
                            if code == "heavy_load" or "heavy load" in str(msg).lower():
                                raise Exception("Сервис перегружен. Пожалуйста, попробуйте через несколько минут.")
                            
                            raise Exception(f"External provider API error: {response.status} - {msg}")
                        except json.JSONDecodeError:
                            pass
                        raise Exception(f"External provider API error: {response.status} - {error_text}")
                    
                    result = await response.json()
                    logger.info(f"External provider image task created: {result}")
                    
                    # Parse Gemini-style response
                    if "candidates" in result:
                        for candidate in result.get("candidates", []):
                            parts = candidate.get("content", {}).get("parts", [])
                            for part in parts:
                                if "inlineData" in part:
                                    return {
                                        "b64_json": part["inlineData"]["data"]
                                    }
                    
                    return result
                    
        except Exception as e:
            logger.error(f"Failed to create external provider image task: {e}", exc_info=True)
            raise
