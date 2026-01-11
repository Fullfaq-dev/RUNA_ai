#!/bin/bash
# Диагностика 502 Bad Gateway для webhook endpoint

echo "=== 1. Проверка статуса контейнеров ==="
docker compose ps

echo -e "\n=== 2. Проверка API контейнера ==="
docker compose logs api | tail -20

echo -e "\n=== 3. Проверка здоровья API ==="
curl -s http://localhost:8000/healthz || echo "API недоступен на порту 8000"

echo -e "\n=== 4. Проверка через nginx ==="
curl -s https://mitaiapp.ru/healthz || echo "API недоступен через nginx"

echo -e "\n=== 5. Проверка портов API ==="
docker compose port api 8000

echo -e "\n=== 6. Тест webhook endpoint напрямую ==="
curl -X POST http://localhost:8000/api/replicate/webhook/flux \
  -H "Content-Type: application/json" \
  -d '{"id":"test","status":"succeeded","output":["test.png"]}' 2>&1

echo -e "\n=== 7. Проверка логов nginx ==="
docker compose logs nginx | tail -20

