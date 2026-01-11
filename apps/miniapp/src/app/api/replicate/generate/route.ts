import { NextResponse } from 'next/server';

export async function POST(request: Request) {
  try {
    const { prompt, image, mode = 'txt2video', model: modelId = 'veo-3', settings = {} } = await request.json();

    if (!prompt) {
      return NextResponse.json(
        { error: 'Missing required field: prompt' },
        { status: 400 }
      );
    }

    // Extract session info from headers or generate
    const userAgent = request.headers.get('user-agent') || 'unknown'
    const sessionId = `session-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
    
    // TODO: Get actual user ID from JWT token
    const userId = 'temp-user-id' // In production, extract from auth token
    
    // Generate prediction ID
    const predictionId = `miniapp-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`

    // Determine API base URL
    // If running in Docker/Server-side, use internal service name if available, otherwise fallback
    const apiBaseUrl = process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_BASE_URL || 'http://api:8000';
    
    console.log(`Calling API bridge at: ${apiBaseUrl}/api/miniapp/video/generate`);
    
    const authHeader = request.headers.get('authorization');
    console.log(`Auth header present: ${!!authHeader}, length: ${authHeader?.length || 0}`);

    // Call our enhanced API bridge
    const apiResponse = await fetch(`${apiBaseUrl}/api/miniapp/video/generate`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': authHeader || '',
      },
      body: JSON.stringify({
        prompt,
        model_id: modelId,
        mode,
        settings,
        session_id: sessionId,
        input_image_base64: image
      })
    })

    if (!apiResponse.ok) {
      const errorData = await apiResponse.json()
      throw new Error(errorData.error || 'Failed to start generation')
    }

    const result = await apiResponse.json()

    console.log(`Video generation queued via RabbitMQ: ${result.prediction_id}`)

    return NextResponse.json({
      id: result.prediction_id,
      status: 'queued',
      queue_position: result.queue_position,
      estimated_wait_time: result.estimated_wait_time_seconds,
      message: result.message
    }, { status: 201 });

  } catch (error: unknown) {
    console.error("Video generation error:", error);
    const errorMessage = error instanceof Error ? error.message : 'Failed to start generation'
    return NextResponse.json(
      { error: errorMessage },
      { status: 500 }
    );
  }
}