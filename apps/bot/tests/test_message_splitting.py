"""Тесты для функции разбиения длинных сообщений."""

import pytest
from apps.bot.src.utils.message_utils import (
    split_long_message, 
    is_message_too_long, 
    get_message_length_info,
    _find_split_position
)


class TestMessageSplitting:
    """Тесты для разбиения длинных сообщений."""

    def test_short_message_not_split(self):
        """Короткие сообщения не должны разбиваться."""
        text = "Короткое сообщение"
        result = split_long_message(text)
        assert len(result) == 1
        assert result[0] == text

    def test_long_message_split_with_indicators(self):
        """Длинные сообщения должны разбиваться с индикаторами частей."""
        # Создаем текст длиннее 4096 символов
        text = "A" * 5000
        result = split_long_message(text, max_length=1000)
        
        assert len(result) > 1
        # Проверяем, что каждая часть содержит индикатор
        for i, part in enumerate(result, 1):
            assert f"({i}/{len(result)})" in part

    def test_split_by_paragraphs(self):
        """Разбиение должно приоритизировать абзацы."""
        text = "Первый абзац.\n\nВторой абзац.\n\nТретий абзац." + "A" * 4000
        result = split_long_message(text, max_length=100)
        
        # Первая часть должна заканчиваться на абзаце
        first_part_clean = result[0].replace(" (1/", "").split("/")[0]
        assert "Первый абзац.\n\n" in first_part_clean

    def test_split_by_sentences(self):
        """При отсутствии абзацев разбиение по предложениям."""
        text = "Первое предложение. Второе предложение. Третье предложение." + "A" * 4000
        result = split_long_message(text, max_length=100)
        
        # Проверяем что разбиение происходит по предложениям
        # Извлекаем текст без индикатора части
        first_part = result[0]
        if " (" in first_part and first_part.endswith(")"):
            first_part = first_part.rsplit(" (", 1)[0]
        
        # Проверяем что разбиение произошло по предложению или содержит предложения
        assert (first_part.endswith(". ") or first_part.endswith(".") or
                "предложение." in first_part)

    def test_split_by_words(self):
        """При отсутствии предложений разбиение по словам."""
        text = "слово1 слово2 слово3 " + "A" * 4000
        result = split_long_message(text, max_length=50)
        
        # Проверяем что есть разбиение
        assert len(result) > 1

    def test_markdown_preservation_basic(self):
        """Базовая проверка сохранения markdown."""
        text = "**жирный текст** и *курсив* и `код`"
        result = split_long_message(text, max_length=100)
        
        # Для коротких сообщений markdown должен сохраниться
        assert len(result) == 1
        assert "**жирный текст**" in result[0]

    def test_is_message_too_long(self):
        """Тест функции проверки длины сообщения."""
        short_text = "Короткий текст"
        long_text = "A" * 5000
        
        assert not is_message_too_long(short_text)
        assert is_message_too_long(long_text)
        assert is_message_too_long(long_text, max_length=1000)

    def test_get_message_length_info(self):
        """Тест функции получения информации о длине."""
        short_text = "Короткий текст"
        long_text = "A" * 5000
        
        short_info = get_message_length_info(short_text)
        long_info = get_message_length_info(long_text)
        
        assert short_info['too_long'] is False
        assert short_info['estimated_parts'] == 1
        assert short_info['bytes_over_limit'] == 0
        
        assert long_info['too_long'] is True
        assert long_info['estimated_parts'] > 1
        assert long_info['bytes_over_limit'] > 0

    def test_custom_max_length(self):
        """Тест с пользовательской максимальной длиной."""
        text = "A" * 1000
        result = split_long_message(text, max_length=200)
        
        # Должно быть разбито на несколько частей
        assert len(result) > 1
        
        # Каждая часть (кроме последней) должна быть примерно max_length
        for part in result[:-1]:
            assert len(part) <= 200

    def test_find_split_position_paragraphs(self):
        """Тест функции поиска позиции разбиения по абзацам."""
        text = "Текст первого абзаца.\n\nТекст второго абзаца.\n\nТекст третьего абзаца."
        result = _find_split_position(text, 0, 50)
        
        # Должен найти первый абзац
        assert result.endswith("\n\n")

    def test_find_split_position_sentences(self):
        """Тест функции поиска позиции разбиения по предложениям."""
        text = "Первое предложение. Второе предложение. Третье предложение."
        result = _find_split_position(text, 0, 40)
        
        # Должен разбить по концу предложения
        assert result.endswith(". ") or result.endswith(".")

    def test_find_split_position_words(self):
        """Тест функции поиска позиции разбиения по словам."""
        text = "словоодно словодва словотри словочетыре словопять"
        result = _find_split_position(text, 0, 25)
        
        # Должен разбить по пробелу между словами
        assert " " in result or result.endswith(" ")

    def test_empty_string(self):
        """Тест с пустой строкой."""
        result = split_long_message("")
        assert len(result) == 1
        assert result[0] == ""

    def test_exactly_max_length(self):
        """Тест с текстом ровно максимальной длины."""
        text = "A" * 4096
        result = split_long_message(text, max_length=4096)
        assert len(result) == 1
        assert result[0] == text

    def test_one_symbol_over_limit(self):
        """Тест с текстом на один символ больше лимита."""
        text = "A" * 4097
        result = split_long_message(text, max_length=4096)
        assert len(result) == 2

    def test_unicode_characters(self):
        """Тест с Unicode символами."""
        text = "Русский текст с эмодзи 🚀🎯📱 и специальными символами ©®™"
        result = split_long_message(text)
        assert len(result) == 1
        assert "🚀🎯📱" in result[0]
        assert "©®™" in result[0]

    def test_multiline_text_with_code_blocks(self):
        """Тест с многострочным текстом и блоками кода."""
        text = """
Вот пример кода:

```python
def hello_world():
    print("Hello, World!")
    return True
```

И еще немного текста после кода.
"""
        result = split_long_message(text)
        assert len(result) == 1
        assert "```python" in result[0]

    def test_very_long_single_word(self):
        """Тест с очень длинным словом без пробелов."""
        # Создаем очень длинное слово
        long_word = "A" * 5000
        result = split_long_message(long_word, max_length=1000)
        
        # Должно принудительно разбить даже длинное слово
        assert len(result) > 1

    def test_part_indicators_format(self):
        """Тест формата индикаторов частей."""
        text = "A" * 5000
        result = split_long_message(text, max_length=1000)
        
        for i, part in enumerate(result, 1):
            expected_indicator = f" ({i}/{len(result)})"
            assert part.endswith(expected_indicator)


class TestMessageUtils:
    """Дополнительные тесты для утилит сообщений."""

    def test_split_with_different_breaks(self):
        """Тест разбиения с разными типами переносов."""
        cases = [
            "Абзац1\n\nАбзац2\n\nАбзац3" + "X" * 4000,  # Двойные переносы
            "Строка1\nСтрока2\nСтрока3" + "X" * 4000,     # Одинарные переносы
            "Предл1. Предл2. Предл3." + "X" * 4000,        # Точки
            "Часть1, часть2, часть3" + "X" * 4000,         # Запятые
        ]
        
        for text in cases:
            result = split_long_message(text, max_length=500)
            assert len(result) > 1, f"Не удалось разбить текст: {text[:50]}..."

    def test_performance_large_text(self):
        """Тест производительности с очень большим текстом."""
        import time
        
        # Создаем очень большой текст (1MB)
        large_text = "Тестовый текст для проверки производительности. " * 20000
        
        start_time = time.time()
        result = split_long_message(large_text, max_length=4096)
        end_time = time.time()
        
        # Проверяем что функция работает быстро (< 1 секунды)
        assert end_time - start_time < 1.0
        assert len(result) > 1

    @pytest.mark.parametrize("max_length", [100, 1000, 4096, 8192])
    def test_different_max_lengths(self, max_length):
        """Тест с разными максимальными длинами."""
        text = "Тестовый текст. " * 1000  # ~15000 символов
        result = split_long_message(text, max_length=max_length)
        
        # Все части кроме последней должны быть не больше max_length
        for part in result[:-1]:
            assert len(part) <= max_length

    def test_edge_cases(self):
        """Тест граничных случаев."""
        # Тест с None - должен обрабатывать ошибки
        with pytest.raises((TypeError, AttributeError)):
            split_long_message(None)
        
        # Тест с числом - должен преобразовать в строку или ошибка
        with pytest.raises((TypeError, AttributeError)):
            split_long_message(12345)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])