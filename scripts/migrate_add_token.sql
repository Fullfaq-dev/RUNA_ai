-- Добавление поля token в таблицу users
ALTER TABLE users ADD COLUMN IF NOT EXISTS token VARCHAR(64) UNIQUE;

-- Создание индекса для быстрого поиска по токену
CREATE INDEX IF NOT EXISTS idx_users_token ON users(token);

-- Генерация токенов для существующих пользователей (будет выполнено в Python скрипте)

