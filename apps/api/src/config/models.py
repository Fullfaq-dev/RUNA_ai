"""Unified configuration for available AI models."""
from typing import List, Optional
from pydantic import BaseModel, Field


class ModelConfig(BaseModel):
    """Configuration for a single AI model."""
    id: str  # OpenRouter model ID (e.g., "openai/gpt-4o")
    name: str  # User-friendly name
    description: str  # Short description
    provider: str  # Provider name (OpenAI, Anthropic, etc.)
    context_length: int = 128000  # Default context length
    is_recommended: bool = False  # Highlight recommended models
    
    # Vision capabilities
    supports_vision: bool = True  # All 20 models support vision
    vision_formats: List[str] = Field(default_factory=lambda: ["jpeg", "jpg", "png", "gif", "webp"])  # Supported image formats
    max_image_size: int = 20971520  # Maximum image size in bytes (20MB)
    max_images_per_request: int = 10  # Maximum number of images per request
    max_total_vision_size: int = 209715200  # Total vision content limit in bytes (200MB)
    
    # System message support
    supports_system_role: bool = True  # Whether model supports system role


# Curated list of available models
AVAILABLE_MODELS: List[ModelConfig] = [
    ModelConfig(
    id="openai/gpt-5.1",
    name="GPT-5.1",
    description="Самая мощная универсальная модель OpenAI с полной поддержкой изображений. Лучше всего подходит для сложных задач: стратегия, анализ, бизнес-логика, программирование, длинные цепочки рассуждений, создание сложных проектов. Анализирует изображения, документы, диаграммы. Если нужна максимальная точность — она лучший выбор.",
    provider="OpenAI",
    context_length=400000,
    is_recommended=True,
),
ModelConfig(
    id="openai/gpt-5.1-chat",
    name="GPT-5.1 Chat",
    description="Упрощённый и более быстрый вариант GPT-5.1 с vision поддержкой. Подходит для общения, ведения диалогов, консультаций, поддержки пользователей, генерации текстов, анализа изображений. Для живого общения — лучший вариант.",
    provider="OpenAI",
    context_length=128000,
    is_recommended=False,
),
ModelConfig(
    id="openai/gpt-5.1-codex",
    name="GPT-5.1 Codex",
    description="Вариант, специально обученный для программирования с vision возможностями. Генерирует код, объясняет ошибки, пишет backend/frontend, создаёт архитектуру, оптимизирует сложные системы, анализирует скриншоты интерфейсов и диаграммы. Для разработки — топ-1.",
    provider="OpenAI",
    context_length=400000,
    is_recommended=False,
),
ModelConfig(
    id="openai/gpt-5.1-codex-mini",
    name="GPT-5.1 Codex Mini",
    description="Быстрая и облегчённая версия Codex с поддержкой изображений. Хороша для небольших правок кода, задач по скриптам, н8н, автоматизации, анализа UI скриншотов. Работает дешевле и быстрее.",
    provider="OpenAI",
    context_length=400000,
    is_recommended=False,
),
ModelConfig(
    id="anthropic/claude-3.7-sonnet",
    name="Claude 3.7 Sonnet",
    description="Лучшая модель для программирования, глубокого анализа, работы с документами и изображениями. Пишет чистейший код, отлично понимает логику, анализирует скриншоты и диаграммы, совершает меньше ошибок. Идеальна для разработки больших проектов.",
    provider="Anthropic",
    context_length=200000,
    is_recommended=False,
),
ModelConfig(
    id="anthropic/claude-opus-4.1",
    name="Claude Opus 4.1",
    description="Модель для задач, где важна точность и аккуратность, с полной vision поддержкой. Лучше анализирует документы и изображения, чем другие модели. Отлична для юр-текстов, медицинских описаний, сканов документов, длинных отчётов.",
    provider="Anthropic",
    context_length=200000,
    is_recommended=False,
),
ModelConfig(
    id="google/gemini-2.5-pro",
    name="Gemini 2.5 Pro",
    description="Сильная мультимодальная модель от Google. Отлично анализирует видео, фото, изображения, поддерживает все форматы изображений. Хороший выбор для разработки ИИ-продуктов и ассистентов с продвинутым визуальным восприятием.",
    provider="Google",
    context_length=1000000,
    is_recommended=False,
),
ModelConfig(
    id="google/gemini-2.5-flash",
    name="Gemini 2.5 Flash",
    description="Сверхбыстрая и дешёвая модель от Google с vision возможностями. Лучше всего подходит для рутинных задач: ответы, краткие тексты, генерация контента, быстрые подсказки, анализ изображений.",
    provider="Google",
    context_length=128000,
    is_recommended=False,
),
ModelConfig(
    id="qwen/qwen3-32b",
    name="Qwen 3 32B",
    description="Средний класс: дешёвая, быстрая, качественная модель с поддержкой изображений. Для проектов, где не требуется уровень GPT-5, но нужны vision возможности.",
    provider="Qwen",
    context_length=131072,
    is_recommended=False,
),

ModelConfig(
    id="qwen/qwen3-14b",
    name="Qwen 3 14B",
    description="Для простых задач с vision поддержкой: чат-боты, FAQ, генерация текстов, описания товаров, анализ изображений товаров. Оптимально для старта мультимодальных проектов.",
    provider="Qwen",
    context_length=40960,
    is_recommended=False,
),
ModelConfig(
    id="x-ai/grok-3",
    name="Grok 3",
    description="Весёлая и быстрая модель от xAI (Илон Маск) с vision возможностями. Хороша для поиска информации, анализа текстов и изображений, объяснений, быстрых ответов. Очень сильна в точности фактов.",
    provider="xAI",
    context_length=131072,
    is_recommended=False,
),
ModelConfig(
    id="x-ai/grok-4",
    name="Grok 4",
    description="Улучшенная версия Grok с поддержкой изображений. Больше рассуждений, выше точность, длинный контекст. Подходит для аналитики, бизнес-задач, анализа графиков и сложных диалогов.",
    provider="xAI",
    context_length=256000,
    is_recommended=False,
),
ModelConfig(
    id="perplexity/sonar",
    name="Sonar",
    description="Модель от Perplexity для поиска информации с vision поддержкой. Специализируется на кратком ответе + факты, анализе изображений. Лучший выбор, когда нужно быстрое точное резюме.",
    provider="Perplexity",
    context_length=120000,
    is_recommended=False,
),
ModelConfig(
    id="perplexity/sonar-reasoning",
    name="Sonar Reasoning",
    description="Усиленная версия Sonar с поддержкой изображений. Прекрасна для исследования тем, разборов, многошаговых ответов, анализа визуального контента. Если нужен 'умный мультимодальный Google' — выбирай её.",
    provider="Perplexity",
    context_length=200000,
    is_recommended=False,
),
ModelConfig(
    id="perplexity/sonar-pro",
    name="Sonar Pro",
    description="Профессиональный вариант Sonar с vision возможностями. Сильный поиск, глубокие ответы, цепочки рассуждений, анализ графиков и диаграмм. Полезна для анализа рынков, конкурентов, научных тем.",
    provider="Perplexity",
    context_length=200000,
    is_recommended=False,
),
ModelConfig(
    id="deepseek/deepseek-r1",
    name="DeepSeek-R1",
    description="Очень дешёвая и удивительно умная модель с vision поддержкой. Отлична для черновиков, статей, SEO, генерации идей, анализа изображений. Если нужно много мультимодального контента — лучший бюджетный вариант.",
    provider="DeepSeek",
    context_length=163840,
    is_recommended=False,
    supports_system_role=False,  # DeepSeek R1 не поддерживает system role
),
]


def get_model_config(model_id: str) -> Optional[ModelConfig]:
    """Get configuration for a specific model by ID."""
    for model in AVAILABLE_MODELS:
        if model.id == model_id:
            return model
    return None


def get_all_models() -> List[ModelConfig]:
    """Get all available models."""
    return AVAILABLE_MODELS


def is_model_available(model_id: str) -> bool:
    """Check if a model ID is in the available list."""
    return any(model.id == model_id for model in AVAILABLE_MODELS)


def get_vision_models() -> List[ModelConfig]:
    """Get all models that support vision capabilities."""
    return [model for model in AVAILABLE_MODELS if model.supports_vision]


def get_recommended_vision_model() -> Optional[ModelConfig]:
    """Get the recommended model for vision tasks."""
    # Return GPT-5.1 as the recommended vision model for highest accuracy
    return get_model_config("openai/gpt-5.1")


def validate_vision_request(images: List[dict], model_config: ModelConfig) -> dict:
    """
    Validate a vision request against model constraints.
    
    Args:
        images: List of image data dictionaries with 'size' and 'format' keys
        model_config: Configuration of the model to validate against
    
    Returns:
        Dictionary with 'valid' boolean and 'error' message if invalid
    """
    if not model_config.supports_vision:
        return {
            "valid": False,
            "error": f"Model {model_config.name} does not support vision capabilities"
        }
    
    # Check number of images
    if len(images) > model_config.max_images_per_request:
        return {
            "valid": False,
            "error": f"Too many images: {len(images)} (max: {model_config.max_images_per_request})"
        }
    
    total_size = 0
    for image in images:
        image_size = image.get('size', 0)
        image_format = image.get('format', '').lower()
        
        # Check individual image size
        if image_size > model_config.max_image_size:
            return {
                "valid": False,
                "error": f"Image too large: {image_size} bytes (max: {model_config.max_image_size})"
            }
        
        # Check image format
        if image_format not in model_config.vision_formats:
            return {
                "valid": False,
                "error": f"Unsupported image format: {image_format} (supported: {', '.join(model_config.vision_formats)})"
            }
        
        total_size += image_size
    
    # Check total vision content size
    if total_size > model_config.max_total_vision_size:
        return {
            "valid": False,
            "error": f"Total vision content too large: {total_size} bytes (max: {model_config.max_total_vision_size})"
        }
    
    return {"valid": True, "error": None}


class Mem0Config(BaseModel):
    """Configuration for Mem0 memory service."""
    vector_store: str = Field(default="chroma", description="Vector store to use (chroma, qdrant, etc.)")
    api_key: Optional[str] = Field(default=None, description="API key for Mem0 service if required")
    host: Optional[str] = Field(default=None, description="Host for vector store")
    port: Optional[int] = Field(default=None, description="Port for vector store")