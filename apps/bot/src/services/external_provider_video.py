"""External Provider Video service for video generation via Sora 2 Enhanced."""
from __future__ import annotations

from typing import Optional, Dict, Any
import logging
import aiohttp
import json

logger = logging.getLogger(__name__)

class ExternalProviderVideoService:
    """Service for generating videos via external provider API."""
    
    BASE_URL = "https://api.laozhang.ai/v1"
    
    def __init__(self, api_key: str):
        """Initialize external provider client.
        
        Args:
            api_key: External provider API key
        """
        if not api_key:
            logger.error("ExternalProviderVideoService initialized with empty api_key. Env var LAO_API_KEY might be missing.")
            raise ValueError("LAO_API_KEY not configured")
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
        }
    
    async def create_video_task(
        self,
        prompt: str,
        settings: Dict[str, Any],
        mode: str = "txt2video",
        input_image_url: Optional[str] = None,
        input_image_data: Optional[bytes] = None,
        end_image_url: Optional[str] = None,
        end_image_data: Optional[bytes] = None,
        model_id: str = "sora-2-enhanced"
    ) -> str:
        """Create async video task.
        
        Args:
            prompt: Text prompt for video generation
            settings: Dict with model-specific settings (size, seconds, etc.)
            mode: Generation mode ("txt2video" or "img2video")
            input_image_url: URL for input image (img2video mode)
            input_image_data: Binary data for input image (img2video mode, preferred)
            end_image_url: URL for end image (img2video mode for veo-3.1-fast-fl)
            end_image_data: Binary data for end image (img2video mode, preferred)
            model_id: Model ID (sora-2-enhanced or veo-3.1-fast-fl)
            
        Returns:
            Task ID from external provider API
        """
        
        # Default to Sora 2 Enhanced logic
        url = f"{self.BASE_URL}/videos"
        
        # Determine model name for API
        api_model_name = settings.get('_resolved_endpoint')

        if not api_model_name:
            # Fallback на старую логику
            if model_id == "veo-3.1-fast-fl":
                api_model_name = "veo-3.1-fast-fl"
            elif model_id == "veo-3.1-fast-enhanced":
                api_model_name = "veo-3.1-fast"
            else:
                api_model_name = "sora-2"

        logger.info(f"Using external provider API model: {api_model_name} (original model_id: {model_id})")

        # Prepare payload
        data = {
            "model": api_model_name,
            "prompt": prompt,
        }

        # Add optional parameters only if supported/needed
        if model_id != "veo-3.1-fast-fl":
            data["size"] = settings.get("size", "1280x720")
            data["seconds"] = str(settings.get("seconds", "15"))
        
        logger.info(f"Creating external provider video task: {data}, mode={mode}")
        
        try:
            async with aiohttp.ClientSession() as session:
                if mode == "img2video":
                    # Prepare multipart upload
                    form_data = aiohttp.FormData()
                    form_data.add_field('model', api_model_name)
                    form_data.add_field('prompt', prompt)
                    
                    if model_id != "veo-3.1-fast-fl":
                        form_data.add_field('size', settings.get("size", "1280x720"))
                        form_data.add_field('seconds', str(settings.get("seconds", "15")))
                    
                    # ВАЖНО: Удаляем пустые поля input_reference/end_reference из settings
                    # Они будут переданы как бинарные данные через form_data ниже
                    # Пустые строки в settings могут сбивать API
                    settings_copy = settings.copy()
                    settings_copy.pop('input_reference', None)
                    settings_copy.pop('end_reference', None)
                    
                    # Handle input image - prefer binary data over URL
                    if input_image_data:
                        # ✅ НОВЫЙ ПУТЬ: Используем переданные бинарные данные напрямую
                        logger.info(f"[{model_id}] Using provided image data ({len(input_image_data)} bytes)")
                        form_data.add_field(
                            'input_reference',
                            input_image_data,
                            filename='input.jpg',
                            content_type='image/jpeg'
                        )
                    elif input_image_url:
                        # СТАРЫЙ ПУТЬ: Скачиваем из URL (для обратной совместимости)
                        logger.info(f"[{model_id}] Downloading input image from URL: {input_image_url}")
                        async with session.get(input_image_url) as img_resp:
                            if img_resp.status != 200:
                                raise ValueError(f"Failed to download input image: {img_resp.status}")
                            
                            # Check content-type
                            content_type = img_resp.headers.get('Content-Type', '')
                            if not content_type.startswith('image/'):
                                raise ValueError(
                                    f"Input reference must be an image, got: {content_type}. "
                                    f"URL: {input_image_url}"
                                )
                            
                            image_data = await img_resp.read()
                            
                            # Определяем MIME type из реального content-type
                            mime_type = content_type.split(';')[0]
                            extension = mime_type.split('/')[-1]
                            
                            form_data.add_field(
                                'input_reference',
                                image_data,
                                filename=f'input.{extension}',
                                content_type=mime_type
                            )
                    else:
                        raise ValueError("img2video mode requires either input_image_url or input_image_data")
                    
                    # Handle end image (last frame) - prefer binary data over URL
                    if end_image_data:
                        logger.info(f"[{model_id}] Using provided end image data ({len(end_image_data)} bytes)")
                        form_data.add_field(
                            'end_reference',
                            end_image_data,
                            filename='end.jpg',
                            content_type='image/jpeg'
                        )
                    elif end_image_url:
                        logger.info(f"[{model_id}] Downloading end image from URL: {end_image_url}")
                        async with session.get(end_image_url) as end_img_resp:
                            if end_img_resp.status != 200:
                                raise ValueError(f"Failed to download end image: {end_img_resp.status}")
                            end_img_data = await end_img_resp.read()
                        form_data.add_field('end_reference', end_img_data, filename='end.jpg', content_type='image/jpeg')
                    
                    # DEBUG: Log all form fields before sending
                    logger.info(f"📤 [DEBUG] Preparing external provider API request:")
                    logger.info(f"   Model: {model_id}")
                    logger.info(f"   Mode: {mode}")
                    logger.info(f"   Prompt length: {len(prompt)} chars")
                    if mode == "img2video" and input_image_data:
                        logger.info(f"   Input image: {len(input_image_data)} bytes (provided as binary data)")
                        # Try to detect image dimensions for debugging
                        try:
                            import io
                            from PIL import Image
                            img = Image.open(io.BytesIO(input_image_data))
                            logger.info(f"   Input image dimensions: {img.size[0]}x{img.size[1]} (detected via PIL)")
                            img.close()
                        except Exception as e:
                            logger.debug(f"   Could not detect image dimensions: {e}")
                    elif mode == "img2video" and input_image_url:
                        logger.info(f"   Input image: URL - {input_image_url}")
                    logger.info(f"   Settings (cleaned): {settings_copy}")
                    logger.info(f"   Endpoint: {url}")
                    
                    async with session.post(url, headers={"Authorization": f"Bearer {self.api_key}"}, data=form_data) as response:
                        # Log response headers for debugging
                        logger.info(f"📥 [DEBUG] External provider API response:")
                        logger.info(f"   Status: {response.status}")
                        logger.info(f"   Headers: {dict(response.headers)}")
                        if response.status != 200:
                            error_text = await response.text()
                            try:
                                error_json = json.loads(error_text)
                                if isinstance(error_json, dict):
                                    # Извлекаем ошибку из вложенных структур
                                    error_obj = error_json.get("error", {})
                                    if isinstance(error_obj, dict):
                                        msg = error_obj.get("message") or error_json.get("message") or error_json.get("error") or error_text
                                        code = error_obj.get("code") or error_json.get("code")
                                    else:
                                        msg = error_json.get("message") or error_json.get("error") or error_text
                                        code = error_json.get("code")
                                    
                                    # Обработка распространенных ошибок с понятными сообщениями
                                    if code == "heavy_load" or "heavy load" in str(msg).lower():
                                        raise Exception("Сервис перегружен. Пожалуйста, попробуйте через несколько минут.")
                                    
                                    if response.status == 403 and (code == "quota_not_enough" or "quota_not_enough" in str(msg)):
                                        raise Exception("Сервис временно недоступен. Пожалуйста, попробуйте позже.")
                                    
                                    if "PUBLIC_ERROR_HIGH_TRAFFIC" in str(code) or "PUBLIC_ERROR_HIGH_TRAFFIC" in str(msg):
                                        raise Exception("Сервис перегружен. Пожалуйста, попробуйте позже.")
                                    
                                    if response.status == 429 or "rate limit" in str(msg).lower():
                                        raise Exception("Превышен лимит запросов. Пожалуйста, попробуйте позже.")
                                        
                                    if code:
                                        msg = f"{code}: {msg}"
                                    raise Exception(f"External provider API error: {response.status} - {msg}")
                            except json.JSONDecodeError:
                                pass
                            raise Exception(f"External provider API error: {response.status} - {error_text}")
                        
                        result = await response.json()
                else:
                    # Text to video (JSON)
                    async with session.post(url, headers={**self.headers, "Content-Type": "application/json"}, json=data) as response:
                        if response.status != 200:
                            error_text = await response.text()
                            try:
                                error_json = json.loads(error_text)
                                if isinstance(error_json, dict):
                                    # Извлекаем ошибку из вложенных структур
                                    error_obj = error_json.get("error", {})
                                    if isinstance(error_obj, dict):
                                        msg = error_obj.get("message") or error_json.get("message") or error_json.get("error") or error_text
                                        code = error_obj.get("code") or error_json.get("code")
                                    else:
                                        msg = error_json.get("message") or error_json.get("error") or error_text
                                        code = error_json.get("code")
                                    
                                    # Обработка распространенных ошибок с понятными сообщениями
                                    if code == "heavy_load" or "heavy load" in str(msg).lower():
                                        raise Exception("Сервис перегружен. Пожалуйста, попробуйте через несколько минут.")
                                    
                                    if response.status == 403 and (code == "quota_not_enough" or "quota_not_enough" in str(msg)):
                                        raise Exception("Сервис временно недоступен. Пожалуйста, попробуйте позже.")
                                    
                                    if "PUBLIC_ERROR_HIGH_TRAFFIC" in str(code) or "PUBLIC_ERROR_HIGH_TRAFFIC" in str(msg):
                                        raise Exception("Сервис перегружен. Пожалуйста, попробуйте позже.")
                                    
                                    if response.status == 429 or "rate limit" in str(msg).lower():
                                        raise Exception("Превышен лимит запросов. Пожалуйста, попробуйте позже.")
                                        
                                    if code:
                                        msg = f"{code}: {msg}"
                                    raise Exception(f"External provider API error: {response.status} - {msg}")
                            except json.JSONDecodeError:
                                pass
                            raise Exception(f"External provider API error: {response.status} - {error_text}")
                        
                        result = await response.json()
            
            task_id = result.get("id")
            if not task_id:
                raise Exception(f"No task ID in response: {result}")
                
            logger.info(f"External provider task created: {task_id}")
            return task_id
            
        except Exception as e:
            logger.error(f"Failed to create external provider task: {e}", exc_info=True)
            raise

    async def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """Get status of a video task.
        
        Args:
            task_id: Task ID
            
        Returns:
            Dict with status, progress, url, etc.
        """
        url = f"{self.BASE_URL}/videos/{task_id}"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self.headers) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        try:
                            error_json = json.loads(error_text)
                            if isinstance(error_json, dict):
                                # Извлекаем ошибку из вложенных структур
                                error_obj = error_json.get("error", {})
                                if isinstance(error_obj, dict):
                                    msg = error_obj.get("message") or error_json.get("message") or error_json.get("error") or error_text
                                    code = error_obj.get("code") or error_json.get("code")
                                else:
                                    msg = error_json.get("message") or error_json.get("error") or error_text
                                    code = error_json.get("code")
                                
                                # Обработка распространенных ошибок
                                if code == "heavy_load" or "heavy load" in str(msg).lower():
                                    raise Exception("Сервис перегружен. Пожалуйста, попробуйте через несколько минут.")
                                
                                if response.status == 429 or "rate limit" in str(msg).lower():
                                    raise Exception("Превышен лимит запросов. Пожалуйста, попробуйте позже.")
                                
                                if code:
                                    msg = f"{code}: {msg}"
                                raise Exception(f"External provider API error: {response.status} - {msg}")
                        except json.JSONDecodeError:
                            pass
                        raise Exception(f"External provider API error: {response.status} - {error_text}")
                    
                    return await response.json()
        except Exception as e:
            logger.error(f"Failed to get task status for {task_id}: {e}")
            raise

    async def get_video_content_url(self, task_id: str) -> str:
        """Get the direct download URL for the video content.
        
        Note: The API returns a content endpoint that redirects or streams the video.
        We might need to proxy this or just return the endpoint with auth.
        However, for our system, we usually download it.
        
        The documentation says:
        GET https://api.laozhang.ai/v1/videos/{video_id}/content
        """
        return f"{self.BASE_URL}/videos/{task_id}/content"
