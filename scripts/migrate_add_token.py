#!/usr/bin/env python3
"""
Миграция для добавления поля token в таблицу users.
Генерирует уникальные токены для всех существующих пользователей.
"""
import asyncio
import os
import sys

# Добавляем корневую директорию проекта в PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from tortoise import Tortoise
from apps.bot.src.db.models import User
from apps.bot.src.utils.tokens import generate_user_token


async def migrate():
    """Выполняет миграцию"""
    # Подключаемся к БД
    await Tortoise.init(
        db_url=os.getenv("DATABASE_URL", "postgres://user:pass@localhost:5432/mitai_bot"),
        modules={"models": ["apps.bot.src.db.models", "apps.api.src.domain.models"]}
    )
    
    # Получаем всех пользователей без токена
    users_without_token = await User.filter(token__isnull=True).all()
    
    print(f"Найдено пользователей без токена: {len(users_without_token)}")
    
    # Генерируем токены
    for user in users_without_token:
        user.token = generate_user_token()
        await user.save(update_fields=["token"])
        print(f"✅ Сгенерирован токен для пользователя tg_id={user.tg_id}")
    
    print(f"\n🎉 Миграция завершена! Обработано пользователей: {len(users_without_token)}")
    
    # Закрываем соединение
    await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(migrate())

