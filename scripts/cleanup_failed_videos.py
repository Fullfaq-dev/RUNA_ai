#!/usr/bin/env python3
"""
Script to clean up failed video predictions.
Deletes MiniAppVideoPrediction records where:
1. status is "failed"
OR
2. s3_presigned_url is null
"""
import asyncio
import os
import sys
from dotenv import load_dotenv
from tortoise import Tortoise
from tortoise.expressions import Q

# Load environment variables from .env file
load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from apps.api.src.domain.models import MiniAppVideoPrediction

async def cleanup():
    """Finds and deletes failed video predictions."""
    print("Connecting to database...")
    
    # Connect to DB
    await Tortoise.init(
        db_url=os.getenv("DATABASE_URL", "postgres://user:pass@localhost:5432/mitai_bot"),
        modules={"models": ["apps.api.src.domain.models"]}
    )
    
    print("Searching for failed predictions...")
    
    # Criteria: status="failed" OR s3_presigned_url is null
    predictions_to_delete = await MiniAppVideoPrediction.filter(
        Q(status='failed') | Q(s3_presigned_url__isnull=True)
    ).all()
    
    count = len(predictions_to_delete)
    print(f"Found {count} records matching criteria.")
    
    if count > 0:
        print("Deleting records...")
        deleted_count = 0
        for pred in predictions_to_delete:
            # print(f"Deleting {pred.prediction_id}: status={pred.status}, url={pred.s3_presigned_url}")
            await pred.delete()
            deleted_count += 1
            
        print(f"✅ Successfully deleted {deleted_count} records.")
    else:
        print("✨ No matching records found.")

    # Close connections
    await Tortoise.close_connections()

if __name__ == "__main__":
    try:
        asyncio.run(cleanup())
    except Exception as e:
        print(f"❌ Error executing cleanup script: {e}")
        sys.exit(1)