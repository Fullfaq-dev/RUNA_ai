#!/usr/bin/env python3
"""
Script to force fail a specific video prediction by ID.
Usage: python3 scripts/force_fail_video.py <prediction_id>
"""
import asyncio
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from tortoise import Tortoise
from apps.api.src.domain.models import MiniAppVideoPrediction

async def force_fail_video(prediction_id: str):
    """Finds and updates a specific video prediction to failed status."""
    print(f"Connecting to database...")
    
    # Connect to DB
    await Tortoise.init(
        db_url=os.getenv("DATABASE_URL", "postgres://user:pass@localhost:5432/mitai_bot"),
        modules={"models": ["apps.api.src.domain.models"]}
    )
    
    print(f"Searching for prediction ID: {prediction_id}")
    
    # Find the prediction
    prediction = await MiniAppVideoPrediction.get_or_none(prediction_id=prediction_id)
    
    if not prediction:
        print(f"❌ Prediction {prediction_id} not found.")
        await Tortoise.close_connections()
        return
    
    print(f"Found prediction: {prediction.prediction_id}")
    print(f"Current status: {prediction.status}")
    print(f"Model: {prediction.model_id}")
    print(f"Created at: {prediction.queued_at}")
    
    if prediction.status in ['succeeded', 'failed', 'canceled']:
        print(f"⚠️ Prediction is already in final state: {prediction.status}")
        confirm = input("Do you want to overwrite it to 'failed'? (y/n): ").strip().lower()
        if confirm != 'y':
            print("Operation cancelled.")
            await Tortoise.close_connections()
            return

    print(f"Updating status to 'failed'...")
    
    prediction.status = 'failed'
    prediction.error_message = "Manually marked as failed by admin"
    prediction.completed_at = datetime.utcnow()
    
    await prediction.save()
    
    print(f"✅ Successfully updated {prediction_id} to 'failed'.")
    
    # Close connections
    await Tortoise.close_connections()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 scripts/force_fail_video.py <prediction_id>")
        sys.exit(1)
        
    prediction_id = sys.argv[1]
    
    try:
        asyncio.run(force_fail_video(prediction_id))
    except Exception as e:
        print(f"❌ Error executing script: {e}")
        sys.exit(1)
