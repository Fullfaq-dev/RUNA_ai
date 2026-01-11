#!/usr/bin/env python3
"""
Тестовый скрипт для проверки логики маппинга Veo 3.1 endpoint'ов.
Проверяет все 4 комбинации (mode + orientation) -> endpoint.
"""

import sys
sys.path.insert(0, 'apps/api/src')

from apps.api.src.config.video_models import resolve_veo_endpoint, VEO_3_1_ENDPOINT_MAP

def test_txt2video_portrait():
    """Тест: Text-to-Video + Portrait -> veo-3.1-fast"""
    result = resolve_veo_endpoint(
        'veo-3.1-fast-enhanced',
        'txt2video',
        {'orientation': 'portrait'}
    )
    expected = 'veo-3.1-fast'
    assert result == expected, f"Expected {expected}, got {result}"
    print(f"✅ txt2video + portrait -> {result}")

def test_txt2video_landscape():
    """Тест: Text-to-Video + Landscape -> veo-3.1-landscape-fast"""
    result = resolve_veo_endpoint(
        'veo-3.1-fast-enhanced',
        'txt2video',
        {'orientation': 'landscape'}
    )
    expected = 'veo-3.1-landscape-fast'
    assert result == expected, f"Expected {expected}, got {result}"
    print(f"✅ txt2video + landscape -> {result}")

def test_img2video_portrait():
    """Тест: Image-to-Video + Portrait -> veo-3.1-fl"""
    result = resolve_veo_endpoint(
        'veo-3.1-fast-enhanced',
        'img2video',
        {'orientation': 'portrait'}
    )
    expected = 'veo-3.1-fl'
    assert result == expected, f"Expected {expected}, got {result}"
    print(f"✅ img2video + portrait -> {result}")

def test_img2video_landscape():
    """Тест: Image-to-Video + Landscape -> veo-3.1-landscape-fast"""
    result = resolve_veo_endpoint(
        'veo-3.1-fast-enhanced',
        'img2video',
        {'orientation': 'landscape'}
    )
    expected = 'veo-3.1-landscape-fast'
    assert result == expected, f"Expected {expected}, got {result}"
    print(f"✅ img2video + landscape -> {result}")

def test_default_orientation():
    """Тест: Отсутствие orientation -> default portrait"""
    result = resolve_veo_endpoint(
        'veo-3.1-fast-enhanced',
        'txt2video',
        {}  # Нет orientation
    )
    expected = 'veo-3.1-fast'  # Default portrait
    assert result == expected, f"Expected {expected}, got {result}"
    print(f"✅ Missing orientation -> {result} (default portrait)")

def test_other_model():
    """Тест: Другая модель возвращается без изменений"""
    result = resolve_veo_endpoint(
        'sora-2-enhanced',
        'txt2video',
        {'orientation': 'portrait'}
    )
    expected = 'sora-2-enhanced'
    assert result == expected, f"Expected {expected}, got {result}"
    print(f"✅ Other model (sora-2-enhanced) -> {result} (unchanged)")

def test_all_mappings():
    """Проверяет, что все маппинги корректны"""
    print("\n📋 Проверка всех маппингов:")
    for (mode, orientation), endpoint in VEO_3_1_ENDPOINT_MAP.items():
        result = resolve_veo_endpoint(
            'veo-3.1-fast-enhanced',
            mode,
            {'orientation': orientation}
        )
        assert result == endpoint, f"Mapping error for {mode}+{orientation}"
        print(f"   {mode:12} + {orientation:9} -> {endpoint}")
    print("✅ Все маппинги корректны")

def main():
    print("=" * 80)
    print("ТЕСТИРОВАНИЕ МАППИНГА VEO 3.1 ENDPOINT'ОВ")
    print("=" * 80)
    print()
    
    try:
        test_txt2video_portrait()
        test_txt2video_landscape()
        test_img2video_portrait()
        test_img2video_landscape()
        test_default_orientation()
        test_other_model()
        test_all_mappings()
        
        print()
        print("=" * 80)
        print("✅ ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО")
        print("=" * 80)
        return 0
        
    except AssertionError as e:
        print()
        print("=" * 80)
        print(f"❌ ТЕСТ ПРОВАЛЕН: {e}")
        print("=" * 80)
        return 1
    except Exception as e:
        print()
        print("=" * 80)
        print(f"❌ ОШИБКА: {e}")
        print("=" * 80)
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    exit(main())