import { NextRequest } from 'next/server';

// Store active SSE connections
const connections = new Map<string, {
  controller: ReadableStreamDefaultController<Uint8Array>
  userId: string
  sessionId: string
  lastPing: number
  heartbeatId?: ReturnType<typeof setInterval>
}>()

// Cleanup stale connections every 30 seconds
setInterval(() => {
  const now = Date.now()
  for (const [connectionId, conn] of connections.entries()) {
    if (now - conn.lastPing > 65000) { // 65s timeout
      try {
        conn.controller.close()
      } catch {
        // Ignore close errors
      }
      if (conn.heartbeatId) clearInterval(conn.heartbeatId)
      connections.delete(connectionId)
      console.log(`Cleaned up stale SSE connection: ${connectionId}`)
    }
  }
}, 30000)

export async function GET(request: NextRequest) {
  const searchParams = request.nextUrl.searchParams
  const userId = searchParams.get('userId')
  const sessionId = searchParams.get('sessionId') || 'default'
  
  if (!userId) {
    return new Response('Missing userId', { status: 400 })
  }

  const connectionId = `${userId}-${sessionId}-${Date.now()}`
  
  // Create SSE stream
  const stream = new ReadableStream({
    start(controller) {
      // Store connection
      connections.set(connectionId, {
        controller,
        userId,
        sessionId,
        lastPing: Date.now()
      })
      
      // Send initial connection message
      const initMessage = `data: ${JSON.stringify({
        type: 'connected',
        connectionId,
        timestamp: new Date().toISOString()
      })}\n\n`
      
      controller.enqueue(new TextEncoder().encode(initMessage))
      
      console.log(`SSE connection established: ${connectionId}`)
      
      // Send heartbeat every 30 seconds
      const heartbeat = setInterval(() => {
        // Stop if connection is no longer active
        if (!connections.has(connectionId)) {
          clearInterval(heartbeat)
          return
        }

        try {
          const heartbeatMessage = `data: ${JSON.stringify({
            type: 'heartbeat',
            timestamp: new Date().toISOString()
          })}\n\n`
          
          controller.enqueue(new TextEncoder().encode(heartbeatMessage))
          
          // Update last ping
          const conn = connections.get(connectionId)
          if (conn) {
            conn.lastPing = Date.now()
          }
        } catch (error) {
          clearInterval(heartbeat)
          connections.delete(connectionId)
          console.log(`SSE Connection ${connectionId} closed due to error:`, error)
        }
      }, 30000)

      // Update connection with heartbeat ID
      const conn = connections.get(connectionId)
      if (conn) {
        conn.heartbeatId = heartbeat
      }
    },
    
    cancel() {
      const conn = connections.get(connectionId)
      if (conn?.heartbeatId) clearInterval(conn.heartbeatId)
      connections.delete(connectionId)
      console.log(`SSE connection closed: ${connectionId}`)
    }
  })

  return new Response(stream, {
    headers: {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache',
      'Connection': 'keep-alive',
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Headers': 'Cache-Control',
    },
  })
}

// Broadcast function for worker calls
export async function POST(request: NextRequest) {
  try {
    const { user_id, session_id, data } = await request.json()
    
    console.log(`📨 POST broadcast received: user_id=${user_id}, session_id=${session_id}`)
    console.log(`📊 Total active SSE connections: ${connections.size}`)
    
    // Log all connections for debugging
    for (const [connId, conn] of connections.entries()) {
      console.log(`  🔗 Connection: ${connId}, userId=${conn.userId}, sessionId=${conn.sessionId}`)
    }
    
    let sentCount = 0
    
    // Broadcast to user connections
    for (const [connectionId, conn] of connections.entries()) {
      console.log(`🔍 Checking connection ${connectionId}: conn.userId=${conn.userId} vs user_id=${user_id}, conn.sessionId=${conn.sessionId} vs session_id=${session_id}`)
      
      if (conn.userId === user_id || (session_id && conn.sessionId === session_id)) {
        console.log(`✅ Match found! Sending to connection ${connectionId}`)
        try {
          const message = `data: ${JSON.stringify({
            type: 'video_update',
            data: {
              ...data,
              estimatedCostCents: data.estimated_cost_cents,
              actualCostCents: data.actual_cost_cents
            },
            timestamp: new Date().toISOString()
          })}\n\n`
          
          conn.controller.enqueue(new TextEncoder().encode(message))
          sentCount++
        } catch (error) {
          console.error(`Failed to send to connection ${connectionId}:`, error)
          if (conn.heartbeatId) clearInterval(conn.heartbeatId)
          connections.delete(connectionId)
        }
      }
    }
    
    console.log(`📡 Broadcasted video update to ${sentCount} SSE connections for user ${user_id}`)
    
    return new Response(JSON.stringify({ 
      success: true, 
      broadcasts_sent: sentCount 
    }))
    
  } catch (error) {
    console.error('SSE broadcast error:', error)
    return new Response('Internal server error', { status: 500 })
  }
}