#!/usr/bin/env python3
"""
Script to fix missing S3 keys for successful video generations.
Downloads video from Replicate output URL and uploads to S3.
"""

import asyncio
import sys
import os
from pathlib import Path
from uuid import uuid4
import aiohttp

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tortoise import Tortoise
from apps.api.src.domain.models import MiniAppVideoPrediction
from apps.api.src.config.tortoise import TORTOISE_ORM
from apps.api.src.services.s3 import S3Client
from apps.api.src.config.s3 import ApiS3Settings

async def fix_missing_videos():
    """Finds and fixes video predictions with missing S3 keys."""
    print("🔄 Starting video recovery...")
    
    # Init DB
    await Tortoise.init(config=TORTOISE_ORM)
    
    try:
        # Find candidates
        predictions = await MiniAppVideoPrediction.filter(
            status="succeeded",
            s3_key__isnull=True,
            output_video_url__isnull=False
        ).all()
        
        print(f"📊 Found {len(predictions)} predictions with missing S3 keys")
        
        if not predictions:
            return

        # Init S3
        s3_settings = ApiS3Settings()
        s3 = S3Client(
            endpoint_url=s3_settings.S3_ENDPOINT_URL,
            region_name=s3_settings.get_region(),
            access_key_id=s3_settings.S3_ACCESS_KEY_ID,
            secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
            bucket=s3_settings.get_bucket(),
            public_url=s3_settings.S3_PUBLIC_URL
        )
        
        async with aiohttp.ClientSession() as session:
            for p in predictions:
                print(f"Processing {p.prediction_id}...")
                
                if not p.output_video_url:
                    print(f"  ❌ No output URL for {p.prediction_id}")
                    continue
                    
                try:
                    # Download
                    print(f"  ⬇️  Downloading from {p.output_video_url}...")
                    async with session.get(p.output_video_url) as resp:
                        if resp.status != 200:
                            print(f"  ❌ Failed to download: {resp.status}")
                            # If 404/403/410, maybe mark as failed or expired?
                            # For now just skip
                            continue
                            
                        video_bytes = await resp.read()
                        
                    # Upload
                    s3_key = f"miniapp/video/{p.user_id}/{uuid4()}.mp4"
                    print(f"  ⬆️  Uploading to {s3_key}...")
                    await s3.upload_file(s3_key, video_bytes, "video/mp4")
                    
                    # Update DB
                    p.s3_key = s3_key
                    await p.save()
                    print(f"  ✅ Fixed {p.prediction_id}")
                    
                except Exception as e:
                    print(f"  ❌ Error processing {p.prediction_id}: {e}")
                    
    except Exception as e:
        print(f"\n❌ Critical error: {e}")
    finally:
        await Tortoise.close_connections()

if __name__ == "__main__":
    try:
        asyncio.run(fix_missing_videos())
    except KeyboardInterrupt:
        print("\n⚠️  Interrupted")
        sys.exit(1)