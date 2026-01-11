import asyncio
import os
import sys

# Add the project root to the python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from tortoise import Tortoise
from apps.api.src.config.tortoise import get_tortoise_config

async def run_migration():
    print("Initializing Tortoise...")
    await Tortoise.init(config=get_tortoise_config())
    
    print("Getting connection...")
    conn = Tortoise.get_connection('default')
    
    print("Executing migration...")
    try:
        await conn.execute_script('ALTER TABLE miniapp_video_predictions ADD COLUMN IF NOT EXISTS last_frame_s3_key VARCHAR(255);')
        print("Migration executed successfully.")
    except Exception as e:
        print(f"Migration failed: {e}")
    finally:
        print("Closing connections...")
        await Tortoise.close_connections()

if __name__ == "__main__":
    asyncio.run(run_migration())