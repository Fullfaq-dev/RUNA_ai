import { NextResponse } from 'next/server';

export async function POST(request: Request) {
  try {
    const body = await request.json();
    const { user_id, session_id, data } = body;

    if (!user_id || !data) {
      return NextResponse.json(
        { error: 'Missing required fields: user_id, data' },
        { status: 400 }
      );
    }

    console.log(`📡 Received internal broadcast request for user ${user_id}, session ${session_id}`);
    console.log(`📡 Broadcast data:`, JSON.stringify(data, null, 2));

    // Forward to the main SSE broadcast endpoint
    // This endpoint is responsible for distributing the event to connected clients
    // NOTE: We must use the local Next.js URL, not the external API URL
    const appPort = process.env.PORT || '3000';
    // Use 127.0.0.1 to avoid potential localhost resolution issues in some container environments
    const apiBaseUrl = `http://127.0.0.1:${appPort}`;
    
    console.log(`📡 Forwarding to SSE endpoint: ${apiBaseUrl}/api/miniapp/video/events`);
    
    try {
      const broadcastResponse = await fetch(`${apiBaseUrl}/api/miniapp/video/events`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          // Add internal secret if needed for security
        },
        body: JSON.stringify({
          type: 'broadcast',
          user_id,
          session_id,
          data: data // Fix: pass data as 'data' not 'payload' to match events route expectation
        })
      });

      if (!broadcastResponse.ok) {
        const errorText = await broadcastResponse.text();
        console.error(`❌ Failed to forward broadcast to SSE endpoint: ${broadcastResponse.status}`, errorText);
        return NextResponse.json(
          { error: 'Failed to forward broadcast', details: errorText },
          { status: 502 }
        );
      }

      const result = await broadcastResponse.json();
      console.log(`✅ Broadcast forwarded successfully:`, result);
      return NextResponse.json(result);

    } catch (fetchError) {
      console.error('Error forwarding broadcast:', fetchError);
      // Log more details if available
      if (fetchError instanceof Error) {
        console.error('Error details:', fetchError.message, fetchError.stack);
        if ('cause' in fetchError) {
           // eslint-disable-next-line @typescript-eslint/no-explicit-any
           console.error('Error cause:', (fetchError as any).cause);
        }
      }
      return NextResponse.json(
        { error: 'Error forwarding broadcast', details: String(fetchError) },
        { status: 500 }
      );
    }

  } catch (error) {
    console.error('Internal broadcast error:', error);
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    );
  }
}