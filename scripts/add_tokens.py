#!/usr/bin/env python3
import asyncio
import os
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from tortoise import Tortoise
from apps.api.src.domain.models import User

async def main():
    print("Подключение к базе данных...")
    await Tortoise.init(
        db_url=os.getenv("DATABASE_URL", "postgres://user:pass@localhost:5432/mitai_bot"),
        modules={"models": ["apps.api.src.domain.models"]}
    )
    
    users = await User.all()
    print(f"Найдено пользователей: {len(users)}")
    
    for user in users:
        user.balance_tokens += 10000
        await user.save()
        print(f"Добавлено 10000 токенов пользователю {user.id}. Новый баланс: {user.balance_tokens}")
    
    print(f"\n✅ Миграция завершена! Обработано пользователей: {len(users)}")
    await Tortoise.close_connections()

if __name__ == "__main__":
    asyncio.run(main())