from __future__ import annotations

from tortoise import fields
from tortoise.models import Model


class User(Model):
	id = fields.UUIDField(pk=True)
	tg_id = fields.BigIntField(unique=True)
	username = fields.CharField(max_length=255, null=True)
	first_name = fields.CharField(max_length=255, null=True)
	last_name = fields.CharField(max_length=255, null=True)
	avatar_url = fields.TextField(null=True)
	lang = fields.CharField(max_length=16, default="ru")
	# Auth token for miniapp access
	token = fields.CharField(max_length=64, unique=True, null=True)
	# Text module preferences
	preferred_text_model_id = fields.CharField(max_length=128, default="openai/gpt-5.1")
	text_instruction = fields.TextField(null=True)
	# Model-specific settings (JSON: {model_id: {temperature: 1.0, ...}})
	model_settings = fields.JSONField(null=True)
	# Active dialog selection (user preference)
	active_dialog_id = fields.UUIDField(null=True)
	accepted_terms_at = fields.DatetimeField(null=True)
	balance_tokens = fields.BigIntField(default=0)
	# UTM Attribution fields
	utm_source = fields.CharField(max_length=255, null=True)
	utm_medium = fields.CharField(max_length=255, null=True)
	utm_campaign = fields.CharField(max_length=255, null=True)
	utm_term = fields.CharField(max_length=255, null=True)
	utm_content = fields.CharField(max_length=255, null=True)
	utm_timestamp = fields.DatetimeField(null=True)
	referrer_url = fields.TextField(null=True)
	# Personalization fields
	enable_personalization = fields.BooleanField(default=False)
	ai_memory = fields.BooleanField(default=False)  # Toggle для включения/отключения памяти ИИ
	ai_personality = fields.CharField(max_length=50, default="Дружелюбный")
	user_nickname = fields.CharField(max_length=255, null=True)
	user_profession = fields.CharField(max_length=255, null=True)
	user_details = fields.TextField(null=True)
	is_public = fields.BooleanField(default=False)
	created_at = fields.DatetimeField(auto_now_add=True)
	updated_at = fields.DatetimeField(null=True, auto_now=True)

	class Meta:
		table = "users"
		indexes = (("tg_id",), ("lang",), ("token",))


class Dialog(Model):
	id = fields.UUIDField(pk=True)
	user = fields.ForeignKeyField("models.User", related_name="dialogs", on_delete=fields.CASCADE)
	title = fields.TextField()
	instruction = fields.TextField(null=True)  # Инструкция для этого диалога
	provider_hint = fields.TextField(null=True)
	is_archived = fields.BooleanField(default=False)  # Флаг архивирования
	created_at = fields.DatetimeField(auto_now_add=True)
	last_message_at = fields.DatetimeField(null=True)

	class Meta:
		table = "dialogs"
		indexes = (("user_id", "created_at"), ("user_id", "last_message_at"), ("user_id", "is_archived"))


class Message(Model):
	id = fields.BigIntField(pk=True)
	dialog = fields.ForeignKeyField("models.Dialog", related_name="messages", on_delete=fields.CASCADE)
	role = fields.CharField(max_length=16)
	text = fields.TextField()
	tokens_in = fields.IntField(null=True)
	tokens_out = fields.IntField(null=True)
	created_at = fields.DatetimeField(auto_now_add=True)

	class Meta:
		table = "messages"
		indexes = (("dialog_id", "created_at"),)


class Attachment(Model):
	id = fields.BigIntField(pk=True)
	message = fields.ForeignKeyField("models.Message", related_name="attachments", on_delete=fields.CASCADE)
	s3_key = fields.TextField()
	mime = fields.CharField(max_length=255)
	size = fields.BigIntField()
	created_at = fields.DatetimeField(auto_now_add=True)

	class Meta:
		table = "attachments"
		indexes = (("message_id",), ("created_at",))


class UsageLog(Model):
	id = fields.BigIntField(pk=True)
	user = fields.ForeignKeyField("models.User", related_name="usage_logs", on_delete=fields.CASCADE)
	modality = fields.CharField(max_length=16)
	units = fields.BigIntField()
	cost_cents = fields.BigIntField(default=0)
	created_at = fields.DatetimeField(auto_now_add=True)

	class Meta:
		table = "usage_logs"
		indexes = (("user_id", "created_at"), ("modality", "created_at"))


class ImgFluxPrefs(Model):
    id = fields.BigIntField(pk=True)
    user = fields.ForeignKeyField("models.User", related_name="imgflux_prefs", on_delete=fields.CASCADE)
    model_id = fields.CharField(max_length=64)
    parallel = fields.IntField()
    seed_random = fields.BooleanField()
    seed = fields.IntField(null=True)
    aspect = fields.CharField(max_length=8)
    cfg = fields.FloatField()
    steps = fields.IntField()
    ref_strength = fields.IntField()
    raw_mode = fields.BooleanField(default=False)
    updated_at = fields.DatetimeField(auto_now=True, null=True)

    class Meta:
        table = "img_flux_prefs"
        indexes = (("user_id",),)


class FluxPrediction(Model):
    id = fields.BigIntField(pk=True)
    prediction_id = fields.CharField(max_length=255, unique=True)
    user = fields.ForeignKeyField("models.User", related_name="flux_predictions", on_delete=fields.CASCADE)
    tg_id = fields.BigIntField()
    chat_id = fields.BigIntField()
    prompt = fields.TextField()
    model_id = fields.CharField(max_length=64)
    status = fields.CharField(max_length=32, default="starting")  # starting, processing, succeeded, failed, canceled
    created_at = fields.DatetimeField(auto_now_add=True)
    completed_at = fields.DatetimeField(null=True)

    class Meta:
        table = "flux_predictions"
        indexes = (("prediction_id",), ("user_id",), ("status",))


class VeoPrediction(Model):
    id = fields.BigIntField(pk=True)
    operation_name = fields.CharField(max_length=512, unique=True)  # Google operation ID
    user = fields.ForeignKeyField("models.User", related_name="veo_predictions", on_delete=fields.CASCADE)
    tg_id = fields.BigIntField()
    chat_id = fields.BigIntField()
    prompt = fields.TextField()
    model_id = fields.CharField(max_length=64)  # veo-3.0-generate-001, veo-3.0-fast-generate-001, veo-2.0-generate-001
    aspect = fields.CharField(max_length=8)  # 16:9, 9:16
    status = fields.CharField(max_length=32, default="processing")  # processing, succeeded, failed
    video_uri = fields.TextField(null=True)  # Google storage URI
    s3_key = fields.TextField(null=True)  # Our S3 key after download
    error_message = fields.TextField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    completed_at = fields.DatetimeField(null=True)
    last_poll_at = fields.DatetimeField(null=True)

    class Meta:
        table = "veo_predictions"
        indexes = (("operation_name",), ("user_id",), ("status",), ("last_poll_at",))


class ImgMjPrefs(Model):
    id = fields.BigIntField(pk=True)
    user = fields.ForeignKeyField("models.User", related_name="imgmj_prefs", on_delete=fields.CASCADE)
    version = fields.CharField(max_length=16)
    style = fields.CharField(max_length=32)
    quality = fields.CharField(max_length=8)
    ratio = fields.CharField(max_length=8)
    chaos = fields.IntField()
    stylize = fields.IntField()
    weird = fields.IntField()
    exp = fields.IntField()
    sref = fields.TextField(null=True)
    sw = fields.IntField(default=0)
    oref = fields.TextField(null=True)
    ow = fields.IntField(default=0)
    tile = fields.BooleanField(default=False)
    negative = fields.TextField(null=True)
    prompt = fields.TextField(null=True)
    updated_at = fields.DatetimeField(auto_now=True, null=True)

    class Meta:
        table = "img_mj_prefs"
        indexes = (("user_id",),)


class ImgVeoPrefs(Model):
    id = fields.BigIntField(pk=True)
    user = fields.ForeignKeyField("models.User", related_name="imgveo_prefs", on_delete=fields.CASCADE)
    model_id = fields.CharField(max_length=64)
    duration = fields.CharField(max_length=8)
    aspect = fields.CharField(max_length=8)
    updated_at = fields.DatetimeField(auto_now=True, null=True)

    class Meta:
        table = "img_veo_prefs"
        indexes = (("user_id",),)


class Post(Model):
 """Пост с сгенерированным контентом пользователя в ленте"""
 id = fields.UUIDField(pk=True)
 user = fields.ForeignKeyField("models.User", related_name="posts", on_delete=fields.CASCADE)
 # Тип контента: text, image, video
 content_type = fields.CharField(max_length=16)
 # Текст поста или описание
 caption = fields.TextField(null=True)
 # Ссылка на медиа (S3 key для изображений/видео)
 media_s3_key = fields.TextField(null=True)
 # Метаданные генерации (модель, параметры и т.д.)
 generation_metadata = fields.JSONField(null=True)
 # Статистика
 likes_count = fields.IntField(default=0)
 comments_count = fields.IntField(default=0)
 # Видимость
 is_public = fields.BooleanField(default=True)
 created_at = fields.DatetimeField(auto_now_add=True)
 updated_at = fields.DatetimeField(null=True, auto_now=True)

 class Meta:
  table = "posts"
  indexes = (("user_id", "created_at"), ("is_public", "created_at"))


class Follow(Model):
 """Подписки между пользователями"""
 id = fields.BigIntField(pk=True)
 follower = fields.ForeignKeyField("models.User", related_name="following", on_delete=fields.CASCADE)
 following = fields.ForeignKeyField("models.User", related_name="followers", on_delete=fields.CASCADE)
 created_at = fields.DatetimeField(auto_now_add=True)

 class Meta:
  table = "follows"
  indexes = (("follower_id", "following_id"), ("following_id",))
  unique_together = (("follower_id", "following_id"),)


class Like(Model):
 """Лайки на посты"""
 id = fields.BigIntField(pk=True)
 user = fields.ForeignKeyField("models.User", related_name="likes", on_delete=fields.CASCADE)
 post = fields.ForeignKeyField("models.Post", related_name="likes", on_delete=fields.CASCADE)
 created_at = fields.DatetimeField(auto_now_add=True)

 class Meta:
  table = "likes"
  indexes = (("post_id", "created_at"), ("user_id",))
  unique_together = (("user_id", "post_id"),)


class Comment(Model):
 """Комментарии к постам"""
 id = fields.BigIntField(pk=True)
 user = fields.ForeignKeyField("models.User", related_name="comments", on_delete=fields.CASCADE)
 post = fields.ForeignKeyField("models.Post", related_name="comments", on_delete=fields.CASCADE)
 text = fields.TextField()
 created_at = fields.DatetimeField(auto_now_add=True)
 updated_at = fields.DatetimeField(null=True, auto_now=True)

 class Meta:
   table = "comments"
   indexes = (("post_id", "created_at"), ("user_id",))


class MiniAppVideoPrediction(Model):
	"""Модель для отслеживания генерации видео из мини-приложения через RabbitMQ"""
	id = fields.UUIDField(pk=True)
	prediction_id = fields.CharField(max_length=255, unique=True)  # Наш внутренний ID
	replicate_prediction_id = fields.CharField(max_length=255, null=True, unique=True)  # ID от Replicate
	
	# User context
	user = fields.ForeignKeyField("models.User", related_name="miniapp_video_predictions", on_delete=fields.CASCADE)
	session_id = fields.CharField(max_length=64, null=True)  # Browser session для recovery
	
	# Generation parameters
	prompt = fields.TextField()
	model_id = fields.CharField(max_length=64)  # "veo-3", "openai/sora-2", etc.
	mode = fields.CharField(max_length=16, default="txt2video")  # txt2video, img2video
	settings = fields.JSONField(null=True)  # aspect_ratio, duration, quality, etc.
	input_image_s3_key = fields.TextField(null=True)  # For img2video mode
	
	# Status tracking - совместимо с RabbitMQ worker lifecycle
	status = fields.CharField(max_length=32, default="queued")  # queued, processing, succeeded, failed, canceled
	progress = fields.IntField(default=0)  # 0-100%
	
	# Queue integration
	rabbitmq_message_id = fields.CharField(max_length=255, null=True)  # RabbitMQ message tracking
	queued_at = fields.DatetimeField(auto_now_add=True)
	processing_started_at = fields.DatetimeField(null=True)  # When worker picked up
	worker_id = fields.CharField(max_length=64, null=True)  # Which worker is processing
	retry_count = fields.IntField(default=0)
	max_retries = fields.IntField(default=3)
	
	# Results
	output_video_url = fields.TextField(null=True)  # Replicate output URL
	s3_key = fields.TextField(null=True)  # S3 key after downloading
	last_frame_s3_key = fields.CharField(max_length=255, null=True)  # S3 key for the last frame
	s3_presigned_url = fields.TextField(null=True)  # Presigned S3 URL for frontend
	error_message = fields.TextField(null=True)
	completed_at = fields.DatetimeField(null=True)
	
	# Webhook tracking
	webhook_received_at = fields.DatetimeField(null=True)
	webhook_attempts = fields.IntField(default=0)
	
	# Cost tracking
	estimated_cost_cents = fields.IntField(null=True)
	actual_cost_cents = fields.IntField(null=True)
	
	# Metadata для debugging и analytics
	generation_metadata = fields.JSONField(null=True)  # Replicate response metadata
	user_agent = fields.TextField(null=True)
	ip_address = fields.CharField(max_length=45, null=True)

	class Meta:
		table = "miniapp_video_predictions"
		indexes = (
			("prediction_id",),
			("replicate_prediction_id",),
			("user_id", "queued_at"),
			("status", "queued_at"),
			("session_id", "status"),
			("worker_id", "status"),
			("webhook_received_at",),
			("rabbitmq_message_id",),
		)


class MiniAppImagePrediction(Model):
	"""Модель для отслеживания генерации изображений из мини-приложения через RabbitMQ"""
	id = fields.UUIDField(pk=True)
	prediction_id = fields.CharField(max_length=255, unique=True)  # Наш внутренний ID
	
	# User context
	user = fields.ForeignKeyField("models.User", related_name="miniapp_image_predictions", on_delete=fields.CASCADE)
	session_id = fields.CharField(max_length=64, null=True)  # Browser session для recovery
	
	# Generation parameters
	prompt = fields.TextField()
	model_id = fields.CharField(max_length=64)  # "gemini-3-pro-image-preview"
	aspect_ratio = fields.CharField(max_length=16, default="1:1")
	settings = fields.JSONField(null=True)
	
	# Status tracking
	status = fields.CharField(max_length=32, default="queued")  # queued, processing, succeeded, failed, canceled
	
	# Queue integration
	rabbitmq_message_id = fields.CharField(max_length=255, null=True)
	queued_at = fields.DatetimeField(auto_now_add=True)
	processing_started_at = fields.DatetimeField(null=True)
	worker_id = fields.CharField(max_length=64, null=True)
	retry_count = fields.IntField(default=0)
	max_retries = fields.IntField(default=3)
	
	# Results
	output_image_url = fields.TextField(null=True)  # URL from provider
	s3_key = fields.TextField(null=True)  # S3 key after downloading
	thumbnail_s3_key = fields.CharField(max_length=255, null=True)  # S3 key for the thumbnail
	s3_presigned_url = fields.TextField(null=True)  # Presigned S3 URL for frontend
	error_message = fields.TextField(null=True)
	completed_at = fields.DatetimeField(null=True)
	
	# Cost tracking
	estimated_cost_cents = fields.IntField(null=True)
	actual_cost_cents = fields.IntField(null=True)
	
	# Metadata
	generation_metadata = fields.JSONField(null=True)
	user_agent = fields.TextField(null=True)
	ip_address = fields.CharField(max_length=45, null=True)

	class Meta:
		table = "miniapp_image_predictions"
		indexes = (
			("prediction_id",),
			("user_id", "queued_at"),
			("status", "queued_at"),
			("session_id", "status"),
			("worker_id", "status"),
			("rabbitmq_message_id",),
		)


class UserAttribution(Model):
	"""Модель для хранения истории UTM атрибуций пользователей"""
	id = fields.UUIDField(pk=True)
	user = fields.ForeignKeyField("models.User", related_name="attributions", on_delete=fields.CASCADE)
	
	# UTM данные
	utm_source = fields.CharField(max_length=255, null=True)
	utm_medium = fields.CharField(max_length=255, null=True)
	utm_campaign = fields.CharField(max_length=255, null=True)
	utm_term = fields.CharField(max_length=255, null=True)
	utm_content = fields.CharField(max_length=255, null=True)
	
	# Контекст визита
	visit_timestamp = fields.DatetimeField(auto_now_add=True)
	session_id = fields.CharField(max_length=64, null=True)
	user_agent = fields.TextField(null=True)
	
	# Результаты
	converted = fields.BooleanField(default=False)
	conversion_timestamp = fields.DatetimeField(null=True)
	
	class Meta:
		table = "user_attribution"
		indexes = (("user_id", "visit_timestamp"), ("utm_source", "utm_campaign"), ("converted",))
