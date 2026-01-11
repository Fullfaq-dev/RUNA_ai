import asyncio
import logging
from unittest.mock import MagicMock, patch, AsyncMock
import sys

# Configure logging
logging.basicConfig(level=logging.INFO)

# Mock aiohttp
sys.modules["aiohttp"] = MagicMock()

# Import the service
from apps.bot.src.services.external_provider_video import ExternalProviderVideoService

async def test_payload():
    print("--- Testing External Provider Payload ---")
    
    api_key = "test_key"
    service = ExternalProviderVideoService(api_key=api_key)
    
    # Mock response object
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json.return_value = {"id": "task_123"}
    
    # Mock context manager returned by session.post
    mock_post_ctx = MagicMock()
    mock_post_ctx.__aenter__.return_value = mock_response
    mock_post_ctx.__aexit__.return_value = None
    
    # Mock session.post to return the context manager
    mock_post = MagicMock(return_value=mock_post_ctx)
    
    # Mock session
    mock_session = MagicMock()
    mock_session.post = mock_post
    
    # Patch ClientSession to return our mock session
    # Note: ClientSession() is a context manager itself
    mock_session_ctx = MagicMock()
    mock_session_ctx.__aenter__.return_value = mock_session
    mock_session_ctx.__aexit__.return_value = None
    
    with patch("aiohttp.ClientSession", return_value=mock_session_ctx):
        
        # Test Case 1: veo-3.1-fast-fl
        print("\nTest Case 1: veo-3.1-fast-fl")
        settings = {"size": "1920x1080", "seconds": 10}
        await service.create_video_task(
            prompt="test prompt",
            settings=settings,
            model_id="veo-3.1-fast-fl"
        )
        
        # Verify call args
        call_args = mock_post.call_args
        if not call_args:
            print("FAIL: post was not called")
        else:
            kwargs = call_args.kwargs
            if "data" in kwargs:
                # It's using FormData (multipart)
                print("Using FormData")
            elif "json" in kwargs:
                # It's using JSON
                print("Using JSON")
                json_data = kwargs["json"]
                print(f"Payload: {json_data}")
                
                if "size" in json_data or "seconds" in json_data:
                    print("FAIL: Payload contains 'size' or 'seconds'")
                else:
                    print("SUCCESS: Payload does NOT contain 'size' or 'seconds'")
                    
                if json_data.get("model") == "veo-3.1-fast-fl":
                    print("SUCCESS: Model is 'veo-3.1-fast-fl'")
                else:
                    print(f"FAIL: Model is '{json_data.get('model')}'")

        # Test Case 2: sora-2-enhanced (Control)
        print("\nTest Case 2: sora-2-enhanced")
        await service.create_video_task(
            prompt="test prompt",
            settings=settings,
            model_id="sora-2-enhanced"
        )
        
        call_args = mock_post.call_args
        kwargs = call_args.kwargs
        if "json" in kwargs:
            json_data = kwargs["json"]
            print(f"Payload: {json_data}")
            if "size" in json_data and "seconds" in json_data:
                print("SUCCESS: Payload contains 'size' and 'seconds'")
            else:
                print("FAIL: Payload missing 'size' or 'seconds'")

if __name__ == "__main__":
    asyncio.run(test_payload())