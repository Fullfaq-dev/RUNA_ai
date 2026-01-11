"""Handlers for video generation in bot."""
from __future__ import annotations

from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram_i18n import I18nContext

from apps.bot.src.platform.telegram.states import AppStates
from apps.bot.src.services.rabbitmq import publish_task
from apps.bot.src.config.settings import settings
from apps.bot.src.utils.typing_utils import with_typing

router = Router()


@router.message(AppStates.veo_menu, F.text)
@with_typing()
async def handle_video_prompt(message: Message, state: FSMContext, i18n: I18nContext) -> None:
	"""Handle text prompt for video generation."""
	prompt = message.text
	
	# Send to queue with default settings
	await publish_task(
		settings.QUEUE_GENERATE_VIDEO,
		{
			"tg_id": message.from_user.id,
			"chat_id": message.chat.id,
			"prompt": prompt,
			"model_id": "veo3",  # Default model
			"aspect": "16:9",  # Default aspect
		}
	)
	
	await message.answer(
		"🎬 Генерация видео началась!\n\n"
		"Это может занять до 6 минут. Результат будет отправлен в этот чат.\n\n"
		f"Ваш запрос: {prompt[:100]}{'...' if len(prompt) > 100 else ''}"
	)

