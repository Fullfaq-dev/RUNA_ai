#!/usr/bin/env python3
"""Скрипт для обновления названий диалогов."""

import asyncio
from tortoise import Tortoise
from apps.api.src.domain.models import Dialog, Message
from apps.api.src.config.tortoise import TORTOISE_ORM

async def update_dialog_titles():
    """Обновляет названия диалогов на основе содержимого."""
    await Tortoise.init(config=TORTOISE_ORM)
    
    # Находим диалоги с названием "Новый диалог"
    dialogs = await Dialog.filter(title="Новый диалог").all()
    
    print(f"Найдено {len(dialogs)} диалогов для обновления")
    
    for dialog in dialogs:
        try:
            # Получаем первые 5 сообщений (пользователь и ИИ) для контекста
            messages = await Message.filter(
                dialog_id=dialog.id
            ).order_by("created_at").limit(5)
            
            if messages:
                # Формируем контекст диалога
                context_lines = []
                for msg in messages:
                    role_prefix = "Пользователь" if msg.role == "user" else "ИИ"
                    context_lines.append(f"{role_prefix}: {msg.text[:100]}")
                
                context = "\n".join(context_lines)
                
                # Используем ИИ для генерации умного названия
                from apps.api.src.domain.providers.router import get_provider_by_modality
                
                prompt = f"""Проанализируй этот диалог и создай короткое название (максимум 3-4 слова):

{context}

Требования:
- Отражай ОСНОВНУЮ тему разговора
- Будь конкретным и понятным
- Используй русский язык
- Максимум 4 слова
- НЕ используй кавычки

Примеры хороших названий:
- "Рецепт борща"
- "Python для начинающих"
- "Планы на отпуск"
- "Советы по фитнесу"

Отвечай ТОЛЬКО названием без лишних слов."""

                try:
                    provider = get_provider_by_modality("text", model_id="openai/gpt-4o-mini")
                    generated_title = await provider.generate(prompt=prompt, max_tokens=20)
                    new_title = generated_title.strip().strip('"').strip("'")
                    
                    # Проверяем длину и качество
                    if len(new_title) > 50:
                        new_title = new_title[:47] + '...'
                    
                    # Fallback если генерация не удалась
                    if not new_title or len(new_title) < 3:
                        raise Exception("Пустое название")
                        
                except Exception as ai_error:
                    print(f"⚠️  ИИ генерация не удалась: {ai_error}")
                    # Fallback: анализ ключевых слов
                    user_messages = [msg.text.lower() for msg in messages if msg.role == "user"]
                    all_text = " ".join(user_messages)
                    
                    if any(word in all_text for word in ['неаполь', 'италия', 'путешест', 'город', 'турци']):
                        new_title = 'Путешествие'
                    elif any(word in all_text for word in ['лошад', 'конь', 'животн', 'ферм']):
                        new_title = 'О лошадях'
                    elif any(word in all_text for word in ['программ', 'код', 'python', 'javascript', 'разработк']):
                        new_title = 'Программирование'
                    elif any(word in all_text for word in ['учеб', 'универ', 'образов', 'изуча']):
                        new_title = 'Учеба'
                    elif any(word in all_text for word in ['бизнес', 'работ', 'карьер', 'деньг']):
                        new_title = 'Работа и бизнес'
                    elif any(word in all_text for word in ['здоровь', 'спорт', 'фитнес', 'диет']):
                        new_title = 'Здоровье'
                    elif any(word in all_text for word in ['рецепт', 'готов', 'кухн', 'еда']):
                        new_title = 'Рецепты'
                    else:
                        # Берем первые 3 значимых слова из первого сообщения
                        first_user_msg = next((msg for msg in messages if msg.role == "user"), None)
                        if first_user_msg:
                            words = [w for w in first_user_msg.text.split()[:4] if len(w) > 2]
                            new_title = ' '.join(words).capitalize()
                            if len(new_title) > 30:
                                new_title = new_title[:27] + '...'
                        else:
                            new_title = 'Диалог с ИИ'
                
                # Обновляем название
                dialog.title = new_title
                await dialog.save()
                
                print(f"✅ Диалог {dialog.id}: '{new_title}'")
            else:
                print(f"⚠️  Диалог {dialog.id}: нет сообщений")
                
        except Exception as e:
            print(f"❌ Ошибка обновления диалога {dialog.id}: {e}")
    
    await Tortoise.close_connections()
    print("🎉 Обновление завершено")

if __name__ == "__main__":
    asyncio.run(update_dialog_titles())