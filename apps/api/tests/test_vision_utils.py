"""Тесты для утилит обработки изображений."""

import asyncio
import base64
import io
import pytest
import pytest_asyncio
from PIL import Image
from unittest.mock import AsyncMock, MagicMock, patch

from apps.api.src.services.vision_utils import (
    VisionService,
    ImageInfo,
    ProcessedImage,
    VisionError,
    ImageFormatError,
    ImageSizeError,
    TelegramError,
    extract_base64_from_data_url,
    detect_image_format,
    validate_image_size,
    create_image_thumbnail,
    process_image_for_vision_api,
    create_vision_service,
    SUPPORTED_FORMATS,
    MAX_IMAGE_SIZE_MB
)


class TestVisionUtils:
    """Тесты для утилит обработки изображений."""
    
    @pytest.fixture
    def sample_jpeg_data(self):
        """Создает тестовое JPEG изображение."""
        img = Image.new('RGB', (100, 100), color='red')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG')
        return buffer.getvalue()
    
    @pytest.fixture
    def sample_png_data(self):
        """Создает тестовое PNG изображение."""
        img = Image.new('RGBA', (100, 100), color=(0, 255, 0, 128))
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        return buffer.getvalue()
    
    @pytest.fixture
    def large_image_data(self):
        """Создает большое изображение для тестов сжатия."""
        img = Image.new('RGB', (3000, 3000), color='blue')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=100)
        return buffer.getvalue()
    
    def test_extract_base64_from_data_url(self):
        """Тест извлечения base64 из data URL."""
        data_url = "data:image/jpeg;base64,/9j/4AAQSkZJRgABA"
        result = extract_base64_from_data_url(data_url)
        assert result == "/9j/4AAQSkZJRgABA"
        
        # Тест неверного формата
        with pytest.raises(ValueError):
            extract_base64_from_data_url("invalid_url")
    
    def test_detect_image_format(self, sample_jpeg_data, sample_png_data):
        """Тест определения формата изображения."""
        assert detect_image_format(sample_jpeg_data) == 'JPEG'
        assert detect_image_format(sample_png_data) == 'PNG'
        
        # Тест неподдерживаемого формата
        with pytest.raises(ImageFormatError):
            detect_image_format(b'invalid_data')
    
    def test_validate_image_size(self, sample_jpeg_data):
        """Тест валидации размера изображения."""
        # Нормальный размер должен пройти
        validate_image_size(sample_jpeg_data, max_size_mb=1)
        
        # Слишком большой размер должен вызвать ошибку
        # Размер в байтах очень маленький (0.001 МБ = ~1000 байт)
        with pytest.raises(ImageSizeError):
            validate_image_size(sample_jpeg_data, max_size_mb=0.000001)  # ~1 байт
    
    def test_create_image_thumbnail(self, sample_jpeg_data):
        """Тест создания превью изображения."""
        thumbnail = create_image_thumbnail(sample_jpeg_data, 50, 50)
        
        # Проверяем, что получилось изображение
        assert len(thumbnail) > 0
        
        # Проверяем размер превью
        with Image.open(io.BytesIO(thumbnail)) as img:
            assert img.width <= 50
            assert img.height <= 50
            assert img.format == 'JPEG'


class TestVisionService:
    """Тесты для VisionService."""
    
    @pytest.fixture
    def vision_service(self):
        """Создает экземпляр VisionService."""
        return VisionService()
    
    @pytest_asyncio.fixture
    async def async_vision_service(self):
        """Создает экземпляр VisionService с автоматической очисткой."""
        service = VisionService()
        yield service
        await service.close()
    
    @pytest.fixture
    def sample_jpeg_data(self):
        """Создает тестовое JPEG изображение."""
        img = Image.new('RGB', (100, 100), color='red')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG')
        return buffer.getvalue()
    
    def test_encode_image_to_base64(self, vision_service, sample_jpeg_data):
        """Тест кодирования изображения в base64."""
        data_url = vision_service.encode_image_to_base64(sample_jpeg_data)
        
        assert data_url.startswith('data:image/jpeg;base64,')
        
        # Проверяем, что можно декодировать обратно
        base64_part = extract_base64_from_data_url(data_url)
        decoded = base64.b64decode(base64_part)
        assert decoded == sample_jpeg_data
    
    def test_validate_image_format(self, vision_service, sample_jpeg_data):
        """Тест валидации формата изображения."""
        assert vision_service.validate_image_format(sample_jpeg_data) is True
        
        # Тест неподдерживаемого формата
        with pytest.raises(ImageFormatError):
            vision_service.validate_image_format(b'invalid_data')
    
    def test_get_image_info(self, vision_service, sample_jpeg_data):
        """Тест получения информации об изображении."""
        info = vision_service.get_image_info(sample_jpeg_data)
        
        assert isinstance(info, ImageInfo)
        assert info.width == 100
        assert info.height == 100
        assert info.format == 'JPEG'
        assert info.size_bytes == len(sample_jpeg_data)
        assert info.mode == 'RGB'
        assert info.has_transparency is False
    
    def test_compress_image_if_needed_no_compression(self, vision_service, sample_jpeg_data):
        """Тест сжатия изображения когда сжатие не нужно."""
        max_size = len(sample_jpeg_data) * 2  # Достаточно большой лимит
        
        result = vision_service.compress_image_if_needed(sample_jpeg_data, max_size)
        
        assert isinstance(result, ProcessedImage)
        assert result.was_compressed is False
        assert result.data == sample_jpeg_data
        assert result.size_bytes == len(sample_jpeg_data)
    
    def test_compress_image_if_needed_with_compression(self, vision_service):
        """Тест сжатия изображения когда сжатие необходимо."""
        # Создаем большое изображение
        img = Image.new('RGB', (1000, 1000), color='blue')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=100)
        large_data = buffer.getvalue()
        
        max_size = len(large_data) // 2  # Половина от исходного размера
        
        result = vision_service.compress_image_if_needed(large_data, max_size)
        
        assert isinstance(result, ProcessedImage)
        assert result.was_compressed is True
        assert result.size_bytes <= max_size
        assert result.original_size_bytes == len(large_data)
    
    def test_convert_telegram_images_to_base64(self, vision_service, sample_jpeg_data):
        """Тест конвертации списка изображений в base64."""
        images = [sample_jpeg_data, sample_jpeg_data]
        
        result = vision_service.convert_telegram_images_to_base64(images)
        
        assert len(result) == 2
        for data_url in result:
            assert data_url.startswith('data:image/jpeg;base64,')
    
    @pytest.mark.asyncio
    async def test_download_telegram_photo_success(self, async_vision_service):
        """Тест успешной загрузки фото из Telegram."""
        service = async_vision_service
        
        # Мокаем HTTP запросы
        mock_response_get_file = AsyncMock()
        mock_response_get_file.status = 200
        mock_response_get_file.json.return_value = {
            "ok": True,
            "result": {"file_path": "photos/test.jpg"}
        }
        
        mock_response_download = AsyncMock()
        mock_response_download.status = 200
        mock_response_download.read.return_value = b'fake_image_data'
        
        # Обеспечиваем создание сессии
        session = service._ensure_session()
        
        with patch.object(session, 'post') as mock_post, \
             patch.object(session, 'get') as mock_get:
            
            mock_post.return_value.__aenter__.return_value = mock_response_get_file
            mock_get.return_value.__aenter__.return_value = mock_response_download
            
            result = await service.download_telegram_photo("fake_token", "fake_file_id")
            
            assert result == b'fake_image_data'
            mock_post.assert_called_once()
            mock_get.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_download_telegram_photo_error(self, async_vision_service):
        """Тест ошибки при загрузке фото из Telegram."""
        service = async_vision_service
        
        # Мокаем неуспешный ответ
        mock_response = AsyncMock()
        mock_response.status = 404
        
        # Обеспечиваем создание сессии
        session = service._ensure_session()
        
        with patch.object(session, 'post') as mock_post:
            mock_post.return_value.__aenter__.return_value = mock_response
            
            with pytest.raises(TelegramError):
                await service.download_telegram_photo("fake_token", "fake_file_id")
    
    @pytest.mark.asyncio
    async def test_process_telegram_media_group(self, async_vision_service):
        """Тест обработки группы медиа файлов."""
        service = async_vision_service
        
        media_files = [
            {"bot_token": "token1", "file_id": "file1"},
            {"bot_token": "token2", "file_id": "file2"}
        ]
        
        # Мокаем загрузку файлов
        with patch.object(service, 'download_telegram_photo') as mock_download:
            mock_download.side_effect = [b'image1', b'image2']
            
            result = await service.process_telegram_media_group(media_files)
            
            assert len(result) == 2
            assert result[0] == b'image1'
            assert result[1] == b'image2'
            assert mock_download.call_count == 2


class TestHelperFunctions:
    """Тесты для вспомогательных функций."""
    
    @pytest.fixture
    def sample_jpeg_data(self):
        """Создает тестовое JPEG изображение."""
        img = Image.new('RGB', (100, 100), color='red')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG')
        return buffer.getvalue()
    
    def test_create_vision_service_without_s3(self):
        """Тест создания VisionService без S3."""
        service = create_vision_service()
        assert isinstance(service, VisionService)
        assert service.s3_client is None
    
    @pytest.mark.asyncio
    async def test_process_image_for_vision_api(self, sample_jpeg_data):
        """Тест быстрой обработки изображения для vision API."""
        result = await process_image_for_vision_api(
            sample_jpeg_data,
            create_thumbnail=True
        )
        
        assert 'base64_url' in result
        assert 'info' in result
        assert 'thumbnail_base64' in result
        assert 'was_compressed' in result
        
        assert isinstance(result['info'], ImageInfo)
        assert result['base64_url'].startswith('data:image/')
        assert result['thumbnail_base64'].startswith('data:image/jpeg;base64,')
        assert isinstance(result['was_compressed'], bool)


class TestErrorHandling:
    """Тесты для обработки ошибок."""
    
    def test_vision_error_inheritance(self):
        """Тест иерархии ошибок."""
        assert issubclass(ImageFormatError, VisionError)
        assert issubclass(ImageSizeError, VisionError)
        assert issubclass(TelegramError, VisionError)
    
    def test_custom_error_messages(self):
        """Тест пользовательских сообщений об ошибках."""
        try:
            raise ImageFormatError("Неподдерживаемый формат")
        except ImageFormatError as e:
            assert str(e) == "Неподдерживаемый формат"
        
        try:
            raise ImageSizeError("Слишком большой файл")
        except ImageSizeError as e:
            assert str(e) == "Слишком большой файл"
        
        try:
            raise TelegramError("Ошибка API")
        except TelegramError as e:
            assert str(e) == "Ошибка API"


class TestConstants:
    """Тесты для констант и конфигурации."""
    
    def test_supported_formats(self):
        """Тест поддерживаемых форматов."""
        expected_formats = {'JPEG', 'PNG', 'GIF', 'WEBP', 'BMP'}
        assert SUPPORTED_FORMATS == expected_formats
    
    def test_max_image_size(self):
        """Тест максимального размера изображения."""
        assert MAX_IMAGE_SIZE_MB == 20
        assert isinstance(MAX_IMAGE_SIZE_MB, int)


class TestVisionPerformance:
    """Performance тесты для vision утилит."""
    
    @pytest.fixture
    def large_images(self):
        """Создает набор больших изображений для performance тестов."""
        images = {}
        
        # Маленькое изображение (baseline)
        small_img = Image.new('RGB', (200, 200), color='red')
        small_buffer = io.BytesIO()
        small_img.save(small_buffer, format='JPEG', quality=85)
        images['small'] = small_buffer.getvalue()
        
        # Среднее изображение
        medium_img = Image.new('RGB', (1024, 768), color='green')
        medium_buffer = io.BytesIO()
        medium_img.save(medium_buffer, format='JPEG', quality=90)
        images['medium'] = medium_buffer.getvalue()
        
        # Большое изображение
        large_img = Image.new('RGB', (4000, 3000), color='blue')
        large_buffer = io.BytesIO()
        large_img.save(large_buffer, format='JPEG', quality=95)
        images['large'] = large_buffer.getvalue()
        
        # Очень большое изображение
        xlarge_img = Image.new('RGB', (8000, 6000), color='purple')
        xlarge_buffer = io.BytesIO()
        xlarge_img.save(xlarge_buffer, format='JPEG', quality=100)
        images['xlarge'] = xlarge_buffer.getvalue()
        
        return images
    
    @pytest.mark.asyncio
    async def test_compression_performance_by_size(self, large_images):
        """Тест производительности сжатия для изображений разных размеров."""
        import time
        
        vision_service = VisionService()
        performance_results = {}
        
        try:
            for size_name, image_data in large_images.items():
                start_time = time.time()
                
                # Выполняем сжатие
                result = vision_service.compress_image_if_needed(
                    image_data,
                    max_size=2 * 1024 * 1024  # 2MB лимит
                )
                
                end_time = time.time()
                processing_time = end_time - start_time
                
                performance_results[size_name] = {
                    'original_size': len(image_data),
                    'compressed_size': result.size_bytes,
                    'processing_time': processing_time,
                    'was_compressed': result.was_compressed,
                    'compression_ratio': result.size_bytes / len(image_data) if result.was_compressed else 1.0
                }
            
            # Логируем результаты
            print(f"\n📊 Performance сжатия изображений:")
            for size_name, stats in performance_results.items():
                print(f"  {size_name:8s}: {stats['original_size']:8d} → {stats['compressed_size']:8d} bytes, "
                      f"{stats['processing_time']:.3f}s, ratio: {stats['compression_ratio']:.2f}")
            
            # Проверяем что время обработки разумное
            for size_name, stats in performance_results.items():
                assert stats['processing_time'] < 10.0, f"Слишком долгая обработка {size_name}: {stats['processing_time']:.3f}s"
            
            # Большие изображения должны сжиматься быстрее чем за 5 секунд
            if 'xlarge' in performance_results:
                assert performance_results['xlarge']['processing_time'] < 5.0
                
        finally:
            await vision_service.close()
    
    @pytest.mark.asyncio
    async def test_multiple_images_batch_performance(self, large_images):
        """Тест производительности при обработке множественных изображений."""
        import time
        
        vision_service = VisionService()
        
        # Создаем батч из 5 средних изображений
        batch_images = [large_images['medium']] * 5
        
        try:
            start_time = time.time()
            
            # Обрабатываем все изображения
            base64_results = vision_service.convert_telegram_images_to_base64(batch_images)
            
            end_time = time.time()
            total_time = end_time - start_time
            
            avg_time_per_image = total_time / len(batch_images)
            
            print(f"\n📊 Batch обработка {len(batch_images)} изображений:")
            print(f"  Общее время: {total_time:.3f}s")
            print(f"  Время на изображение: {avg_time_per_image:.3f}s")
            print(f"  Успешно обработано: {len(base64_results)}/{len(batch_images)}")
            
            # Проверяем производительность
            assert len(base64_results) == len(batch_images), "Не все изображения обработаны"
            assert total_time < 15.0, f"Слишком долгая batch обработка: {total_time:.3f}s"
            assert avg_time_per_image < 5.0, f"Слишком долго на изображение: {avg_time_per_image:.3f}s"
            
        finally:
            await vision_service.close()
    
    def test_memory_usage_during_processing(self, large_images):
        """Тест использования памяти при обработке изображений."""
        import psutil
        import os
        
        vision_service = VisionService()
        process = psutil.Process(os.getpid())
        
        # Базовое использование памяти
        initial_memory = process.memory_info().rss / (1024 * 1024)  # MB
        
        try:
            # Обрабатываем большое изображение
            large_image = large_images['xlarge']
            
            # Измеряем память во время обработки
            result = vision_service.compress_image_if_needed(large_image)
            base64_result = vision_service.encode_image_to_base64(result.data)
            
            peak_memory = process.memory_info().rss / (1024 * 1024)  # MB
            memory_increase = peak_memory - initial_memory
            
            print(f"\n💾 Использование памяти:")
            print(f"  Базовое: {initial_memory:.1f} MB")
            print(f"  Пиковое: {peak_memory:.1f} MB")
            print(f"  Увеличение: {memory_increase:.1f} MB")
            print(f"  Размер изображения: {len(large_image) / (1024*1024):.1f} MB")
            
            # Проверяем что увеличение памяти разумное (не более 500MB)
            assert memory_increase < 500, f"Слишком большое увеличение памяти: {memory_increase:.1f} MB"
            
        finally:
            # Принудительная очистка
            del large_image
            del result
            del base64_result
    
    @pytest.mark.asyncio
    async def test_concurrent_processing_performance(self, large_images):
        """Тест производительности при параллельной обработке."""
        import time
        
        # Создаем несколько сервисов для симуляции конкурентной обработки
        services = [VisionService() for _ in range(3)]
        
        try:
            async def process_image(service, image_data, image_name):
                start_time = time.time()
                try:
                    result = service.compress_image_if_needed(image_data)
                    base64_result = service.encode_image_to_base64(result.data)
                    end_time = time.time()
                    return {
                        'name': image_name,
                        'success': True,
                        'time': end_time - start_time,
                        'size': len(base64_result)
                    }
                except Exception as e:
                    end_time = time.time()
                    return {
                        'name': image_name,
                        'success': False,
                        'time': end_time - start_time,
                        'error': str(e)
                    }
            
            # Запускаем параллельную обработку
            tasks = []
            for i, (service, (size_name, image_data)) in enumerate(zip(services, large_images.items())):
                task = asyncio.create_task(
                    process_image(service, image_data, f"{size_name}_{i}")
                )
                tasks.append(task)
            
            start_time = time.time()
            results = await asyncio.gather(*tasks)
            total_time = time.time() - start_time
            
            successful_results = [r for r in results if r['success']]
            
            print(f"\n⚡ Конкурентная обработка:")
            print(f"  Общее время: {total_time:.3f}s")
            print(f"  Успешных: {len(successful_results)}/{len(results)}")
            for result in results:
                status = "✅" if result['success'] else "❌"
                print(f"  {status} {result['name']}: {result['time']:.3f}s")
            
            # Проверяем результаты
            assert len(successful_results) >= 2, "Минимум 2 изображения должны обработаться успешно"
            assert total_time < 20.0, f"Слишком долгая конкурентная обработка: {total_time:.3f}s"
            
        finally:
            for service in services:
                await service.close()
    
    def test_thumbnail_generation_performance(self, large_images):
        """Тест производительности создания превью."""
        import time
        
        performance_results = {}
        
        for size_name, image_data in large_images.items():
            start_time = time.time()
            
            try:
                thumbnail = create_image_thumbnail(image_data, 256, 256)
                end_time = time.time()
                
                performance_results[size_name] = {
                    'original_size': len(image_data),
                    'thumbnail_size': len(thumbnail),
                    'processing_time': end_time - start_time,
                    'success': True
                }
            except Exception as e:
                end_time = time.time()
                performance_results[size_name] = {
                    'original_size': len(image_data),
                    'processing_time': end_time - start_time,
                    'success': False,
                    'error': str(e)
                }
        
        print(f"\n🖼️ Performance создания превью:")
        for size_name, stats in performance_results.items():
            if stats['success']:
                ratio = stats['thumbnail_size'] / stats['original_size']
                print(f"  {size_name:8s}: {stats['processing_time']:.3f}s, "
                      f"размер: {stats['original_size']//1024}KB → {stats['thumbnail_size']//1024}KB "
                      f"({ratio:.2f})")
            else:
                print(f"  {size_name:8s}: FAILED in {stats['processing_time']:.3f}s - {stats.get('error', '')}")
        
        # Все превью должны создаваться быстро
        for stats in performance_results.values():
            if stats['success']:
                assert stats['processing_time'] < 3.0, "Превью создается слишком долго"


class TestVisionLoadTesting:
    """Нагрузочные тесты для vision функций."""
    
    @pytest.mark.asyncio
    async def test_stress_multiple_concurrent_requests(self):
        """Стресс-тест с множественными конкурентными запросами."""
        import time
        
        # Создаем тестовое изображение
        img = Image.new('RGB', (800, 600), color='orange')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=85)
        test_image = buffer.getvalue()
        
        async def process_single_request(request_id):
            service = VisionService()
            try:
                start_time = time.time()
                result = await process_image_for_vision_api(test_image, create_thumbnail=True)
                end_time = time.time()
                
                return {
                    'id': request_id,
                    'success': True,
                    'time': end_time - start_time,
                    'result_size': len(result['base64_url'])
                }
            except Exception as e:
                return {
                    'id': request_id,
                    'success': False,
                    'error': str(e),
                    'time': time.time() - start_time if 'start_time' in locals() else 0
                }
            finally:
                await service.close()
        
        # Запускаем 10 параллельных запросов
        num_requests = 10
        start_time = time.time()
        
        tasks = [process_single_request(i) for i in range(num_requests)]
        results = await asyncio.gather(*tasks)
        
        total_time = time.time() - start_time
        successful = [r for r in results if r['success']]
        
        print(f"\n🔥 Стресс-тест ({num_requests} запросов):")
        print(f"  Общее время: {total_time:.3f}s")
        print(f"  Успешных: {len(successful)}/{num_requests}")
        print(f"  Среднее время на запрос: {sum(r['time'] for r in successful)/len(successful):.3f}s")
        
        if len(successful) < num_requests:
            failed = [r for r in results if not r['success']]
            print(f"  Ошибки: {[r['error'] for r in failed[:3]]}")
        
        # Проверяем результаты стресс-теста
        assert len(successful) >= num_requests * 0.8, "Менее 80% запросов завершились успешно"
        assert total_time < 60.0, "Стресс-тест занял слишком много времени"
    
    @pytest.mark.asyncio
    async def test_memory_leak_detection(self):
        """Тест обнаружения утечек памяти при многократной обработке."""
        import psutil
        import os
        
        # Создаем тестовое изображение
        img = Image.new('RGB', (1000, 800), color='cyan')
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=90)
        test_image = buffer.getvalue()
        
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / (1024 * 1024)  # MB
        
        # Выполняем множественную обработку
        num_iterations = 20
        memory_samples = [initial_memory]
        
        service = VisionService()
        try:
            for i in range(num_iterations):
                # Обрабатываем изображение
                result = service.compress_image_if_needed(test_image)
                base64_result = service.encode_image_to_base64(result.data)
                
                # Принудительно удаляем результаты
                del result, base64_result
                
                # Замеряем память каждые 5 итераций
                if i % 5 == 0:
                    current_memory = process.memory_info().rss / (1024 * 1024)
                    memory_samples.append(current_memory)
                    
        finally:
            await service.close()
        
        final_memory = process.memory_info().rss / (1024 * 1024)
        memory_growth = final_memory - initial_memory
        
        print(f"\n🕵️ Обнаружение утечек памяти ({num_iterations} итераций):")
        print(f"  Начальная память: {initial_memory:.1f} MB")
        print(f"  Финальная память: {final_memory:.1f} MB")
        print(f"  Рост памяти: {memory_growth:.1f} MB")
        print(f"  Образцы: {[f'{m:.1f}' for m in memory_samples]}")
        
        # Проверяем что рост памяти не критичный (менее 100MB)
        assert memory_growth < 100, f"Подозрение на утечку памяти: рост {memory_growth:.1f} MB"


if __name__ == "__main__":
    pytest.main([__file__])