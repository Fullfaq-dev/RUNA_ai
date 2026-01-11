-- Migration: Add personalization fields to users table  
-- Date: 2025-11-14
-- Description: Adds fields for user personalization functionality used in mem0 settings

-- Add personalization fields to users table
ALTER TABLE users 
ADD COLUMN enable_personalization BOOLEAN DEFAULT FALSE;

ALTER TABLE users 
ADD COLUMN ai_personality VARCHAR(50) DEFAULT 'Дружелюбный';

ALTER TABLE users 
ADD COLUMN user_nickname VARCHAR(255) NULL;

ALTER TABLE users 
ADD COLUMN user_profession VARCHAR(255) NULL;

ALTER TABLE users 
ADD COLUMN user_details TEXT NULL;

-- Add comments for documentation
COMMENT ON COLUMN users.enable_personalization IS 'Enables AI personalization features';
COMMENT ON COLUMN users.ai_personality IS 'AI personality setting (Дружелюбный, Профессиональный, etc.)';
COMMENT ON COLUMN users.user_nickname IS 'User nickname for personalization';
COMMENT ON COLUMN users.user_profession IS 'User profession for context';
COMMENT ON COLUMN users.user_details IS 'Additional user details for AI personalization';