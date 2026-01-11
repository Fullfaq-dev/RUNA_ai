from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Depends, Request
from tortoise.contrib.fastapi import HTTPNotFoundError

from apps.api.src.domain.models import Dialog, User
from apps.api.src.domain.schemas.dialog import DialogCreate, DialogOut, DialogUpdate
from apps.api.src.routes.security import get_current_user
from pydantic import BaseModel

router = APIRouter(prefix="/api/dialogs", tags=["dialogs"])


@router.get("/{user_id}", response_model=List[DialogOut])
async def list_dialogs(user_id: UUID, query: str | None = None, limit: int | None = None, offset: int = 0) -> List[DialogOut]:
	from apps.api.src.domain.models import Message
	
	items_q = Dialog.filter(user_id=user_id)
	if query:
		items_q = items_q.filter(title__icontains=query)
	items_q = items_q.order_by('-last_message_at', '-created_at')
	
	# Применяем пагинацию если указано
	if limit:
		items_q = items_q.limit(limit).offset(offset)
	
	items = await items_q.all()
	
	# Получаем пользователя для определения активного диалога
	user = await User.filter(id=user_id).first()
	
	# Автоматически устанавливаем первый диалог как активный, если нет активного
	if items and len(items) > 0 and user and not user.active_dialog_id:
		user.active_dialog_id = items[0].id
		await user.save()
		print(f"ℹ️  Автоматически установлен активный диалог: {items[0].id} для user {user_id}")
	
	# Формируем список с информацией об активности
	active_dialog_id = user.active_dialog_id if user else None
	
	result = []
	for d in items:
		# Считаем количество сообщений
		message_count = await Message.filter(dialog_id=d.id).count()
		
		# Используем provider_hint как model_id (он уже содержит ID модели от бота)
		# Fallback на preferred_text_model_id пользователя если не указан
		model_id = d.provider_hint or (user.preferred_text_model_id if user else None)
		
		result.append(DialogOut(
			id=d.id,
			user_id=d.user_id,
			title=d.title,
			provider_hint=d.provider_hint,
			model_id=model_id,
			is_active=(d.id == active_dialog_id),
			is_archived=d.is_archived,
			created_at=d.created_at.isoformat() if d.created_at else None,
			last_message_at=d.last_message_at.isoformat() if d.last_message_at else None,
			message_count=message_count
		))
	
	return result


@router.patch("/{dialog_id}/generate-title")
async def generate_dialog_title(dialog_id: UUID, current_user: User = Depends(get_current_user)) -> dict:
	"""Генерирует умное название диалога на основе первых сообщений."""
	from apps.api.src.domain.models import Message
	from apps.api.src.domain.providers.router import get_provider_by_modality
	
	# Проверяем что диалог принадлежит пользователю
	dialog = await Dialog.filter(id=dialog_id, user_id=current_user.id).first()
	if not dialog:
		raise HTTPException(status_code=404, detail="Dialog not found")
	
	# Получаем первые 5 сообщений диалога (пользователь и ИИ)
	all_messages = await Message.filter(
		dialog_id=dialog_id
	).order_by("created_at").limit(5)
	
	if not all_messages:
		return {"title": "Пустой диалог"}
	
	# Формируем контекст диалога для лучшего понимания темы
	context_lines = []
	for msg in all_messages:
		role_prefix = "Пользователь" if msg.role == "user" else "ИИ"
		# Ограничиваем длину каждого сообщения для контекста
		text_preview = msg.text[:150] if len(msg.text) > 150 else msg.text
		context_lines.append(f"{role_prefix}: {text_preview}")
	
	context = "\n".join(context_lines)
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
		# Используем модель пользователя для генерации названия
		model_id = current_user.preferred_text_model_id or "openai/gpt-4o-mini"
		provider = get_provider_by_modality("text", model_id=model_id)
		
		generated_title = await provider.generate(prompt=prompt, max_tokens=20)
		# Очищаем название от лишних символов
		title = generated_title.strip().strip('"').strip("'")
		
		# Проверяем качество сгенерированного названия
		if len(title) > 50:
			title = title[:47] + '...'
		
		# Если название слишком короткое или пустое, используем fallback
		if not title or len(title) < 3:
			raise Exception("Название слишком короткое")
		
		# Обновляем название диалога
		dialog.title = title
		await dialog.save()
		
		return {"title": title}
		
	except Exception as e:
		# Fallback: анализ ключевых слов из контекста
		user_messages = [msg.text.lower() for msg in all_messages if msg.role == "user"]
		all_text = " ".join(user_messages)
		
		if any(word in all_text for word in ['неаполь', 'италия', 'путешест', 'город', 'турци']):
			title = 'Путешествие'
		elif any(word in all_text for word in ['лошад', 'конь', 'животн', 'ферм']):
			title = 'О лошадях'
		elif any(word in all_text for word in ['программ', 'код', 'python', 'javascript', 'разработк']):
			title = 'Программирование'
		elif any(word in all_text for word in ['учеб', 'универ', 'образов', 'изуча']):
			title = 'Учеба'
		elif any(word in all_text for word in ['бизнес', 'работ', 'карьер', 'деньг']):
			title = 'Работа и бизнес'
		elif any(word in all_text for word in ['здоровь', 'спорт', 'фитнес', 'диет']):
			title = 'Здоровье'
		elif any(word in all_text for word in ['рецепт', 'готов', 'кухн', 'еда']):
			title = 'Рецепты'
		else:
			# Берем первые значимые слова из первого пользовательского сообщения
			first_user_msg = next((msg for msg in all_messages if msg.role == "user"), None)
			if first_user_msg:
				words = [w for w in first_user_msg.text.split()[:3] if len(w) > 2]
				title = ' '.join(words).capitalize()
				if len(title) > 30:
					title = title[:27] + '...'
			else:
				# Последний fallback
				fallback_titles = [
					"Вопросы к ИИ",
					"Диалог с помощником",
					"Консультация",
					"Обсуждение темы"
				]
				import random
				title = random.choice(fallback_titles)
		
		dialog.title = title
		await dialog.save()
		
		return {"title": title}


@router.post("/", response_model=DialogOut)
async def create_dialog(payload: DialogCreate) -> DialogOut:
	user = await User.filter(id=payload.user_id).first()
	if not user:
		raise HTTPException(status_code=404, detail="User not found")
	
	# Создаем диалог с инструкцией из user (последняя использованная)
	d = await Dialog.create(
		user_id=payload.user_id, 
		title=payload.title, 
		provider_hint=payload.provider_hint,
		instruction=user.text_instruction  # Копируем последнюю инструкцию
	)
	
	# Автоматически делаем новый диалог активным
	user.active_dialog_id = d.id
	await user.save()
	
	return DialogOut(
		id=d.id, 
		user_id=d.user_id, 
		title=d.title, 
		provider_hint=d.provider_hint,
		is_active=True
	)


@router.patch("/{dialog_id}", response_model=DialogOut, responses={404: {"model": HTTPNotFoundError}})
async def update_dialog(dialog_id: UUID, payload: DialogUpdate) -> DialogOut:
	d = await Dialog.filter(id=dialog_id).first()
	if not d:
		raise HTTPException(status_code=404, detail="Dialog not found")
	
	# Получаем пользователя для управления активным диалогом
	user = await User.filter(id=d.user_id).first()
	
	if payload.title is not None:
		d.title = payload.title
	if payload.provider_hint is not None:
		d.provider_hint = payload.provider_hint
	if payload.is_archived is not None:
		d.is_archived = payload.is_archived
	
	# Если установлен флаг active, обновляем активный диалог у пользователя
	if payload.active is not None and payload.active and user:
		user.active_dialog_id = dialog_id
		await user.save()
	
	await d.save()
	
	# Проверяем является ли диалог активным
	is_active = user.active_dialog_id == dialog_id if user else False
	
	return DialogOut(
		id=d.id,
		user_id=d.user_id,
		title=d.title,
		provider_hint=d.provider_hint,
		is_active=is_active,
		is_archived=d.is_archived
	)


@router.post("/set-active")
async def set_active_dialog_secure(request: Request, current_user: User = Depends(get_current_user)) -> dict:
	"""Устанавливает активный диалог для авторизованного пользователя"""
	
	try:
		body = await request.json()
		dialog_id = body.get("dialog_id")
		
		if not dialog_id:
			raise HTTPException(status_code=400, detail="dialog_id is required")
		
		dialog_uuid = UUID(dialog_id)
		
		# Проверяем что диалог принадлежит пользователю
		dialog = await Dialog.filter(id=dialog_uuid, user_id=current_user.id).first()
		if not dialog:
			raise HTTPException(status_code=404, detail="Dialog not found")
		
		# Устанавливаем активный диалог
		current_user.active_dialog_id = dialog_uuid
		await current_user.save()
		
		return {"success": True, "message": "Active dialog updated", "dialog_id": str(dialog_uuid)}
		
	except ValueError:
		raise HTTPException(status_code=400, detail="Invalid dialog_id format")
	except Exception as e:
		raise HTTPException(status_code=500, detail="Internal server error")


@router.delete("/{dialog_id}")
async def delete_dialog_secure(dialog_id: UUID, current_user: User = Depends(get_current_user)) -> dict:
	"""Удаляет диалог и все его сообщения с проверкой авторизации."""
	from apps.api.src.domain.models import Message
	
	# Проверяем что диалог принадлежит пользователю
	dialog = await Dialog.filter(id=dialog_id, user_id=current_user.id).first()
	if not dialog:
		raise HTTPException(status_code=404, detail="Dialog not found")
	
	# Удаляем все сообщения диалога
	await Message.filter(dialog_id=dialog_id).delete()
	
	# Удаляем сам диалог
	await dialog.delete()
	
	# Если это был активный диалог, обнуляем active_dialog_id
	if current_user.active_dialog_id == dialog_id:
		current_user.active_dialog_id = None
		await current_user.save()
	
	return {"ok": True, "message": "Dialog deleted"}


class ActiveDialogOut(BaseModel):
    active_dialog_id: Optional[UUID] = None


class ActiveDialogIn(BaseModel):
    dialog_id: UUID


@router.get("/active/{user_id}", response_model=ActiveDialogOut)
async def get_active_dialog(user_id: UUID) -> ActiveDialogOut:
    user = await User.filter(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return ActiveDialogOut(active_dialog_id=user.active_dialog_id)


@router.post("/active/{user_id}")
async def set_active_dialog(user_id: UUID, payload: ActiveDialogIn) -> dict:
    user = await User.filter(id=user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    # Ensure dialog belongs to the user
    dialog = await Dialog.filter(id=payload.dialog_id, user_id=user_id).first()
    if not dialog:
        raise HTTPException(status_code=404, detail="Dialog not found")
    user.active_dialog_id = payload.dialog_id
    await user.save()
    return {"ok": True}
