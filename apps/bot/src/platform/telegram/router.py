from __future__ import annotations

from aiogram import Router

from .handlers_navigation import router as navigation_router
from .handlers_start import router as start_router
from .handlers_menu import router as menu_router
from .handlers_attachments import router as attachments_router
from .handlers_text import router as text_router
from .handlers_flux import router as flux_router
from .handlers_video import router as video_router


def build_router() -> Router:
    router = Router()
    # Navigation router FIRST - handles commands and main menu buttons from any state
    router.include_router(navigation_router)
    router.include_router(start_router)
    # TEXT_ROUTER MUST BE FIRST - contains media_group_id handlers with highest priority
    router.include_router(text_router)
    # Attachments router handles single attachments after text router processes groups
    router.include_router(attachments_router)
    router.include_router(flux_router)
    router.include_router(video_router)
    router.include_router(menu_router)
    return router
