#!/usr/bin/env python3
"""
Script to clean up stuck video predictions.
Deletes MiniAppVideoPrediction records that are not in a final state (succeeded, failed, canceled).
"""
import asyncio
import os
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from tortoise import Tortoise
from apps.api.src.domain.models import MiniAppVideoPrediction

async def cleanup():
    """Finds and deletes stuck video predictions."""
    print("Connecting to database...")
    
    # Connect to DB
    # Using the same default as other scripts, but respecting env var
    await Tortoise.init(
        db_url=os.getenv("DATABASE_URL", "postgres://user:pass@localhost:5432/mitai_bot"),
        modules={"models": ["apps.api.src.domain.models"]}
    )
    
    print("Searching for stuck predictions...")
    
    # Find predictions that are NOT in a final state OR are failed
    # We want to keep 'succeeded' and 'canceled' (maybe canceled too? User said "failed videos gone too")
    # User instruction: "Update scripts/cleanup_stuck_videos.py to also delete records with status='failed'."
    # So we keep only 'succeeded' and 'canceled' (if we want to keep canceled history).
    # Usually canceled is fine to keep as history, but failed often means retry.
    # Let's filter for status NOT IN ['succeeded', 'canceled']
    # This will include 'failed', 'queued', 'processing', 'starting'
    stuck_predictions = await MiniAppVideoPrediction.filter(
        status__not_in=['succeeded', 'canceled']
    ).all()
    
    count = len(stuck_predictions)
    print(f"Found {count} stuck video predictions.")
    
    if count > 0:
        print("Deleting records...")
        deleted_count = 0
        for pred in stuck_predictions:
            print(f"Deleting prediction {pred.prediction_id} (status: {pred.status}, created: {pred.queued_at})")
            await pred.delete()
            deleted_count += 1
            
        print(f"✅ Successfully deleted {deleted_count} stuck predictions.")
    else:
        print("✨ No stuck predictions found. System is clean.")

    # Close connections
    await Tortoise.close_connections()

if __name__ == "__main__":
    try:
        asyncio.run(cleanup())
    except Exception as e:
        print(f"❌ Error executing cleanup script: {e}")
        sys.exit(1)