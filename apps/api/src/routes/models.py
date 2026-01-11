from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List

from apps.api.src.routes.security import get_current_user
from apps.api.src.domain.models import User
from apps.api.src.config.models import AVAILABLE_MODELS, get_model_config, is_model_available

router = APIRouter(tags=["models"])


class ModelInfo(BaseModel):
    id: str
    name: str
    description: str
    provider: str
    context_length: int
    is_recommended: bool


class ModelsListResponse(BaseModel):
    model_config = {"protected_namespaces": ()}
    
    models: List[ModelInfo]
    current_model_id: str


class SetModelRequest(BaseModel):
    model_config = {"protected_namespaces": ()}
    
    model_id: str


class SetModelResponse(BaseModel):
    model_config = {"protected_namespaces": ()}
    
    success: bool
    model_id: str


@router.get("/api/models", response_model=ModelsListResponse)
@router.get("/api/models/", response_model=ModelsListResponse)
async def get_models_list(current_user: User = Depends(get_current_user)):
    """Get list of available AI models from curated list"""
    try:
        # Convert model configs to response format
        models = [
            ModelInfo(
                id=model.id,
                name=model.name,
                description=model.description,
                provider=model.provider,
                context_length=model.context_length,
                is_recommended=model.is_recommended,
            )
            for model in AVAILABLE_MODELS
        ]

        # Get current user's preferred model
        preferred_model_id = current_user.preferred_text_model_id
        
        # Validate preferred model exists in available models
        if preferred_model_id and is_model_available(preferred_model_id):
            current_model_id = preferred_model_id
        else:
            # Use first recommended model or first available
            recommended = [m for m in AVAILABLE_MODELS if m.is_recommended]
            if recommended:
                current_model_id = recommended[0].id
            else:
                current_model_id = AVAILABLE_MODELS[0].id if AVAILABLE_MODELS else "openai/gpt-4o"
            
            # Update user's preferred model if it was invalid
            if preferred_model_id != current_model_id:
                current_user.preferred_text_model_id = current_model_id
                await current_user.save()

        return ModelsListResponse(
            models=models,
            current_model_id=current_model_id,
        )

    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Internal server error: {str(e)}"
        )


@router.post("/api/models/set-model", response_model=SetModelResponse)
async def set_preferred_model(
    request: SetModelRequest, current_user: User = Depends(get_current_user)
):
    """Set user's preferred text model"""
    try:
        # Validate model exists in available list
        if not is_model_available(request.model_id):
            raise HTTPException(
                status_code=400,
                detail=f"Model {request.model_id} is not available. Please choose from the available models list.",
            )
        
        # Update user's preferred model
        current_user.preferred_text_model_id = request.model_id
        await current_user.save()

        return SetModelResponse(success=True, model_id=request.model_id)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to update model: {str(e)}"
        )