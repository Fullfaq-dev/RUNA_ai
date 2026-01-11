import { NextResponse } from 'next/server';

export async function GET(request: Request) {
  try {
    const { searchParams } = new URL(request.url);
    const id = searchParams.get('id');

    if (!id) {
      return NextResponse.json(
        { error: 'Missing prediction ID' },
        { status: 400 }
      );
    }

    // Call our Python API to get status from database
    // Use internal Docker network URL if available, otherwise fallback to public URL
    // Use 'api' hostname which is the service name in docker-compose
    const baseUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
    
    console.log(`Fetching video status from: ${baseUrl}/api/miniapp/video/status/${id}`);
    
    const authHeader = request.headers.get('authorization');
    if (!authHeader) {
      console.warn('Missing Authorization header in /api/replicate/status request');
    }

    const apiResponse = await fetch(
      `${baseUrl}/api/miniapp/video/status/${id}`,
      {
        headers: {
          'Authorization': authHeader || '',
        }
      }
    );

    if (!apiResponse.ok) {
      if (apiResponse.status === 404) {
        return NextResponse.json(
          { error: 'Prediction not found' },
          { status: 404 }
        );
      }
      
      const errorText = await apiResponse.text()
      throw new Error(`API error: ${errorText}`)
    }

    const prediction = await apiResponse.json();

    // Format response to match old structure for compatibility
    return NextResponse.json({
      id: prediction.prediction_id,
      status: prediction.status,
      output: prediction.output_video_url ? [prediction.output_video_url] : null,
      s3_presigned_url: prediction.s3_presigned_url,
      last_frame_url: prediction.last_frame_url,
      error: prediction.error_message,
      progress: prediction.progress,
      created_at: prediction.created_at,
      completed_at: prediction.completed_at
    });

  } catch (error: unknown) {
    console.error("Video status error:", error);
    const errorMessage = error instanceof Error ? error.message : 'Failed to check status'
    return NextResponse.json(
      { error: errorMessage },
      { status: 500 }
    );
  }
}