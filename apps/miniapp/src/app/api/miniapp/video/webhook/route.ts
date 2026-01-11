import { NextRequest, NextResponse } from 'next/server'
import crypto from 'crypto'

// Rate limiting for webhooks
const webhookRateLimit = new Map<string, { count: number, window: number }>()

function checkWebhookRateLimit(ip: string, maxRequests = 100, windowMs = 60000): boolean {
  const now = Date.now()
  const key = `webhook:${ip}`
  const current = webhookRateLimit.get(key)
  
  if (!current || now - current.window > windowMs) {
    webhookRateLimit.set(key, { count: 1, window: now })
    return true
  }
  
  if (current.count >= maxRequests) {
    return false
  }
  
  current.count++
  return true
}

function verifyReplicateWebhook(
  payload: string,
  signature: string | null,
  secret: string
): boolean {
  if (!signature || !secret) {
    console.warn('Missing signature or secret for webhook verification')
    return false
  }
  
  const expectedSignature = crypto
    .createHmac('sha256', secret)
    .update(payload, 'utf8')
    .digest('hex')
  
  const providedSignature = signature.replace('sha256=', '')
  
  // Fix TypeScript error with Buffer comparison
  try {
    const expectedBuffer = new Uint8Array(Buffer.from(expectedSignature, 'hex'))
    const providedBuffer = new Uint8Array(Buffer.from(providedSignature, 'hex'))
    
    if (expectedBuffer.length !== providedBuffer.length) {
      return false
    }
    
    for (let i = 0; i < expectedBuffer.length; i++) {
      if (expectedBuffer[i] !== providedBuffer[i]) {
        return false
      }
    }
    
    return true
  } catch (error) {
    console.error('Webhook signature verification error:', error)
    return false
  }
}

function extractClientIP(request: NextRequest): string {
  const forwardedFor = request.headers.get('x-forwarded-for')
  if (forwardedFor) {
    return forwardedFor.split(',')[0].trim()
  }
  
  const realIP = request.headers.get('x-real-ip')
  if (realIP) {
    return realIP
  }
  
  // Fix: NextRequest doesn't have ip property
  return '127.0.0.1'
}

function calculateProgressFromLogs(logs?: string): number {
  if (!logs) return 0
  
  const logLines = logs.split('\n')
  let progress = 0
  
  for (const line of logLines) {
    // Look for percentage indicators
    const percentMatch = line.match(/(\d+)%/)
    if (percentMatch) {
      progress = Math.max(progress, parseInt(percentMatch[1]))
    }
    
    // Look for step indicators
    const stepMatch = line.match(/step (\d+)\/(\d+)/i)
    if (stepMatch) {
      const current = parseInt(stepMatch[1])
      const total = parseInt(stepMatch[2])
      progress = Math.max(progress, Math.round((current / total) * 100))
    }
    
    // Look for common progress keywords
    if (line.includes('Starting')) progress = Math.max(progress, 5)
    if (line.includes('Processing')) progress = Math.max(progress, 20)
    if (line.includes('Rendering')) progress = Math.max(progress, 60)
    if (line.includes('Finalizing')) progress = Math.max(progress, 90)
  }
  
  return Math.min(progress, 99) // Cap at 99% until actual completion
}

export async function POST(request: NextRequest) {
  try {
    // Rate limiting
    const clientIP = extractClientIP(request)
    if (!checkWebhookRateLimit(clientIP)) {
      console.warn(`Webhook rate limit exceeded for IP: ${clientIP}`)
      return NextResponse.json({ error: 'Rate limit exceeded' }, { status: 429 })
    }
    
    const signature = request.headers.get('replicate-signature')
    const payload = await request.text()
    
    // Verify webhook signature for security
    if (process.env.REPLICATE_WEBHOOK_SECRET && 
        !verifyReplicateWebhook(payload, signature, process.env.REPLICATE_WEBHOOK_SECRET)) {
      console.error('Invalid webhook signature from IP:', clientIP)
      return NextResponse.json({ error: 'Invalid signature' }, { status: 401 })
    }

    let data
    try {
      data = JSON.parse(payload)
    } catch (parseError) {
      console.error('Invalid JSON in webhook payload:', parseError)
      return NextResponse.json({ error: 'Invalid JSON' }, { status: 400 })
    }

    const { id: replicatePredictionId, status, output, error, logs } = data
    
    if (!replicatePredictionId) {
      console.error('Missing prediction ID in webhook')
      return NextResponse.json({ error: 'Missing prediction ID' }, { status: 400 })
    }

    console.log(`Received Replicate webhook for prediction ${replicatePredictionId}: ${status}`)

    // Calculate progress before other operations
    const progress = status === 'succeeded' ? 100 :
                    status === 'failed' ? 0 :
                    calculateProgressFromLogs(logs)

    const updateData = {
      status,
      progress,
      replicate_prediction_id: replicatePredictionId,
      timestamp: new Date().toISOString(),
      ...(output && { output_video_url: Array.isArray(output) ? output[0] : output }),
      ...(error && { error_message: error }),
      ...(logs && { generation_metadata: { logs } })
    }

    // First, find our internal prediction_id by replicate_prediction_id
    let miniappPredictionId = null
    let userId = 'unknown'
    
    try {
      const findResponse = await fetch(
        `${process.env.API_INTERNAL_URL || 'http://api:8000'}/api/miniapp/video/find-by-replicate-id/${replicatePredictionId}`,
        {
          headers: {
            'Content-Type': 'application/json',
          }
        }
      )
      
      if (findResponse.ok) {
        const findResult = await findResponse.json()
        miniappPredictionId = findResult.prediction_id
        // Use tg_id if available (matches client SSE connection), otherwise fallback to user_id (UUID)
        userId = findResult.tg_id || findResult.user_id || 'unknown'
        console.log(`Found miniapp prediction ${miniappPredictionId} for Replicate ID ${replicatePredictionId}, user: ${userId}`)
      } else {
        console.warn(`Could not find miniapp prediction for Replicate ID ${replicatePredictionId}`)
      }
    } catch (findError) {
      console.error('Error finding miniapp prediction:', findError)
    }
    
    // If we found the prediction, update it
    if (miniappPredictionId) {
      // Call our Python API to update prediction
      try {
        const apiResponse = await fetch(
          `${process.env.API_INTERNAL_URL || 'http://api:8000'}/api/miniapp/video/internal/update-status`,
          {
            method: 'PATCH',
            headers: {
              'Content-Type': 'application/json',
            },
            body: JSON.stringify({
              prediction_id: miniappPredictionId,
              ...updateData
            })
          }
        )

        if (!apiResponse.ok) {
          const errorData = await apiResponse.text()
          throw new Error(`API update failed: ${errorData}`)
        }

        const apiResult = await apiResponse.json()
        console.log(`Updated prediction via API:`, apiResult)

      } catch (apiError) {
        console.error('Failed to update prediction via API:', apiError)
      }
    }

    // Broadcast real-time update via SSE endpoint
    let broadcastCount = 0
    
    try {
      // If status is 'succeeded', we broadcast 'processing' instead
      // This is because the backend worker needs to download the video and extract the thumbnail
      // The worker will broadcast the final 'succeeded' status with the thumbnail URL
      const broadcastStatus = status === 'succeeded' ? 'processing' : status
      const broadcastProgress = status === 'succeeded' ? 99 : progress

      // Call SSE broadcast endpoint to notify connected clients
      const broadcastResponse = await fetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/api/miniapp/video/events`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            user_id: userId,
            session_id: null,
            data: {
              replicate_prediction_id: replicatePredictionId,
              ...updateData,
              status: broadcastStatus,
              progress: broadcastProgress
            }
          })
        }
      )

      if (broadcastResponse.ok) {
        const broadcastResult = await broadcastResponse.json()
        broadcastCount = broadcastResult.broadcasts_sent || 0
        console.log(`Broadcasted ${broadcastStatus} (orig: ${status}) update for ${replicatePredictionId} to ${broadcastCount} SSE connections`)
      } else {
        console.warn('Failed to broadcast SSE update:', await broadcastResponse.text())
      }
      
    } catch (broadcastError) {
      console.error('Error broadcasting SSE update:', broadcastError)
    }

    return NextResponse.json({ 
      success: true, 
      replicate_prediction_id: replicatePredictionId,
      status,
      broadcasts_sent: broadcastCount,
      api_update: 'attempted'
    })

  } catch (error) {
    console.error('MiniApp webhook processing error:', error)
    return NextResponse.json(
      { error: 'Internal server error' }, 
      { status: 500 }
    )
  }
}