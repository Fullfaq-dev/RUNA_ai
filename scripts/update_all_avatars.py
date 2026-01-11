#!/usr/bin/env python3
"""
Script to force update avatars for all users from Telegram.
This will download profile photos from Telegram and upload them to S3.
"""
import asyncio
import logging
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aiogram import Bot
from tortoise import Tortoise

from apps.api.src.domain.models import User
from apps.bot.src.services.avatars import download_and_upload_avatar
from apps.bot.src.config.settings import settings

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def update_all_avatars():
    """Update avatars for all users."""
    # Initialize Tortoise ORM
    await Tortoise.init(
        db_url=settings.DATABASE_URL,
        modules={'models': ['apps.api.src.domain.models']}
    )
    
    # Initialize bot
    bot = Bot(token=settings.TELEGRAM_TOKEN)
    
    try:
        # Get all users
        users = await User.all()
        logger.info(f"Found {len(users)} users to update")
        
        success_count = 0
        skipped_count = 0
        error_count = 0
        
        for user in users:
            try:
                logger.info(f"Processing user {user.id} (tg_id: {user.tg_id})")
                
                # Download and upload avatar
                avatar_url = await download_and_upload_avatar(
                    bot=bot,
                    tg_id=user.tg_id,
                    user_id=str(user.id)
                )
                
                if avatar_url:
                    # Update user's avatar_url in database
                    user.avatar_url = avatar_url
                    await user.save()
                    logger.info(f"✓ Updated avatar for user {user.id}: {avatar_url}")
                    success_count += 1
                else:
                    # Clear old SVG URLs if no photo available
                    if user.avatar_url:
                        logger.info(f"⊘ Clearing old avatar URL for user {user.id} (no Telegram photo)")
                        user.avatar_url = None
                        await user.save()
                    else:
                        logger.info(f"⊘ No avatar for user {user.id} (private or no photo)")
                    skipped_count += 1
                    
            except Exception as e:
                logger.error(f"✗ Error updating avatar for user {user.id}: {e}")
                error_count += 1
                
        logger.info("\n" + "="*50)
        logger.info("Avatar Update Summary:")
        logger.info(f"  Success: {success_count}")
        logger.info(f"  Skipped: {skipped_count}")
        logger.info(f"  Errors:  {error_count}")
        logger.info(f"  Total:   {len(users)}")
        logger.info("="*50)
        
    finally:
        await bot.session.close()
        await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(update_all_avatars())