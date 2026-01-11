-- Миграция для добавления UTM полей в систему
-- Дата: 2025-11-13
-- Описание: Добавление UTM полей к модели User и создание модели UserAttribution

-- 1. Добавляем UTM поля к таблице users
ALTER TABLE users ADD COLUMN IF NOT EXISTS utm_source VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS utm_medium VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS utm_campaign VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS utm_term VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS utm_content VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS utm_timestamp TIMESTAMPTZ;
ALTER TABLE users ADD COLUMN IF NOT EXISTS referrer_url TEXT;

-- 2. Создаем таблицу для хранения истории UTM атрибуций
CREATE TABLE IF NOT EXISTS user_attribution (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    -- UTM данные
    utm_source VARCHAR(255),
    utm_medium VARCHAR(255),
    utm_campaign VARCHAR(255),
    utm_term VARCHAR(255),
    utm_content VARCHAR(255),
    
    -- Контекст визита
    visit_timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    session_id VARCHAR(64),
    user_agent TEXT,
    
    -- Результаты
    converted BOOLEAN NOT NULL DEFAULT FALSE,
    conversion_timestamp TIMESTAMPTZ
);

-- 3. Создаем индексы для оптимизации запросов
CREATE INDEX IF NOT EXISTS idx_user_attribution_user_visit ON user_attribution(user_id, visit_timestamp);
CREATE INDEX IF NOT EXISTS idx_user_attribution_utm_source_campaign ON user_attribution(utm_source, utm_campaign);
CREATE INDEX IF NOT EXISTS idx_user_attribution_converted ON user_attribution(converted);

-- 4. Добавляем комментарии к таблице и полям
COMMENT ON TABLE user_attribution IS 'История UTM атрибуций пользователей для маркетинговой аналитики';
COMMENT ON COLUMN user_attribution.utm_source IS 'Источник трафика (например: google, facebook)';
COMMENT ON COLUMN user_attribution.utm_medium IS 'Медиум (например: cpc, organic, social)';
COMMENT ON COLUMN user_attribution.utm_campaign IS 'Название кампании';
COMMENT ON COLUMN user_attribution.utm_term IS 'Ключевое слово';
COMMENT ON COLUMN user_attribution.utm_content IS 'Контент/креатив';
COMMENT ON COLUMN user_attribution.visit_timestamp IS 'Время визита с UTM данными';
COMMENT ON COLUMN user_attribution.session_id IS 'Идентификатор сессии';
COMMENT ON COLUMN user_attribution.converted IS 'Флаг конверсии';
COMMENT ON COLUMN user_attribution.conversion_timestamp IS 'Время конверсии';

-- 5. Добавляем комментарии к новым полям таблицы users
COMMENT ON COLUMN users.utm_source IS 'Первоначальный источник трафика';
COMMENT ON COLUMN users.utm_medium IS 'Первоначальный медиум';
COMMENT ON COLUMN users.utm_campaign IS 'Первоначальная кампания';
COMMENT ON COLUMN users.utm_term IS 'Первоначальное ключевое слово';
COMMENT ON COLUMN users.utm_content IS 'Первоначальный контент';
COMMENT ON COLUMN users.utm_timestamp IS 'Время первого UTM события';
COMMENT ON COLUMN users.referrer_url IS 'URL реферера при регистрации';