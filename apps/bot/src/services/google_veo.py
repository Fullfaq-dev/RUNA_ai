"""Google Gemini API Veo service for video generation."""
from __future__ import annotations

from typing import Optional
import logging
import os

logger = logging.getLogger(__name__)

MODEL_MAPPING = {
    "veo2": "veo-2.0-generate-001",
    "veo3": "veo-3.0-generate-001",
    "veo3-fast": "veo-3.0-fast-generate-001"
}


class GoogleVeoService:
    """Service for generating videos via Google Veo API."""
    
    def __init__(self, api_key: str, proxy_url: Optional[str] = None):
        """Initialize Gemini client.
        
        Args:
            api_key: Google AI API key
            proxy_url: Optional HTTPS proxy URL with auth (format: https://user:pass@host:port)
        """
        if not api_key:
            raise ValueError("GOOGLE_AI_API_KEY not configured")
        
        # Set proxy environment variables if provided
        # This works for most Python HTTP clients (httpx, aiohttp, requests)
        if proxy_url:
            logger.info(f"Using proxy for Google AI API: {proxy_url.split('@')[-1] if '@' in proxy_url else proxy_url}")
            os.environ['HTTPS_PROXY'] = proxy_url
            os.environ['HTTP_PROXY'] = proxy_url
            # Also set lowercase versions (some libraries check these)
            os.environ['https_proxy'] = proxy_url
            os.environ['http_proxy'] = proxy_url
        
        # Import here to avoid errors if package not installed
        try:
            from google import genai
            self.genai = genai
            
            # Create client - it will automatically use proxy from environment variables
            # which we set above if proxy_url is provided
            self.client = genai.Client(api_key=api_key)
                
        except ImportError as e:
            logger.error(f"Failed to import google.genai: {e}")
            raise ValueError("google-genai package not installed") from e
    
    def create_video_operation(
        self,
        model_id: str,
        prompt: str,
        aspect: str,
        image_uri: Optional[str] = None
    ) -> str:
        """Create video generation operation and return operation name.
        
        Args:
            model_id: Short model ID (e.g., "veo3")
            prompt: Text prompt for generation
            aspect: Aspect ratio ("16:9" or "9:16")
            image_uri: Optional image URI for image-to-video
            
        Returns:
            Operation name for polling
        """
        model = MODEL_MAPPING.get(model_id, MODEL_MAPPING["veo3"])
        
        logger.info(
            f"Creating Veo operation:\n"
            f"  Model: {model}\n"
            f"  Prompt: {prompt[:100]}{'...' if len(prompt) > 100 else ''}\n"
            f"  Aspect: {aspect}\n"
            f"  Image URI: {image_uri}"
        )
        
        # Build request parameters
        kwargs = {}
        
        # Add image if provided
        if image_uri:
            Part = self.genai.types.Part
            kwargs["image"] = Part.from_uri(image_uri, mime_type="image/jpeg")
        
        # Add aspect ratio config
        GenerateVideosConfig = self.genai.types.GenerateVideosConfig
        kwargs["config"] = GenerateVideosConfig(aspect_ratio=aspect)
        
        # Create operation
        logger.info(f"🚀 Calling Google API to create video operation for model {model}...")
        try:
            operation = self.client.models.generate_videos(
                model=model,
                prompt=prompt,
                **kwargs
            )
            logger.info(f"✅ Google API responded! Operation created: {operation.name}")
        except Exception as e:
            logger.error(f"❌ Google API call failed: {e}", exc_info=True)
            raise
        
        return operation.name
    
    def check_operation_status(self, operation_name: str) -> dict:
        """Check operation status.
        
        Args:
            operation_name: Operation name from create_video_operation
            
        Returns:
            Dict with status info: {done, status, video_uri?, error?}
        """
        logger.debug(f"🔍 Checking status for operation: {operation_name}")
        try:
            operation = self.client.operations.get(name=operation_name)
            logger.debug(f"📥 Got response from Google API for {operation_name}")
            
            result = {
                "done": operation.done,
                "status": "processing"
            }
            
            if operation.done:
                if hasattr(operation, "response") and operation.response:
                    # Success
                    video = operation.response.generated_videos[0]
                    result["status"] = "succeeded"
                    result["video_uri"] = video.video.uri
                    logger.info(f"Operation {operation_name} succeeded: {video.video.uri}")
                elif hasattr(operation, "error") and operation.error:
                    # Error
                    result["status"] = "failed"
                    result["error"] = str(operation.error)
                    logger.error(f"Operation {operation_name} failed: {operation.error}")
                else:
                    result["status"] = "failed"
                    result["error"] = "Unknown error"
                    logger.error(f"Operation {operation_name} completed with unknown state")
            
            return result
            
        except Exception as e:
            logger.error(f"Error checking operation {operation_name}: {e}")
            return {
                "done": True,
                "status": "failed",
                "error": str(e)
            }
    
    def download_video(self, video_uri: str) -> bytes:
        """Download video from Google servers.
        
        Args:
            video_uri: Video URI from successful operation
            
        Returns:
            Video bytes
        """
        try:
            logger.info(f"Downloading video from: {video_uri}")
            
            # Download using Files API
            file_data = self.client.files.download(uri=video_uri)
            
            if hasattr(file_data, 'video_bytes'):
                video_bytes = file_data.video_bytes
            elif hasattr(file_data, 'read'):
                video_bytes = file_data.read()
            else:
                # Try to get bytes directly
                video_bytes = bytes(file_data)
            
            logger.info(f"Downloaded {len(video_bytes)} bytes")
            return video_bytes
            
        except Exception as e:
            logger.error(f"Error downloading video from {video_uri}: {e}")
            raise

