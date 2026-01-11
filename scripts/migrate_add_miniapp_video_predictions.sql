-- Migration: Add MiniAppVideoPrediction table for video generation tracking
-- Date: 2024-11-21
-- Description: Adds table for tracking video generation from MiniApp with RabbitMQ integration

-- Create miniapp_video_predictions table
CREATE TABLE IF NOT EXISTS miniapp_video_predictions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    prediction_id VARCHAR(255) UNIQUE NOT NULL,  -- Our internal ID
    replicate_prediction_id VARCHAR(255) UNIQUE,  -- Replicate API ID
    
    -- User context
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    session_id VARCHAR(64),  -- Browser session for recovery
    
    -- Generation parameters  
    prompt TEXT NOT NULL,
    model_id VARCHAR(64) NOT NULL,  -- "veo-3", "openai/sora-2", etc.
    mode VARCHAR(16) DEFAULT 'txt2video',  -- txt2video, img2video  
    settings JSONB,  -- aspect_ratio, duration, quality, etc.
    input_image_s3_key TEXT,  -- For img2video mode
    
    -- Status tracking - compatible with RabbitMQ worker lifecycle
    status VARCHAR(32) DEFAULT 'queued',  -- queued, processing, succeeded, failed, canceled
    progress INTEGER DEFAULT 0,  -- 0-100%
    
    -- Queue integration
    rabbitmq_message_id VARCHAR(255),  -- RabbitMQ message tracking
    queued_at TIMESTAMPTZ DEFAULT NOW(),  
    processing_started_at TIMESTAMPTZ,  -- When worker picked up
    worker_id VARCHAR(64),  -- Which worker is processing
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 3,
    
    -- Results
    output_video_url TEXT,  -- Replicate output URL
    s3_key TEXT,  -- S3 key after downloading
    s3_presigned_url TEXT,  -- Presigned S3 URL for frontend
    error_message TEXT,
    completed_at TIMESTAMPTZ, 
    
    -- Webhook tracking
    webhook_received_at TIMESTAMPTZ,
    webhook_attempts INTEGER DEFAULT 0,
    
    -- Cost tracking
    estimated_cost_cents INTEGER,
    actual_cost_cents INTEGER,
    
    -- Metadata for debugging and analytics
    generation_metadata JSONB,  -- Replicate response metadata
    user_agent TEXT,
    ip_address VARCHAR(45)  -- IPv6 support
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_miniapp_video_predictions_prediction_id ON miniapp_video_predictions(prediction_id);
CREATE INDEX IF NOT EXISTS idx_miniapp_video_predictions_replicate_prediction_id ON miniapp_video_predictions(replicate_prediction_id);
CREATE INDEX IF NOT EXISTS idx_miniapp_video_predictions_user_queued ON miniapp_video_predictions(user_id, queued_at);
CREATE INDEX IF NOT EXISTS idx_miniapp_video_predictions_status_queued ON miniapp_video_predictions(status, queued_at);
CREATE INDEX IF NOT EXISTS idx_miniapp_video_predictions_session_status ON miniapp_video_predictions(session_id, status);
CREATE INDEX IF NOT EXISTS idx_miniapp_video_predictions_worker_status ON miniapp_video_predictions(worker_id, status);
CREATE INDEX IF NOT EXISTS idx_miniapp_video_predictions_webhook ON miniapp_video_predictions(webhook_received_at);
CREATE INDEX IF NOT EXISTS idx_miniapp_video_predictions_rabbit_msg ON miniapp_video_predictions(rabbitmq_message_id);

-- Add foreign key constraint (if users table exists)
-- ALTER TABLE miniapp_video_predictions 
-- ADD CONSTRAINT fk_miniapp_video_predictions_user 
-- FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

COMMENT ON TABLE miniapp_video_predictions IS 'Video generation tracking for MiniApp through RabbitMQ + Replicate API';
COMMENT ON COLUMN miniapp_video_predictions.prediction_id IS 'Our internal prediction ID for tracking';
COMMENT ON COLUMN miniapp_video_predictions.replicate_prediction_id IS 'Replicate API prediction ID for webhooks';
COMMENT ON COLUMN miniapp_video_predictions.session_id IS 'Browser session ID for recovery after disconnect';
COMMENT ON COLUMN miniapp_video_predictions.rabbitmq_message_id IS 'RabbitMQ message ID for queue tracking';
COMMENT ON COLUMN miniapp_video_predictions.worker_id IS 'ID of worker processing this job';