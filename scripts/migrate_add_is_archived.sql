-- Добавление поля is_archived в таблицу dialogs
ALTER TABLE dialogs ADD COLUMN IF NOT EXISTS is_archived BOOLEAN DEFAULT FALSE;

-- Создание индекса для фильтрации по is_archived
CREATE INDEX IF NOT EXISTS idx_dialogs_user_archived ON dialogs(user_id, is_archived);

-- Обновляем все существующие диалоги как неархивированные
UPDATE dialogs SET is_archived = FALSE WHERE is_archived IS NULL;