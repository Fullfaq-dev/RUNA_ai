from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict

from fastapi import APIRouter, HTTPException, Query, Depends
from tortoise.queryset import Q

from apps.api.src.domain.models import User, UserAttribution
from apps.api.src.domain.schemas.utm import (
    UTMReportOut,
    UTMConversionsOut,
    UTMBreakdown,
    ConversionMetrics
)
from apps.api.src.routes.security import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/utm-report", response_model=UTMReportOut)
async def get_utm_report(
    start_date: Optional[datetime] = Query(None, description="Начальная дата (UTC)"),
    end_date: Optional[datetime] = Query(None, description="Конечная дата (UTC)"),
    current_user: User = Depends(get_current_user)
) -> UTMReportOut:
    """
    Получить отчет по UTM источникам с конверсиями
    """
    # Устанавливаем период по умолчанию (последние 30 дней)
    if end_date is None:
        end_date = datetime.utcnow()
    if start_date is None:
        start_date = end_date - timedelta(days=30)
    
    # Базовый запрос для периода
    base_query = UserAttribution.filter(
        visit_timestamp__gte=start_date,
        visit_timestamp__lte=end_date
    )
    
    # Получаем все атрибуции в периоде
    attributions = await base_query.all().prefetch_related('user')
    
    if not attributions:
        return UTMReportOut(
            total_users=0,
            total_conversions=0,
            utm_breakdown=[],
            conversion_rates=ConversionMetrics(
                by_source={},
                by_medium={},
                by_campaign={},
                overall_rate=0.0
            ),
            period_start=start_date,
            period_end=end_date
        )
    
    # Подсчитываем уникальных пользователей
    unique_users = set()
    total_conversions = 0
    
    # Группируем по UTM параметрам
    source_stats = defaultdict(lambda: {'users': set(), 'conversions': 0})
    medium_stats = defaultdict(lambda: {'users': set(), 'conversions': 0})
    campaign_stats = defaultdict(lambda: {'users': set(), 'conversions': 0})
    breakdown_data = defaultdict(lambda: {'users': set(), 'conversions': 0})
    
    for attr in attributions:
        unique_users.add(attr.user_id)
        
        source = attr.utm_source or "unknown"
        medium = attr.utm_medium or "unknown"
        campaign = attr.utm_campaign or "unknown"
        
        # Статистика по источникам
        source_stats[source]['users'].add(attr.user_id)
        medium_stats[medium]['users'].add(attr.user_id)
        campaign_stats[campaign]['users'].add(attr.user_id)
        
        # Комбинированная статистика для breakdown
        key = (source, medium, campaign)
        breakdown_data[key]['users'].add(attr.user_id)
        
        # Подсчет конверсий
        if attr.converted:
            total_conversions += 1
            source_stats[source]['conversions'] += 1
            medium_stats[medium]['conversions'] += 1
            campaign_stats[campaign]['conversions'] += 1
            breakdown_data[key]['conversions'] += 1
    
    # Формируем breakdown
    utm_breakdown = []
    for (source, medium, campaign), stats in breakdown_data.items():
        user_count = len(stats['users'])
        conversion_count = stats['conversions']
        conversion_rate = conversion_count / user_count if user_count > 0 else 0.0
        
        utm_breakdown.append(UTMBreakdown(
            source=source,
            medium=medium if medium != "unknown" else None,
            campaign=campaign if campaign != "unknown" else None,
            users=user_count,
            conversions=conversion_count,
            conversion_rate=conversion_rate
        ))
    
    # Сортируем по количеству пользователей
    utm_breakdown.sort(key=lambda x: x.users, reverse=True)
    
    # Формируем конверсии по категориям
    by_source = {}
    for source, stats in source_stats.items():
        user_count = len(stats['users'])
        by_source[source] = stats['conversions'] / user_count if user_count > 0 else 0.0
    
    by_medium = {}
    for medium, stats in medium_stats.items():
        user_count = len(stats['users'])
        by_medium[medium] = stats['conversions'] / user_count if user_count > 0 else 0.0
    
    by_campaign = {}
    for campaign, stats in campaign_stats.items():
        user_count = len(stats['users'])
        by_campaign[campaign] = stats['conversions'] / user_count if user_count > 0 else 0.0
    
    overall_rate = total_conversions / len(unique_users) if unique_users else 0.0
    
    return UTMReportOut(
        total_users=len(unique_users),
        total_conversions=total_conversions,
        utm_breakdown=utm_breakdown,
        conversion_rates=ConversionMetrics(
            by_source=by_source,
            by_medium=by_medium,
            by_campaign=by_campaign,
            overall_rate=overall_rate
        ),
        period_start=start_date,
        period_end=end_date
    )


@router.get("/utm-conversions", response_model=UTMConversionsOut)
async def get_utm_conversions(
    start_date: Optional[datetime] = Query(None, description="Начальная дата (UTC)"),
    end_date: Optional[datetime] = Query(None, description="Конечная дата (UTC)"),
    utm_source: Optional[str] = Query(None, description="Фильтр по UTM source"),
    utm_campaign: Optional[str] = Query(None, description="Фильтр по UTM campaign"),
    current_user: User = Depends(get_current_user)
) -> UTMConversionsOut:
    """
    Получить анализ конверсий по UTM данным
    """
    # Устанавливаем период по умолчанию (последние 30 дней)
    if end_date is None:
        end_date = datetime.utcnow()
    if start_date is None:
        start_date = end_date - timedelta(days=30)
    
    # Строим запрос с фильтрами
    filters = Q(
        visit_timestamp__gte=start_date,
        visit_timestamp__lte=end_date
    )
    
    if utm_source:
        filters &= Q(utm_source=utm_source)
    
    if utm_campaign:
        filters &= Q(utm_campaign=utm_campaign)
    
    # Получаем атрибуции
    attributions = await UserAttribution.filter(filters).all()
    
    if not attributions:
        return UTMConversionsOut(
            total_attributions=0,
            converted_attributions=0,
            overall_conversion_rate=0.0,
            conversions_by_source={},
            conversions_by_campaign={},
            avg_time_to_conversion_hours=None
        )
    
    total_attributions = len(attributions)
    converted_attributions = sum(1 for attr in attributions if attr.converted)
    
    # Группируем конверсии по источникам
    conversions_by_source = defaultdict(int)
    conversions_by_campaign = defaultdict(int)
    conversion_times = []
    
    for attr in attributions:
        if attr.converted:
            source = attr.utm_source or "unknown"
            campaign = attr.utm_campaign or "unknown"
            
            conversions_by_source[source] += 1
            conversions_by_campaign[campaign] += 1
            
            # Считаем время до конверсии
            if attr.conversion_timestamp and attr.visit_timestamp:
                time_diff = attr.conversion_timestamp - attr.visit_timestamp
                conversion_times.append(time_diff.total_seconds() / 3600)  # в часах
    
    # Средне время до конверсии
    avg_time_to_conversion = None
    if conversion_times:
        avg_time_to_conversion = sum(conversion_times) / len(conversion_times)
    
    overall_conversion_rate = converted_attributions / total_attributions if total_attributions > 0 else 0.0
    
    return UTMConversionsOut(
        total_attributions=total_attributions,
        converted_attributions=converted_attributions,
        overall_conversion_rate=overall_conversion_rate,
        conversions_by_source=dict(conversions_by_source),
        conversions_by_campaign=dict(conversions_by_campaign),
        avg_time_to_conversion_hours=avg_time_to_conversion
    )


@router.post("/utm-conversions/{attribution_id}/convert")
async def mark_attribution_converted(
    attribution_id: str,
    current_user: User = Depends(get_current_user)
) -> dict:
    """
    Отмечать атрибуцию как конвертированную
    """
    try:
        attribution = await UserAttribution.filter(
            id=attribution_id,
            user_id=current_user.id
        ).first()
        
        if not attribution:
            raise HTTPException(status_code=404, detail="Attribution not found")
        
        if attribution.converted:
            return {"message": "Attribution already marked as converted", "success": True}
        
        attribution.converted = True
        attribution.conversion_timestamp = datetime.utcnow()
        await attribution.save()
        
        logger.info(f"Marked attribution {attribution_id} as converted for user {current_user.tg_id}")
        
        return {"message": "Attribution marked as converted", "success": True}
        
    except Exception as e:
        logger.error(f"Failed to mark attribution as converted: {e}")
        raise HTTPException(status_code=500, detail="Failed to mark conversion")