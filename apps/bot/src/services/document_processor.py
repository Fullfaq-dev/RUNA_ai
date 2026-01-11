"""Сервис для извлечения текста из документов."""
from __future__ import annotations

import asyncio
import io
import logging
from typing import Optional

try:
    import PyPDF2
except ImportError:
    PyPDF2 = None

logger = logging.getLogger(__name__)

# Лимиты для обработки PDF
MAX_PDF_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_PDF_PAGES = 50
PDF_PROCESSING_TIMEOUT = 60  # 60 секунд


class DocumentProcessor:
    """Сервис для извлечения текста из различных типов документов."""
    
    @staticmethod
    def _sync_extract_text_from_pdf(file_data: bytes) -> Optional[str]:
        """
        Синхронная функция извлечения текста из PDF.
        Выполняется в отдельном потоке для неблокирующей работы.
        """
        if PyPDF2 is None:
            logger.error("PyPDF2 не установлен")
            return None
            
        try:
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(file_data))
            total_pages = len(pdf_reader.pages)
            
            logger.info(f"PDF содержит {total_pages} страниц")
            
            # Проверяем лимит страниц
            if total_pages > MAX_PDF_PAGES:
                logger.warning(f"PDF содержит {total_pages} страниц, превышен лимит {MAX_PDF_PAGES}")
                return f"⚠️ PDF файл содержит {total_pages} страниц, что превышает лимит {MAX_PDF_PAGES}. Обработка прекращена в целях производительности."
            
            text_parts = []
            
            for page_num, page in enumerate(pdf_reader.pages, 1):
                try:
                    text = page.extract_text()
                    if text.strip():
                        text_parts.append(text)
                        logger.debug(f"Страница {page_num}: извлечено {len(text)} символов")
                    else:
                        logger.debug(f"Страница {page_num}: текст не найден")
                except Exception as e:
                    logger.warning(f"Ошибка обработки страницы {page_num}: {e}")
                    continue
            
            if not text_parts:
                logger.warning("Текст не найден ни на одной странице PDF")
                return None
            
            full_text = '\n\n--- Страница ---\n\n'.join(text_parts)
            logger.info(f"Извлечено {len(full_text)} символов из PDF ({len(text_parts)} страниц)")
            return full_text.strip()
                
        except Exception as e:
            logger.error(f"Ошибка извлечения текста из PDF: {e}")
            return None

    @staticmethod
    async def extract_text_from_pdf(file_data: bytes) -> Optional[str]:
        """
        Асинхронное извлечение текста из PDF файла.
        
        Args:
            file_data: Бинарные данные PDF файла
            
        Returns:
            Извлеченный текст или None при ошибке
        """
        # Проверяем размер файла
        file_size = len(file_data)
        if file_size > MAX_PDF_SIZE_BYTES:
            logger.warning(f"PDF файл {file_size} байт превышает лимит {MAX_PDF_SIZE_BYTES}")
            return f"⚠️ Размер PDF файла ({file_size / 1024 / 1024:.1f} MB) превышает лимит {MAX_PDF_SIZE_BYTES / 1024 / 1024} MB"
        
        logger.info(f"Обработка PDF файла размером {file_size / 1024:.1f} KB")
        
        try:
            # Запускаем синхронную обработку в отдельном потоке с timeout
            loop = asyncio.get_event_loop()
            result = await asyncio.wait_for(
                loop.run_in_executor(
                    None,
                    DocumentProcessor._sync_extract_text_from_pdf,
                    file_data
                ),
                timeout=PDF_PROCESSING_TIMEOUT
            )
            return result
            
        except asyncio.TimeoutError:
            logger.error(f"Timeout обработки PDF ({PDF_PROCESSING_TIMEOUT}с)")
            return f"⚠️ Обработка PDF заняла более {PDF_PROCESSING_TIMEOUT} секунд и была прервана"
        except Exception as e:
            logger.error(f"Ошибка асинхронной обработки PDF: {e}")
            return None
    
    @staticmethod
    async def extract_text_from_txt(file_data: bytes) -> Optional[str]:
        """
        Извлечение текста из TXT файла с автоопределением кодировки.
        
        Args:
            file_data: Бинарные данные TXT файла
            
        Returns:
            Извлеченный текст или None при ошибке
        """
        try:
            # Пробуем разные кодировки в порядке приоритета
            encodings = ['utf-8', 'utf-8-sig', 'cp1251', 'latin1', 'cp1252']
            
            for encoding in encodings:
                try:
                    text = file_data.decode(encoding)
                    # Проверяем что текст не содержит слишком много странных символов
                    if encoding != 'latin1' or len([c for c in text if ord(c) > 127]) / len(text) < 0.3:
                        logger.info(f"TXT файл успешно декодирован в {encoding}, {len(text)} символов")
                        return text.strip() if text.strip() else None
                except UnicodeDecodeError:
                    continue
            
            logger.warning("Не удалось декодировать TXT файл ни в одной кодировке")
            return None
            
        except Exception as e:
            logger.error(f"Ошибка извлечения текста из TXT: {e}")
            return None
    
    @staticmethod
    def validate_document_type(mime_type: str, filename: Optional[str] = None) -> bool:
        """
        Проверяет, поддерживается ли тип документа.
        
        Args:
            mime_type: MIME-тип файла
            filename: Имя файла (опционально)
            
        Returns:
            True если тип поддерживается
        """
        mime_type_lower = mime_type.lower() if mime_type else ""
        
        supported_types = {
            'application/pdf',
            'text/plain'
        }
        
        if mime_type_lower in supported_types:
            return True
        
        # Дополнительная проверка по расширению файла
        if filename:
            ext = filename.lower().split('.')[-1] if '.' in filename else ''
            if ext in ['pdf', 'txt']:
                return True
        
        return False
    
    @staticmethod
    async def process_document(file_data: bytes, mime_type: str, filename: Optional[str] = None) -> Optional[str]:
        """
        Универсальный метод обработки документов.
        
        Args:
            file_data: Бинарные данные файла
            mime_type: MIME-тип файла
            filename: Имя файла
            
        Returns:
            Извлеченный текст или None при ошибке
        """
        if not DocumentProcessor.validate_document_type(mime_type, filename):
            logger.warning(f"Неподдерживаемый тип документа: {mime_type}")
            return None
        
        mime_type_lower = mime_type.lower() if mime_type else ""
        
        try:
            if mime_type_lower == 'application/pdf':
                return await DocumentProcessor.extract_text_from_pdf(file_data)
            elif mime_type_lower == 'text/plain':
                return await DocumentProcessor.extract_text_from_txt(file_data)
            else:
                # Пробуем определить по расширению
                if filename:
                    ext = filename.lower().split('.')[-1] if '.' in filename else ''
                    if ext == 'pdf':
                        return await DocumentProcessor.extract_text_from_pdf(file_data)
                    elif ext == 'txt':
                        return await DocumentProcessor.extract_text_from_txt(file_data)
                
                logger.error(f"Не удалось определить способ обработки для {mime_type}")
                return None
                
        except Exception as e:
            logger.error(f"Ошибка обработки документа {filename}: {e}")
            return None


# Глобальный экземпляр сервиса
document_processor = DocumentProcessor()