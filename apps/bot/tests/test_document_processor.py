"""Тесты для сервиса обработки документов."""
import pytest
from apps.bot.src.services.document_processor import DocumentProcessor


class TestDocumentProcessor:
    """Тесты для DocumentProcessor."""
    
    def test_validate_document_type_pdf(self):
        """Тест валидации PDF документов."""
        processor = DocumentProcessor()
        
        # Проверка по MIME типу
        assert processor.validate_document_type("application/pdf") is True
        assert processor.validate_document_type("APPLICATION/PDF") is True
        
        # Проверка по расширению файла
        assert processor.validate_document_type("unknown", "document.pdf") is True
        assert processor.validate_document_type("unknown", "DOCUMENT.PDF") is True
        
    def test_validate_document_type_txt(self):
        """Тест валидации TXT документов."""
        processor = DocumentProcessor()
        
        # Проверка по MIME типу
        assert processor.validate_document_type("text/plain") is True
        assert processor.validate_document_type("TEXT/PLAIN") is True
        
        # Проверка по расширению файла
        assert processor.validate_document_type("unknown", "document.txt") is True
        assert processor.validate_document_type("unknown", "DOCUMENT.TXT") is True
        
    def test_validate_document_type_unsupported(self):
        """Тест валидации неподдерживаемых документов."""
        processor = DocumentProcessor()
        
        # Неподдерживаемые типы
        assert processor.validate_document_type("application/msword") is False
        assert processor.validate_document_type("image/jpeg") is False
        assert processor.validate_document_type("unknown", "document.docx") is False
        assert processor.validate_document_type("unknown", "document.jpg") is False
        
    @pytest.mark.asyncio
    async def test_extract_text_from_txt_utf8(self):
        """Тест извлечения текста из UTF-8 файла."""
        processor = DocumentProcessor()
        
        # Создаем тестовый UTF-8 текст
        test_text = "Привет, мир! Hello, world! 🚀"
        file_data = test_text.encode('utf-8')
        
        result = await processor.extract_text_from_txt(file_data)
        assert result == test_text
        
    @pytest.mark.asyncio
    async def test_extract_text_from_txt_cp1251(self):
        """Тест извлечения текста из CP1251 файла."""
        processor = DocumentProcessor()
        
        # Создаем тестовый CP1251 текст
        test_text = "Привет, мир!"
        file_data = test_text.encode('cp1251')
        
        result = await processor.extract_text_from_txt(file_data)
        assert result == test_text
        
    @pytest.mark.asyncio
    async def test_extract_text_from_txt_empty(self):
        """Тест извлечения текста из пустого файла."""
        processor = DocumentProcessor()
        
        file_data = b""
        result = await processor.extract_text_from_txt(file_data)
        assert result is None
        
    @pytest.mark.asyncio
    async def test_process_document_txt(self):
        """Тест универсального метода обработки TXT."""
        processor = DocumentProcessor()
        
        test_text = "Тестовый документ"
        file_data = test_text.encode('utf-8')
        
        result = await processor.process_document(file_data, "text/plain", "test.txt")
        assert result == test_text
        
    @pytest.mark.asyncio
    async def test_process_document_unsupported(self):
        """Тест обработки неподдерживаемого документа."""
        processor = DocumentProcessor()
        
        result = await processor.process_document(b"test", "application/msword", "test.docx")
        assert result is None


if __name__ == "__main__":
    pytest.main([__file__])