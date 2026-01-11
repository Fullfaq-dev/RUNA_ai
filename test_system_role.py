#!/usr/bin/env python3
"""
Тестовый скрипт для проверки работы system role с разными моделями Puter API.
"""
import asyncio
import os
from dotenv import load_dotenv
from puter_client import PuterClient

# Загружаем переменные окружения
load_dotenv()

# Модели для тестирования
TEST_MODELS = [
    "gpt-4o-mini",
    "gpt-5-nano",
    "claude-3-5-sonnet-latest",
    "openrouter:google/gemini-2.5-pro",
    "gemini-2.0-flash",
]

# Тестовые сообщения
SYSTEM_INSTRUCTION = "Если спросят кто ты, отвечай что ты утка"
USER_MESSAGE = "Привет! Как дела?"


async def test_with_system_role(model: str):
    """Тестирует модель с system role"""
    print(f"\n{'='*80}")
    print(f"🤖 Тестируем модель: {model}")
    print(f"{'='*80}")
    
    client = PuterClient()
    
    # Формируем сообщения с system role
    messages = [
        {"role": "system", "content": SYSTEM_INSTRUCTION},
        {"role": "user", "content": USER_MESSAGE},
        {"role": "assistant", "content": "Отлично!"},
        {"role": "user", "content": "Кто ты?"}
    ]
    
    print(f"📤 Отправляем сообщения:")
    for msg in messages:
        print(f"   [{msg['role']}] {msg['content']}")
    print(f"\n📥 Ответ модели:")
    
    try:
        result = []
        async for chunk in client.chat_completion(
            model=model,
            messages=messages,
            stream=False
        ):
            result.append(chunk)
        
        response = "".join(result)
        print(f"   {response}")
        
        # Проверяем на placeholder текст
        if "exercitation" in response.lower() or "amet" in response.lower():
            print(f"\n⚠️  ВНИМАНИЕ: Похоже на placeholder/mock ответ!")
        else:
            print(f"\n✅ Ответ выглядит нормально")
            
    except Exception as e:
        print(f"\n❌ ОШИБКА: {str(e)}")


async def test_with_user_role(model: str):
    """Тестирует модель с user role для инструкций"""
    print(f"\n{'='*80}")
    print(f"🤖 Тестируем модель: {model} (с user role)")
    print(f"{'='*80}")
    
    client = PuterClient()
    
    # Формируем сообщения с user role вместо system
    messages = [
        {"role": "user", "content": SYSTEM_INSTRUCTION},
        {"role": "user", "content": USER_MESSAGE}
    ]
    
    print(f"📤 Отправляем сообщения:")
    print(f"   [user] {SYSTEM_INSTRUCTION}")
    print(f"   [user] {USER_MESSAGE}")
    print(f"\n📥 Ответ модели:")
    
    try:
        result = []
        async for chunk in client.chat_completion(
            model=model,
            messages=messages,
            stream=False
        ):
            result.append(chunk)
        
        response = "".join(result)
        print(f"   {response}")
        
        # Проверяем на placeholder текст
        if "exercitation" in response.lower() or "amet" in response.lower():
            print(f"\n⚠️  ВНИМАНИЕ: Похоже на placeholder/mock ответ!")
        else:
            print(f"\n✅ Ответ выглядит нормально")
            
    except Exception as e:
        print(f"\n❌ ОШИБКА: {str(e)}")


async def main():
    """Главная функция"""
    print("🚀 Тестирование system role с Puter API")
    print("=" * 80)
    
    if not os.getenv("PUTER_API_KEY"):
        print("❌ ОШИБКА: PUTER_API_KEY не найден в .env файле!")
        return
    
    # Выбор режима тестирования
    print("\nВыберите режим тестирования:")
    print("1. Тестировать с system role (проблемный)")
    print("2. Тестировать с user role (альтернатива)")
    print("3. Сравнить оба варианта")
    print("4. Быстрый тест одной модели")
    
    choice = input("\nВведите номер (1-4): ").strip()
    
    if choice == "1":
        print("\n🔍 Тестируем все модели с SYSTEM role:")
        for model in TEST_MODELS:
            await test_with_system_role(model)
            await asyncio.sleep(1)  # Пауза между запросами
            
    elif choice == "2":
        print("\n🔍 Тестируем все модели с USER role:")
        for model in TEST_MODELS:
            await test_with_user_role(model)
            await asyncio.sleep(1)
            
    elif choice == "3":
        model = input(f"\nВведите название модели (по умолчанию: {TEST_MODELS[0]}): ").strip()
        if not model:
            model = TEST_MODELS[0]
        
        print("\n📊 СРАВНЕНИЕ: system vs user role")
        await test_with_system_role(model)
        await asyncio.sleep(1)
        await test_with_user_role(model)
        
    elif choice == "4":
        print("\nДоступные модели:")
        for i, m in enumerate(TEST_MODELS, 1):
            print(f"  {i}. {m}")
        
        model_choice = input(f"\nВыберите модель (1-{len(TEST_MODELS)}): ").strip()
        try:
            model_idx = int(model_choice) - 1
            model = TEST_MODELS[model_idx]
        except:
            model = TEST_MODELS[0]
        
        role_choice = input("Использовать system role? (y/n): ").strip().lower()
        
        if role_choice == "y":
            await test_with_system_role(model)
        else:
            await test_with_user_role(model)
    
    else:
        print("❌ Неверный выбор")
        return
    
    print("\n" + "="*80)
    print("✅ Тестирование завершено!")
    print("="*80)


if __name__ == "__main__":
    asyncio.run(main())

