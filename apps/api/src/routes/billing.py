from __future__ import annotations

from typing import Dict
from uuid import UUID

from fastapi import APIRouter

from apps.api.src.services.usage import get_usage_summary


router = APIRouter(prefix="/api/billing", tags=["billing"])


@router.get("/summary/{user_id}")
async def billing_summary(user_id: UUID) -> Dict[str, int]:
    return await get_usage_summary(user_id)


