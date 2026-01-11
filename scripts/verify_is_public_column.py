#!/usr/bin/env python3
"""
Скрипт для проверки наличия колонки is_public в таблице users
"""
import asyncio
import logging
import sys
from pathlib import Path

# Добавляем путь к корню проекта
sys.path.append(str(Path(__file__).parent.parent))

from tortoise import Tortoise
from apps.api.src.config.tortoise import get_tortoise_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def verify_column():
    """Проверяет наличие колонки"""
    try:
        db_url = "postgres://mitai:mitai@localhost:5432/mitai"
        config = get_tortoise_config(db_url)
        await Tortoise.init(config=config)
        
        conn = Tortoise.get_connection("default")
        
        # Запрос для проверки колонок в таблице users
        query = """
        SELECT column_name, data_type, column_default, is_nullable
        FROM information_schema.columns 
        WHERE table_name = 'users' AND column_name = 'is_public';
        """
        
        result = await conn.execute_query(query)
        
        # execute_query returns (affected_rows, rows) for some backends/queries
        # For SELECT, it often returns (row_count, rows)
        
        rows_count = result[0]
        rows = result[1]
        
        if rows_count > 0:
            logger.info(f"✅ Column 'is_public' found in 'users' table!")
            logger.info(f"Details: {rows}")
            return True
        else:
            logger.error("❌ Column 'is_public' NOT found in 'users' table!")
            return False
            
    except Exception as e:
        logger.error(f"Verification failed: {e}")
        return False
    finally:
        await Tortoise.close_connections()

if __name__ == "__main__":
    asyncio.run(verify_column())