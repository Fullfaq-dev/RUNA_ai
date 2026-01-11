#!/usr/bin/env python3
"""
Скрипт для проверки корректности маршрутизации видео моделей после исправления Laozhang интеграции.
"""
import re
import sys
from pathlib import Path

# ANSI цвета для вывода
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
BOLD = '\033[1m'
RESET = '\033[0m'

def print_header(text):
    """Печать заголовка."""
    print(f"\n{BLUE}{BOLD}{text}{RESET}")

def print_success(text):
    """Печать успешной проверки."""
    print(f"{GREEN}✅ {text}{RESET}")

def print_error(text):
    """Печать ошибки."""
    print(f"{RED}❌ {text}{RESET}")

def print_info(text):
    """Печать информации."""
    print(f"{YELLOW}ℹ️  {text}{RESET}")

def read_file(file_path):
    """Читает файл и возвращает содержимое."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        print_error(f"Файл не найден: {file_path}")
        return None
    except Exception as e:
        print_error(f"Ошибка чтения файла {file_path}: {e}")
        return None

def check_handlers_routing(content):
    """Проверяет маршрутизацию в handlers.py."""
    checks = []
    
    # Проверка 1: Есть ли проверка для LaoZhang моделей
    laozhang_pattern = r'if\s+model_id\s+in\s+\[.*?"sora-2-enhanced".*?"veo-3\.1-fast-fl".*?\]:'
    if re.search(laozhang_pattern, content, re.DOTALL):
        checks.append(("LaoZhang модели определены (sora-2-enhanced, veo-3.1-fast-fl)", True))
    else:
        # Попробуем найти альтернативный формат
        alt_pattern = r'if\s+model_id\s+in\s+\[.*?["\']sora-2-enhanced["\'].*?\]:'
        if re.search(alt_pattern, content, re.DOTALL):
            # Проверим также наличие veo-3.1-fast-fl
            if 'veo-3.1-fast-fl' in content:
                checks.append(("LaoZhang модели определены (sora-2-enhanced, veo-3.1-fast-fl)", True))
            else:
                checks.append(("LaoZhang модели: sora-2-enhanced найдена, но veo-3.1-fast-fl отсутствует", False))
        else:
            checks.append(("LaoZhang модели не определены в handlers.py", False))
    
    # Проверка 2: Есть ли импорт ExternalProviderVideoService
    if 'from apps.bot.src.services.external_provider_video import ExternalProviderVideoService' in content:
        checks.append(("Импорт ExternalProviderVideoService присутствует", True))
    else:
        checks.append(("Импорт ExternalProviderVideoService отсутствует", False))
    
    # Проверка 3: Есть ли создание External Provider задачи
    if 'lao_service.create_video_task' in content or 'ExternalProviderVideoService' in content:
        checks.append(("Создание External Provider задачи реализовано", True))
    else:
        checks.append(("Создание LaoZhang задачи не найдено", False))
    
    # Проверка 4: Маршрутизация Replicate моделей
    replicate_models = ["veo-3", "openai/sora-2", "kwaivgi/kling-v2.1", "bytedance/seedance-1-pro-fast"]
    replicate_mapping_pattern = r'replicate_model_mapping\s*=\s*\{[^}]*\}'
    mapping_match = re.search(replicate_mapping_pattern, content, re.DOTALL)
    
    if mapping_match:
        mapping_content = mapping_match.group(0)
        found_models = []
        missing_models = []
        
        for model in replicate_models:
            if model in mapping_content:
                found_models.append(model)
            else:
                missing_models.append(model)
        
        if len(found_models) == len(replicate_models):
            checks.append((f"Все Replicate модели определены ({len(replicate_models)})", True))
        else:
            checks.append((f"Replicate модели: найдено {len(found_models)}/{len(replicate_models)}, отсутствуют: {', '.join(missing_models)}", False))
    else:
        checks.append(("Маппинг Replicate моделей не найден", False))
    
    return checks

def check_poller_config(content):
    """Проверяет конфигурацию поллера."""
    checks = []
    
    # Проверка 1: Фильтр включает обе модели LaoZhang
    filter_pattern = r'model_id__in\s*=\s*\[.*?"sora-2-enhanced".*?"veo-3\.1-fast-fl".*?\]'
    if re.search(filter_pattern, content, re.DOTALL):
        checks.append(("Фильтр поллера включает sora-2-enhanced и veo-3.1-fast-fl", True))
    else:
        # Проверим альтернативный формат
        alt_pattern = r'model_id__in\s*=\s*\[[^\]]*["\']sora-2-enhanced["\'][^\]]*\]'
        if re.search(alt_pattern, content, re.DOTALL):
            if 'veo-3.1-fast-fl' in content:
                checks.append(("Фильтр поллера включает обе модели", True))
            else:
                checks.append(("Фильтр поллера: sora-2-enhanced есть, но veo-3.1-fast-fl отсутствует", False))
        else:
            checks.append(("Фильтр поллера для LaoZhang моделей не найден", False))
    
    # Проверка 2: Импорт ExternalProviderVideoService
    if 'from apps.bot.src.services.external_provider_video import ExternalProviderVideoService' in content:
        checks.append(("Импорт ExternalProviderVideoService в поллере присутствует", True))
    else:
        checks.append(("Импорт ExternalProviderVideoService в поллере отсутствует", False))
    
    # Проверка 3: Проверка статусов
    if 'status__in=["starting", "processing"]' in content or "status__in=['starting', 'processing']" in content:
        checks.append(("Фильтр статусов настроен корректно", True))
    else:
        checks.append(("Фильтр статусов может быть некорректным", False))
    
    return checks

def verify_model_routing():
    """Основная функция проверки."""
    print_header("🔍 Проверка маршрутизации видео моделей")
    
    # Пути к файлам
    handlers_path = Path("apps/bot/src/workers/handlers.py")
    poller_path = Path("apps/bot/src/workers/external_provider_poller.py")
    
    all_passed = True
    
    # Проверка handlers.py
    print_info(f"Проверка {handlers_path}...")
    handlers_content = read_file(handlers_path)
    
    if handlers_content:
        handler_checks = check_handlers_routing(handlers_content)
        
        for check_name, passed in handler_checks:
            if passed:
                print_success(f"handlers.py: {check_name}")
            else:
                print_error(f"handlers.py: {check_name}")
                all_passed = False
    else:
        all_passed = False
    
    # Проверка external_provider_poller.py
    print_info(f"Проверка {poller_path}...")
    poller_content = read_file(poller_path)
    
    if poller_content:
        poller_checks = check_poller_config(poller_content)
        
        for check_name, passed in poller_checks:
            if passed:
                print_success(f"external_provider_poller.py: {check_name}")
            else:
                print_error(f"external_provider_poller.py: {check_name}")
                all_passed = False
    else:
        all_passed = False
    
    # Дополнительные проверки согласованности
    print_info("Проверка согласованности конфигурации...")
    
    if handlers_content and poller_content:
        # Проверяем что обе модели упоминаются в обоих файлах
        models_to_check = ["sora-2-enhanced", "veo-3.1-fast-fl"]
        
        for model in models_to_check:
            in_handler = model in handlers_content
            in_poller = model in poller_content
            
            if in_handler and in_poller:
                print_success(f"Модель {model} присутствует в обоих файлах")
            elif in_handler and not in_poller:
                print_error(f"Модель {model} есть в handlers.py, но отсутствует в external_provider_poller.py")
                all_passed = False
            elif not in_handler and in_poller:
                print_error(f"Модель {model} есть в external_provider_poller.py, но отсутствует в handlers.py")
                all_passed = False
            else:
                print_error(f"Модель {model} отсутствует в обоих файлах")
                all_passed = False
    
    # Итоговый статус
    print_header("📊 Итоговый статус")
    
    if all_passed:
        print(f"\n{GREEN}{BOLD}✨ SUCCESS: Все проверки пройдены{RESET}")
        print(f"{GREEN}Маршрутизация моделей настроена корректно:{RESET}")
        print(f"{GREEN}  • LaoZhang: sora-2-enhanced, veo-3.1-fast-fl{RESET}")
        print(f"{GREEN}  • Replicate: veo-3, openai/sora-2, kwaivgi/kling-v2.1, bytedance/seedance-1-pro-fast{RESET}")
        return 0
    else:
        print(f"\n{RED}{BOLD}❌ FAILED: Обнаружены проблемы в маршрутизации{RESET}")
        print(f"{RED}Проверьте ошибки выше и исправьте конфигурацию{RESET}")
        return 1

if __name__ == "__main__":
    sys.exit(verify_model_routing())