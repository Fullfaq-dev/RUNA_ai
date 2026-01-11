from __future__ import annotations

import time
from typing import List, Optional, Dict, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Depends, Response
from pydantic import BaseModel, Field

from apps.api.src.domain.models import User
from apps.api.src.routes.security import get_current_user
from apps.api.src.services.memory import get_memory_service
import logging

logger = logging.getLogger(__name__)


class MemoryItem(BaseModel):
    id: str
    content: str
    metadata: Optional[Dict[str, Any]] = None
    created_at: Optional[str] = None


class AddMemoryRequest(BaseModel):
    content: str = Field(..., description="Memory content to store")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")


class MemoryResponse(BaseModel):
    success: bool
    memory_id: Optional[str] = None
    message: str


router = APIRouter(prefix="/api/memory", tags=["memory"])


@router.get("", response_model=List[MemoryItem])
async def get_memory(
    response: Response,
    query: Optional[str] = None,
    page: int = 1,
    page_size: int = 10,
    current_user: User = Depends(get_current_user)
) -> List[MemoryItem]:
    """Get user's memories. If query is provided, search for relevant memories."""
    start_time = time.time()
    logger.info(f"🕐 Memory GET request started: user_id={current_user.id}, query={query}, page={page}, page_size={page_size}")
    
    # Add anti-cache headers
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    
    try:
        # Track service initialization time
        service_start = time.time()
        memory_service = get_memory_service()
        service_time = time.time() - service_start
        logger.info(f"⚡ Memory service initialization took: {service_time:.3f}s")
        logger.debug(f"Memory service available: {memory_service.available}")
        
        # Track memory retrieval time
        retrieval_start = time.time()
        memories = await memory_service.get_memory(str(current_user.id), query=query, page=page, page_size=page_size)
        retrieval_time = time.time() - retrieval_start
        logger.info(f"⚡ Memory retrieval took: {retrieval_time:.3f}s, got {len(memories)} memories")

        # Convert to response format
        result = []
        logger.info(f"🔍 ДИАГНОСТИКА: Исходные данные от mem0: {type(memories)} - {len(memories) if hasattr(memories, '__len__') else 'unknown'}")
        logger.info(f"🔍 ДИАГНОСТИКА: Структура данных: {memories if len(str(memories)) < 500 else str(memories)[:500] + '...'}")
        
        for i, mem in enumerate(memories):
            logger.info(f"🔍 ДИАГНОСТИКА: Элемент {i}: тип={type(mem)}, содержимое={mem}")
            
            if isinstance(mem, dict):
                logger.info(f"🔍 ДИАГНОСТИКА: Dict поля: {list(mem.keys())}")
                memory_item = MemoryItem(
                    id=mem.get("id", ""),
                    content=mem.get("memory", mem.get("content", "")),  # mem0 uses 'memory' field
                    metadata=mem.get("metadata", {}),
                    created_at=mem.get("created_at")
                )
                logger.info(f"🔍 ДИАГНОСТИКА: Создан MemoryItem: id={memory_item.id}, content_len={len(memory_item.content)}, created_at={memory_item.created_at}")
                result.append(memory_item)
            else:
                # Handle string content
                logger.info(f"🔍 ДИАГНОСТИКА: Обрабатываю как строку: {mem}")
                memory_item = MemoryItem(
                    id=str(hash(mem)) if mem else "",
                    content=str(mem) if mem else "",
                    metadata={}
                )
                logger.info(f"🔍 ДИАГНОСТИКА: Создан MemoryItem из строки: id={memory_item.id}, content={memory_item.content}")
                result.append(memory_item)

        logger.info(f"🔍 ДИАГНОСТИКА: Финальный результат: {len(result)} элементов")
        for i, item in enumerate(result):
            logger.info(f"🔍 ДИАГНОСТИКА: Результат {i}: {item.dict()}")
        
        total_time = time.time() - start_time
        logger.info(f"🕐 Memory GET request completed in {total_time:.3f}s, returning {len(result)} memories")
        logger.debug(f"Returning {len(result)} formatted memories")
        return result

    except Exception as e:
        total_time = time.time() - start_time
        logger.error(f"❌ Memory GET request failed after {total_time:.3f}s for user {current_user.id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to retrieve memory: {str(e)}")


@router.post("", response_model=MemoryResponse)
async def add_memory(
    request: AddMemoryRequest,
    current_user: User = Depends(get_current_user)
) -> MemoryResponse:
    """Add new memory for user."""
    start_time = time.time()
    logger.info(f"🕐 Memory POST request started: user_id={current_user.id}, content_length={len(request.content)}")
    
    try:
        # Track service initialization time
        service_start = time.time()
        memory_service = get_memory_service()
        service_time = time.time() - service_start
        logger.info(f"⚡ Memory service initialization took: {service_time:.3f}s")
        logger.debug(f"Memory service available: {memory_service.available}")
        
        # Track memory addition time
        add_start = time.time()
        memory_id = await memory_service.add_memory(
            str(current_user.id),
            request.content,
            request.metadata
        )
        add_time = time.time() - add_start
        total_time = time.time() - start_time
        
        logger.info(f"⚡ Memory addition took: {add_time:.3f}s, total request: {total_time:.3f}s")
        logger.info(f"🕐 Added memory {memory_id} for user {current_user.id}")

        return MemoryResponse(
            success=True,
            memory_id=memory_id,
            message="Memory added successfully"
        )

    except Exception as e:
        total_time = time.time() - start_time
        logger.error(f"❌ Memory POST request failed after {total_time:.3f}s for user {current_user.id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to add memory: {str(e)}")


@router.delete("/{memory_id}/", response_model=MemoryResponse)
@router.delete("/{memory_id}", response_model=MemoryResponse)
async def delete_memory(
    memory_id: str,
    current_user: User = Depends(get_current_user)
) -> MemoryResponse:
    """Delete specific memory by ID."""
    start_time = time.time()
    logger.info(f"🕐 Memory DELETE request started: user_id={current_user.id}, memory_id={memory_id}")
    
    try:
        # Track service initialization time
        service_start = time.time()
        memory_service = get_memory_service()
        service_time = time.time() - service_start
        logger.info(f"⚡ Memory service initialization took: {service_time:.3f}s")
        logger.debug(f"Memory service available: {memory_service.available}")
        
        # Track memory deletion time
        delete_start = time.time()
        success = await memory_service.delete_memory(str(current_user.id), memory_id)
        delete_time = time.time() - delete_start
        total_time = time.time() - start_time
        
        logger.info(f"⚡ Memory deletion took: {delete_time:.3f}s, total request: {total_time:.3f}s")
        logger.info(f"🕐 Delete memory result for user {current_user.id}, memory {memory_id}: {success}")

        if not success:
            raise HTTPException(status_code=404, detail="Memory not found or could not be deleted")

        return MemoryResponse(
            success=True,
            message="Memory deleted successfully"
        )

    except HTTPException:
        raise
    except Exception as e:
        total_time = time.time() - start_time
        logger.error(f"❌ Memory DELETE request failed after {total_time:.3f}s for user {current_user.id}, memory {memory_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to delete memory: {str(e)}")