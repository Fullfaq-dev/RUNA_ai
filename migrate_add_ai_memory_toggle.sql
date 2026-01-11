-- Migration: Add ai_memory toggle field to users table
ALTER TABLE users ADD COLUMN ai_memory BOOLEAN DEFAULT FALSE;

-- Ensure existing users have memory disabled by default
UPDATE users SET ai_memory = FALSE WHERE ai_memory IS NULL;