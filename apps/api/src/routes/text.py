from __future__ import annotations

from typing import Any, List, Optional, AsyncIterator
from uuid import UUID

from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from apps.api.src.domain.models import Dialog, Message, User
from apps.api.src.routes.security import get_current_user
from apps.api.src.domain.providers.router import get_provider_by_modality
from apps.api.src.services.redis_lock import check_user_lock, RedisLockService

# Conditional import of memory service with graceful degradation
try:
    from apps.api.src.services.memory import get_memory_service
    MEMORY_SERVICE_AVAILABLE = True
except ImportError:
    get_memory_service = None
    MEMORY_SERVICE_AVAILABLE = False


class TextStartIn(BaseModel):
    user_id: UUID
    instruction: Optional[str] = Field(default=None, max_length=3000)


class TextStartOut(BaseModel):
    dialog_id: UUID


router = APIRouter(prefix="/api/text", tags=["text"])


@router.post("/start", response_model=TextStartOut)
async def start_text_dialog(payload: TextStartIn) -> TextStartOut:
    user = await User.filter(id=payload.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Создаем диалог с инструкцией (копируем из user.text_instruction если не указана явно)
    instruction = payload.instruction if payload.instruction and payload.instruction.strip() else user.text_instruction
    d = await Dialog.create(
        user_id=payload.user_id, 
        title="New dialog", 
        provider_hint="text",
        instruction=instruction
    )
    
    # Обновляем active_dialog_id в БД, чтобы фронтенд видел активный диалог
    user.active_dialog_id = d.id
    await user.save()
    
    return TextStartOut(dialog_id=d.id)


# ---- Spec additions ----
class TextModel(BaseModel):
    id: str
    name: str


TEXT_MODELS: List[TextModel] = [
    TextModel(id="openai/gpt-5", name="GPT-5"),
    TextModel(id="gpt-5", name="GPT-5 (Legacy)"),
    TextModel(id="gpt-5-mini", name="GPT-5 Mini"),
    TextModel(id="gpt-5-nano", name="GPT-5 Nano"),
    TextModel(id="o4-mini", name="o4 Mini"),
    TextModel(id="gpt-4.1", name="GPT-4.1"),
    TextModel(id="gpt-4.1-mini", name="GPT-4.1 Mini"),
    TextModel(id="gpt-4o", name="GPT-4o"),
    TextModel(id="gpt-4o-mini", name="GPT-4o Mini"),
    TextModel(id="openrouter:google/gemini-2.5-pro", name="Gemini 2.5 Pro"),
    TextModel(id="openrouter:google/gemini-2.5-flash-preview-09-2025", name="Gemini 2.5 Flash"),
    TextModel(id="gemini-2.0-flash", name="Gemini 2.0 Flash"),
    TextModel(id="claude-opus-4-1", name="Claude Opus 4.1"),
    TextModel(id="claude-opus-4-20250514", name="Claude Opus 4"),
    TextModel(id="claude-sonnet-4", name="Claude Sonnet 4"),
    TextModel(id="claude-3-5-sonnet-latest", name="Claude 3.5 Sonnet"),
    TextModel(id="claude-3-haiku-20240307", name="Claude 3 Haiku"),
]


@router.get("/models")
async def list_text_models() -> dict:
    return {"models": [m.model_dump() for m in TEXT_MODELS]}


class TextPreferencesIn(BaseModel):
    modelId: str
    userInstructions: Optional[str] = None
    dialogId: Optional[str] = None  # ID текущего диалога (если есть)


@router.post("/preferences")
async def save_text_preferences(payload: TextPreferencesIn, current_user: User = Depends(get_current_user)) -> dict:
    if not any(m.id == payload.modelId for m in TEXT_MODELS):
        raise HTTPException(status_code=400, detail="Unknown modelId")
    if payload.userInstructions and len(payload.userInstructions) > 3000:
        raise HTTPException(status_code=400, detail="userInstructions too long")
    
    # DEBUG
    print("\n" + "="*80)
    print("🔍 DEBUG: Сохранение preferences")
    print(f"   User ID: {current_user.id}")
    print(f"   Model ID: {payload.modelId}")
    print(f"   Instructions: {payload.userInstructions[:100] if payload.userInstructions else 'None'}...")
    print(f"   Dialog ID: {payload.dialogId or 'None'}")
    
    # Сохраняем модель
    current_user.preferred_text_model_id = payload.modelId
    
    # Сохраняем инструкцию как последнюю использованную (для новых диалогов)
    current_user.text_instruction = payload.userInstructions or None
    await current_user.save()
    print(f"   ✅ Сохранено в User.text_instruction")
    
    # Если указан dialogId - сохраняем инструкцию в этот диалог
    if payload.dialogId:
        try:
            from uuid import UUID
            dialog_uuid = UUID(payload.dialogId)
            dialog = await Dialog.filter(id=dialog_uuid, user_id=current_user.id).first()
            if dialog:
                dialog.instruction = payload.userInstructions or None
                await dialog.save()
                print(f"   ✅ Сохранено в Dialog.instruction (dialog_id={dialog_uuid})")
            else:
                print(f"   ⚠️  Диалог не найден (dialog_id={dialog_uuid})")
        except ValueError as e:
            print(f"   ❌ Неверный UUID: {e}")
    else:
        print(f"   ℹ️  Dialog ID не передан, сохранено только в User")
    
    print("="*80 + "\n")
    
    return {"ok": True}


class TextPreferencesOut(BaseModel):
    modelId: Optional[str] = None
    userInstructions: Optional[str] = None


@router.get("/preferences", response_model=TextPreferencesOut)
async def get_text_preferences(
    dialogId: Optional[str] = None,
    current_user: User = Depends(get_current_user)
) -> TextPreferencesOut:
    """
    Получает настройки для текстовых моделей.
    
    Если dialogId указан - возвращает инструкцию из этого диалога,
    иначе возвращает последнюю сохраненную инструкцию пользователя.
    """
    # DEBUG
    print("\n" + "="*80)
    print("🔍 DEBUG: Получение preferences")
    print(f"   User ID: {current_user.id}")
    print(f"   Dialog ID param: {dialogId or 'None'}")
    
    user_instructions = current_user.text_instruction
    print(f"   User.text_instruction: {user_instructions[:100] if user_instructions else 'None'}...")
    
    # Если указан dialogId - берем инструкцию из диалога
    if dialogId:
        try:
            from uuid import UUID
            dialog_uuid = UUID(dialogId)
            dialog = await Dialog.filter(id=dialog_uuid, user_id=current_user.id).first()
            if dialog:
                user_instructions = dialog.instruction
                print(f"   Dialog.instruction: {user_instructions[:100] if user_instructions else 'None'}...")
            else:
                print(f"   ⚠️  Диалог не найден")
        except ValueError as e:
            print(f"   ❌ Неверный UUID: {e}")
    
    print(f"   ✅ Возвращаем: modelId={current_user.preferred_text_model_id}, instructions={user_instructions[:50] if user_instructions else 'None'}...")
    print("="*80 + "\n")
    
    return TextPreferencesOut(
        modelId=current_user.preferred_text_model_id,
        userInstructions=user_instructions or None,
    )


class ModelSettingsIn(BaseModel):
    model_config = {"protected_namespaces": ()}
    
    model_id: str
    settings: dict[str, Any]


@router.post("/model-settings")
async def save_model_settings(payload: ModelSettingsIn, current_user: User = Depends(get_current_user)) -> dict:
    """Сохраняет настройки для конкретной модели пользователя."""
    print(f"\n💾 === DEBUG: SAVING MODEL SETTINGS ===")
    print(f"👤 User ID: {current_user.id}")
    print(f"🤖 Model ID: {payload.model_id}")
    print(f"⚙️  Settings: {payload.settings}")
    print(f"🔍 Request received from frontend!")
    
    # Сохраняем настройки в JSON поле
    if not hasattr(current_user, 'model_settings') or current_user.model_settings is None:
        current_user.model_settings = {}
    
    current_user.model_settings[payload.model_id] = payload.settings
    await current_user.save()
    
    print(f"✅ Settings saved for model {payload.model_id}")
    print("💾 === END DEBUG SAVING ===\n")
    
    return {"ok": True}


@router.get("/model-settings/{model_id}")
async def get_model_settings(model_id: str, current_user: User = Depends(get_current_user)) -> dict:
    """Получает настройки для конкретной модели пользователя."""
    print(f"\n🔍 === DEBUG: LOADING MODEL SETTINGS ===")
    print(f"👤 User ID: {current_user.id}")
    print(f"🤖 Model ID: {model_id}")
    
    if hasattr(current_user, 'model_settings') and current_user.model_settings:
        settings = current_user.model_settings.get(model_id, {})
        print(f"⚙️  Found settings: {settings}")
    else:
        settings = {}
        print("⚙️  No settings found - using defaults")
    
    print("🔍 === END DEBUG LOADING ===\n")
    
    return {"settings": settings}


class GenerateIn(BaseModel):
    prompt: str = Field(min_length=1)
    maxTokens: Optional[int] = None


@router.post("/generate")
async def generate_text(
    payload: GenerateIn, 
    current_user: User = Depends(get_current_user),
    lock_service: RedisLockService = Depends(check_user_lock)
) -> dict:
    print("\n🚀 === DEBUG: TEXT GENERATION START ===")
    print(f"🔤 API Route - Text generation request")
    print(f"👤 User ID: {current_user.id}")
    print(f"📝 Prompt length: {len(payload.prompt)} chars")
    print(f"🎯 Max tokens: {payload.maxTokens}")
    
    try:
        # Получаем настройки модели пользователя
        model_id = current_user.preferred_text_model_id or "openai/gpt-4o"
        print(f"🤖 User's preferred model: {model_id}")
        
        # Загружаем настройки модели из базы данных
        model_settings = {}
        if hasattr(current_user, 'model_settings') and current_user.model_settings:
            print(f"📦 Full DB model_settings object: {current_user.model_settings}")
            print(f"🔑 Available model IDs in DB: {list(current_user.model_settings.keys())}")
            model_settings = current_user.model_settings.get(model_id, {})
            print(f"⚙️  Loaded model settings from DB for '{model_id}': {model_settings}")
            if 'systemPrompt' in model_settings:
                print(f"   ✅ systemPrompt found: \"{model_settings['systemPrompt'][:100]}...\"")
            else:
                print(f"   ❌ systemPrompt NOT found in settings")
        else:
            print("⚙️  No model settings found - using defaults")
        
        # Retrieve user memory for context (with graceful degradation)
        memory_context = ""
        user_memories = []
        if current_user.ai_memory and MEMORY_SERVICE_AVAILABLE and get_memory_service is not None:
            try:
                memory_service = get_memory_service()
                user_memories = await memory_service.get_memory(str(current_user.id), query=payload.prompt, limit=5)
                
                if user_memories:
                    memory_items = []
                    for mem in user_memories:
                        if isinstance(mem, dict) and 'content' in mem:
                            memory_items.append(mem['content'])
                        elif isinstance(mem, str):
                            memory_items.append(mem)

                    if memory_items:
                        memory_context = "\n".join(f"- {item}" for item in memory_items)
                        memory_context = f"\n\nUser's previous context:\n{memory_context}\n"
                
                print(f"🧠 Memory ENABLED: context loaded {len(user_memories)} items")
            except Exception as e:
                print(f"⚠️ Memory service error, continuing without memory: {e}")
                memory_context = ""
                user_memories = []
        elif not current_user.ai_memory:
            print("🚫 Memory DISABLED by user - skipping memory context")
        else:
            print("⚠️ Memory service not available (mem0 not installed), continuing without memory")

        # Build enhanced system prompt with memory
        enhanced_settings = model_settings.copy()
        if 'systemPrompt' in model_settings and model_settings['systemPrompt']:
            system_prompt = model_settings['systemPrompt']
            # Add personality and memory context if available
            if memory_context:
                system_prompt += "\n\nYou are an AI assistant with memory capabilities."
                system_prompt += memory_context
            enhanced_settings['systemPrompt'] = system_prompt

        provider = get_provider_by_modality("text", model_id=model_id, model_settings=enhanced_settings)
        print(f"🏭 Provider created: {type(provider).__name__}")

        text = await provider.generate(prompt=payload.prompt, max_tokens=payload.maxTokens)
        print(f"✅ Generated text length: {len(text)} chars")

        # Save conversation context to memory - only if enabled
        if current_user.ai_memory and MEMORY_SERVICE_AVAILABLE and get_memory_service is not None:
            conversation_context = f"User asked: {payload.prompt[:200]}... AI responded: {text[:200]}..."
            try:
                memory_service = get_memory_service()
                await memory_service.add_memory(
                    str(current_user.id),
                    conversation_context,
                    metadata={"type": "conversation", "timestamp": "now"}
                )
                print("💾 Memory ENABLED: Conversation context saved to memory")
            except Exception as e:
                print(f"⚠️ Memory service error for saving, continuing: {e}")
        elif not current_user.ai_memory:
            print("🚫 Memory DISABLED by user - skipping memory save")
        else:
            print("⚠️ Memory service not available for saving (mem0 not installed)")

        print(" === END DEBUG TEXT GENERATION ===\n")
        
        return {"text": text}
    finally:
        # Снимаем блокировку
        await lock_service.release_lock(str(current_user.id))


async def _sse(provider, prompt: str, max_tokens: Optional[int], lock_service: RedisLockService, user_id: str) -> AsyncIterator[bytes]:
    try:
        async for chunk in provider.stream(prompt=prompt, max_tokens=max_tokens):
            yield f"data: {chunk}\n\n".encode("utf-8")
        yield b"event: done\n\n"
    finally:
        # Снимаем блокировку после завершения стриминга
        await lock_service.release_lock(user_id)


@router.post("/generate-stream")
async def generate_text_stream(
    payload: GenerateIn, 
    current_user: User = Depends(get_current_user),
    lock_service: RedisLockService = Depends(check_user_lock)
) -> StreamingResponse:
    print("\n🌊 === DEBUG: TEXT STREAMING START ===")
    print(f"🔤 API Route - Text streaming request")
    print(f"👤 User ID: {current_user.id}")
    print(f"📝 Prompt length: {len(payload.prompt)} chars")
    print(f"🎯 Max tokens: {payload.maxTokens}")
    
    # Получаем настройки модели пользователя
    model_id = current_user.preferred_text_model_id or "openai/gpt-4o"
    print(f"🤖 User's preferred model: {model_id}")
    
    # Загружаем настройки модели из базы данных
    model_settings = {}
    if hasattr(current_user, 'model_settings') and current_user.model_settings:
        print(f"📦 Full DB model_settings object: {current_user.model_settings}")
        print(f"🔑 Available model IDs in DB: {list(current_user.model_settings.keys())}")
        model_settings = current_user.model_settings.get(model_id, {})
        print(f"⚙️  Loaded model settings from DB for '{model_id}': {model_settings}")
        if 'systemPrompt' in model_settings:
            print(f"   ✅ systemPrompt found: \"{model_settings['systemPrompt'][:100]}...\"")
        else:
            print(f"   ❌ systemPrompt NOT found in settings")
    else:
        print("⚙️  No model settings found - using defaults")
    
    provider = get_provider_by_modality("text", model_id=model_id, model_settings=model_settings)
    print(f"🏭 Provider created: {type(provider).__name__}")
    print("🌊 === END DEBUG STREAMING START ===\n")
    
    return StreamingResponse(
        _sse(provider, prompt=payload.prompt, max_tokens=payload.maxTokens, lock_service=lock_service, user_id=str(current_user.id)), 
        media_type="text/event-stream"
    )
