from __future__ import annotations

from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from uuid import UUID


class UTMData(BaseModel):
	"""Схема для UTM параметров"""
	utm_source: Optional[str] = None
	utm_medium: Optional[str] = None
	utm_campaign: Optional[str] = None
	utm_term: Optional[str] = None
	utm_content: Optional[str] = None


class UserAttributionCreate(BaseModel):
	"""Схема для создания записи атрибуции"""
	user_id: UUID
	utm_source: Optional[str] = None
	utm_medium: Optional[str] = None
	utm_campaign: Optional[str] = None
	utm_term: Optional[str] = None
	utm_content: Optional[str] = None
	session_id: Optional[str] = None
	user_agent: Optional[str] = None


class UserAttributionOut(BaseModel):
	"""Схема для вывода данных атрибуции"""
	id: UUID
	user_id: UUID
	utm_source: Optional[str] = None
	utm_medium: Optional[str] = None
	utm_campaign: Optional[str] = None
	utm_term: Optional[str] = None
	utm_content: Optional[str] = None
	visit_timestamp: datetime
	session_id: Optional[str] = None
	user_agent: Optional[str] = None
	converted: bool = False
	conversion_timestamp: Optional[datetime] = None


class UTMBreakdown(BaseModel):
	"""Схема для разбивки по UTM источникам"""
	source: str
	medium: Optional[str] = None
	campaign: Optional[str] = None
	users: int
	conversions: int
	conversion_rate: float


class ConversionMetrics(BaseModel):
	"""Схема для метрик конверсии"""
	by_source: dict[str, float]
	by_medium: dict[str, float]
	by_campaign: dict[str, float]
	overall_rate: float


class UTMReportOut(BaseModel):
	"""Схема для отчета по UTM источникам"""
	total_users: int
	total_conversions: int
	utm_breakdown: list[UTMBreakdown]
	conversion_rates: ConversionMetrics
	period_start: datetime
	period_end: datetime


class UTMConversionsOut(BaseModel):
	"""Схема для анализа конверсий"""
	total_attributions: int
	converted_attributions: int
	overall_conversion_rate: float
	conversions_by_source: dict[str, int]
	conversions_by_campaign: dict[str, int]
	avg_time_to_conversion_hours: Optional[float] = None