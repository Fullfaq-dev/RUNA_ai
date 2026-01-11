import asyncio
import os
import logging
from mem0 import AsyncMemory

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    user_id = "test_user_123"
    chroma_path = f"./test_memory_data/chroma_db_{user_id}"
    os.makedirs(chroma_path, exist_ok=True)

    config = {
        "vector_store": {
            "provider": "chroma",
            "config": {
                "collection_name": f"user_{user_id}",
                "path": chroma_path
            }
        },
        "llm": {
            "provider": "openai",
            "config": {
                "model": "gpt-3.5-turbo", # Use a dummy model or mock
                "api_key": "test",
                "openai_base_url": "https://api.openai.com/v1"
            }
        },
        "embedder": {
            "provider": "openai",
            "config": {
                "model": "text-embedding-3-small",
                "api_key": "test",
            }
        },
        "version": "v1.1"
    }

    print(f"Initializing AsyncMemory for user {user_id}...")
    try:
        m = await AsyncMemory.from_config(config)
        
        # Add a dummy memory
        print("Adding memory...")
        # Note: In the service code, it calls memory.add(content, user_id=user_id, ...)
        # But wait, if the instance is already scoped to the user via collection_name, do we need user_id in add?
        # The service code does: memory.add(content, user_id=user_id, metadata=...)
        
        # Let's try to add without actual LLM calls if possible, but mem0 usually calls LLM to extract facts.
        # Since we don't have a real API key here, this might fail at add().
        # However, the user's issue is DELETE failing.
        # If I can't add, I can't test delete of an existing item.
        # But I can test delete of a NON-EXISTING item.
        
        fake_id = "a3df8d3b-7f18-465c-9e00-523ccea1da3f"
        print(f"Attempting to delete memory {fake_id}...")
        
        # The service code calls: memory.delete(memory_id)
        try:
            await m.delete(fake_id)
            print("Delete call successful (no exception raised)")
        except Exception as e:
            print(f"Delete call raised exception: {type(e).__name__}: {e}")

    except Exception as e:
        print(f"Initialization failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())