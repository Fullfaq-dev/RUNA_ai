from __future__ import annotations

from typing import Dict, List, Optional
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field, field_validator


from apps.api.src.domain.models import ImgMjPrefs, User
from apps.api.src.routes.security import get_current_user

router = APIRouter(prefix="/api/img/mj", tags=["img_mj"])


class MJOptionsOut(BaseModel):
    versions: List[str]
    styles: List[str]
    qualities: List[str]
    ratios: List[str]
    defaultVersion: str
    defaultStyle: str
    defaultQuality: str
    defaultRatio: str
    stylesByVersion: Dict[str, List[str]]


class MJPreviewIn(BaseModel):
    prompt: str = Field(min_length=0, default="")
    negative: Optional[str] = None
    version: str
    style: str
    quality: str
    ratio: str
    chaos: int = Field(ge=0, le=100, default=0)
    stylize: int = Field(ge=0, le=1000, default=100)
    weird: int = Field(ge=0, le=3000, default=0)
    exp: int = Field(ge=1, le=100, default=1)
    sref: Optional[str] = None
    sw: int = Field(ge=0, le=1000, default=0)
    oref: Optional[str] = None  # comma-separated urls
    ow: int = Field(ge=0, le=1000, default=0)
    tile: bool = False

    @field_validator("sref")
    @classmethod
    def _validate_sref(cls, v: Optional[str]) -> Optional[str]:
        # Relaxed validation: accept plain text, just trim spaces
        if not v:
            return v
        return v.strip()

    @field_validator("oref")
    @classmethod
    def _validate_oref(cls, v: Optional[str]) -> Optional[str]:
        # Relaxed validation: free-form comma-separated text, just normalize
        if not v:
            return v
        items = [x.strip() for x in v.split(",") if x.strip()]
        if len(items) == 0:
            return None
        # Keep a reasonable limit to prevent abuse, but do not enforce URL format
        if len(items) > 20:
            items = items[:20]
        return ",".join(items)


class MJPreviewOut(BaseModel):
    prompt: str


VERSIONS = [
    "1", "2", "3", "4", "5", "5.1", "5.2", "6", "6.1", "7",
    "niji 5", "niji 6",
]
STYLES = ["-", "raw", "cute", "expressive", "original", "scenic"]
QUALITIES = ["2", "1", "0.5"]
RATIOS = ["1:2", "9:16", "2:3", "3:4", "4:5", "1:1", "5:4", "4:3", "3:2", "16:9", "2:1"]

DEFAULT_VERSION = "7"
DEFAULT_STYLE = "-"
DEFAULT_QUALITY = "1"
DEFAULT_RATIO = "4:5"

# Per-version style availability
_BASIC_STYLES = ["-", "raw"]
_NIJI_STYLES = ["-", "raw", "cute", "expressive", "original", "scenic"]
STYLES_BY_VERSION: Dict[str, List[str]] = {}
for v in ["1", "2", "3", "4", "5", "5.1", "5.2", "6", "6.1", "7"]:
    STYLES_BY_VERSION[v] = _BASIC_STYLES
STYLES_BY_VERSION["niji 5"] = _NIJI_STYLES
STYLES_BY_VERSION["niji 6"] = _NIJI_STYLES


@router.get("/options", response_model=MJOptionsOut)
async def get_options() -> MJOptionsOut:
    return MJOptionsOut(
        versions=VERSIONS,
        styles=STYLES,
        qualities=QUALITIES,
        ratios=RATIOS,
        defaultVersion=DEFAULT_VERSION,
        defaultStyle=DEFAULT_STYLE,
        defaultQuality=DEFAULT_QUALITY,
        defaultRatio=DEFAULT_RATIO,
        stylesByVersion=STYLES_BY_VERSION,
    )


@router.post("/prompt/preview", response_model=MJPreviewOut)
async def build_preview(payload: MJPreviewIn, current_user: User = Depends(get_current_user)) -> MJPreviewOut:
    # базовая строка
    parts: List[str] = [payload.prompt.strip()]
    if payload.negative:
        parts.append(f"--no {payload.negative.strip()}")
    # выборы
    if payload.version:
        v = payload.version.strip()
        if v.startswith("niji"):
            # expected format: "niji X"
            num = v.split(" ", 1)[1] if " " in v else ""
            if num:
                parts.append(f"--niji {num}")
        else:
            parts.append(f"--v {v}")
    if payload.style:
        if payload.style != "-":
            parts.append(f"--style {payload.style}")
    if payload.quality:
        parts.append(f"--quality {payload.quality}")
    if payload.ratio:
        parts.append(f"--ar {payload.ratio}")
    # ranges
    if payload.chaos:
        parts.append(f"--chaos {payload.chaos}")
    if payload.stylize:
        parts.append(f"--stylize {payload.stylize}")
    if payload.weird:
        parts.append(f"--weird {payload.weird}")
    if payload.exp:
        parts.append(f"--exp {payload.exp}")
    # refs
    if payload.sref:
        parts.append(f"--sref {payload.sref}")
        if payload.sw:
            parts.append(f"--sw {payload.sw}")
    if payload.oref:
        parts.append(f"--oref {payload.oref}")
        if payload.ow:
            parts.append(f"--ow {payload.ow}")
    if payload.tile:
        parts.append("--tile")

    # Save preferences for current user
    prefs = await ImgMjPrefs.filter(user_id=current_user.id).first()
    if prefs is None:
        prefs = await ImgMjPrefs.create(
            user_id=current_user.id,
            version=payload.version,
            style=payload.style,
            quality=payload.quality,
            ratio=payload.ratio,
            chaos=payload.chaos,
            stylize=payload.stylize,
            weird=payload.weird,
            exp=payload.exp,
            sref=payload.sref or None,
            sw=payload.sw,
            oref=payload.oref or None,
            ow=payload.ow,
            tile=payload.tile,
            negative=(payload.negative or None),
            prompt=payload.prompt.strip() or None,
        )
    else:
        prefs.version = payload.version
        prefs.style = payload.style
        prefs.quality = payload.quality
        prefs.ratio = payload.ratio
        prefs.chaos = payload.chaos
        prefs.stylize = payload.stylize
        prefs.weird = payload.weird
        prefs.exp = payload.exp
        prefs.sref = payload.sref or None
        prefs.sw = payload.sw
        prefs.oref = payload.oref or None
        prefs.ow = payload.ow
        prefs.tile = payload.tile
        prefs.prompt = payload.prompt.strip() or None
        prefs.negative = payload.negative or None
        await prefs.save()

    return MJPreviewOut(prompt=" ".join(parts))


class MjPrefsOut(BaseModel):
    version: str
    style: str
    quality: str
    ratio: str
    chaos: int
    stylize: int
    weird: int
    exp: int
    sref: str | None
    sw: int
    oref: str | None
    ow: int
    tile: bool
    prompt: str | None
    negative: str | None


@router.get("/prefs", response_model=MjPrefsOut)
async def get_prefs(current_user: User = Depends(get_current_user)) -> MjPrefsOut:
    p = await ImgMjPrefs.filter(user_id=current_user.id).first()
    if not p:
        return MjPrefsOut(
            version=DEFAULT_VERSION,
            style=DEFAULT_STYLE,
            quality=DEFAULT_QUALITY,
            ratio=DEFAULT_RATIO,
            chaos=0,
            stylize=100,
            weird=0,
            exp=1,
            sref=None,
            sw=0,
            oref=None,
            ow=0,
            tile=False,
            prompt=None,
            negative=None,
        )
    return MjPrefsOut(
        version=p.version,
        style=p.style,
        quality=p.quality,
        ratio=p.ratio,
        chaos=p.chaos,
        stylize=p.stylize,
        weird=p.weird,
        exp=p.exp,
        sref=p.sref,
        sw=p.sw,
        oref=p.oref,
        ow=p.ow,
        tile=p.tile,
        prompt=p.prompt,
        negative=p.negative,
    )


