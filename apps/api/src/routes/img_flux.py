from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from apps.api.src.domain.models import ImgFluxPrefs, User
from apps.api.src.routes.security import get_current_user


router = APIRouter(prefix="/api/img/flux", tags=["img_flux"])


class FluxModel(BaseModel):
    id: str
    name: str
    priceTokens: int


class FluxModelsOut(BaseModel):
    models: List[FluxModel]


class FluxPreferencesIn(BaseModel):
    modelId: str
    aspect: str
    # Параметры только для flux-schnell
    parallel: Optional[int] = Field(default=1, ge=1, le=3)
    seedRandom: Optional[bool] = True
    seed: Optional[int] = Field(default=None, ge=0, le=2147483647)
    cfg: Optional[float] = Field(default=3.5, ge=1.0, le=4.0)
    steps: Optional[int] = Field(default=28, ge=10, le=28)
    refStrength: Optional[int] = Field(default=50, ge=10, le=100)
    # Параметр только для flux-1.1-pro-ultra
    rawMode: Optional[bool] = Field(default=False)


MODELS: List[FluxModel] = [
    FluxModel(id="flux-schnell", name="FLUX.1 Schnell", priceTokens=0),
    FluxModel(id="flux-pro", name="FLUX.1 PRO", priceTokens=0),
    FluxModel(id="flux-1.1-pro", name="FLUX.1.1 PRO", priceTokens=0),
    FluxModel(id="flux-1.1-pro-ultra", name="FLUX.1.1 PRO Ultra", priceTokens=0),
    FluxModel(id="flux-kontext-pro", name="FLUX Kontext Pro", priceTokens=0),
    FluxModel(id="flux-kontext-max", name="FLUX Kontext Max", priceTokens=0),
    FluxModel(id="flux-kontext-multi", name="FLUX Kontext Multi", priceTokens=0),
]

ASPECTS = ["1:1", "16:9", "9:16", "3:2", "2:3", "4:5", "5:4", "3:4", "4:3"]



@router.get("/models", response_model=FluxModelsOut)
async def get_models() -> FluxModelsOut:
    return FluxModelsOut(models=MODELS)


@router.post("/preferences")
async def save_preferences(payload: FluxPreferencesIn, current_user: User = Depends(get_current_user)) -> dict:
    if not any(m.id == payload.modelId for m in MODELS):
        raise HTTPException(status_code=400, detail="Unknown modelId")
    if payload.aspect not in ASPECTS:
        raise HTTPException(status_code=400, detail="Invalid aspect")
    if not payload.seedRandom and payload.seed is None:
        raise HTTPException(status_code=400, detail="seed is required when seedRandom=false")
    # Upsert per-user prefs
    prefs = await ImgFluxPrefs.filter(user_id=current_user.id).first()
    if prefs is None:
        prefs = await ImgFluxPrefs.create(
            user_id=current_user.id,
            model_id=payload.modelId,
            parallel=payload.parallel if payload.parallel is not None else 1,
            seed_random=payload.seedRandom if payload.seedRandom is not None else True,
            seed=payload.seed,
            aspect=payload.aspect,
            cfg=payload.cfg if payload.cfg is not None else 3.5,
            steps=payload.steps if payload.steps is not None else 28,
            ref_strength=payload.refStrength if payload.refStrength is not None else 50,
            raw_mode=payload.rawMode if payload.rawMode is not None else False,
        )
    else:
        prefs.model_id = payload.modelId
        prefs.parallel = payload.parallel if payload.parallel is not None else prefs.parallel
        prefs.seed_random = payload.seedRandom if payload.seedRandom is not None else prefs.seed_random
        prefs.seed = payload.seed
        prefs.aspect = payload.aspect
        prefs.cfg = payload.cfg if payload.cfg is not None else prefs.cfg
        prefs.steps = payload.steps if payload.steps is not None else prefs.steps
        prefs.ref_strength = payload.refStrength if payload.refStrength is not None else prefs.ref_strength
        prefs.raw_mode = payload.rawMode if payload.rawMode is not None else prefs.raw_mode
        await prefs.save()
    return {"ok": True}


@router.get("/preferences")
async def get_preferences(current_user: User = Depends(get_current_user)) -> dict:
    prefs = await ImgFluxPrefs.filter(user_id=current_user.id).first()
    if prefs is not None:
        return {
            "modelId": prefs.model_id,
            "parallel": prefs.parallel,
            "seedRandom": prefs.seed_random,
            "seed": prefs.seed,
            "aspect": prefs.aspect,
            "cfg": prefs.cfg,
            "steps": prefs.steps,
            "refStrength": prefs.ref_strength,
            "rawMode": prefs.raw_mode,
        }
    default_model = MODELS[0].id if MODELS else "flux-schnell"
    return {
        "modelId": default_model,
        "parallel": 1,
        "seedRandom": True,
        "seed": None,
        "aspect": ASPECTS[0],
        "cfg": 3.5,
        "steps": 28,
        "refStrength": 50,
        "rawMode": False,
    }
