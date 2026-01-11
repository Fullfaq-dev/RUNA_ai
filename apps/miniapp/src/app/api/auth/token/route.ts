import { NextRequest, NextResponse } from 'next/server'

export async function POST(request: NextRequest) {
  try {
    const body = await request.text()
    // Use internal Docker network URL if available, otherwise fallback to public URL
    const apiBaseUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
    const fastApiUrl = `${apiBaseUrl}/api/auth/token`
    
    console.log(`API Route: proxying POST /api/auth/token to FastAPI at ${fastApiUrl}`)
    const response = await fetch(fastApiUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'ngrok-skip-browser-warning': 'true',
      },
      body,
    })
    
    if (!response.ok) {
      const errorText = await response.text()
      console.error('FastAPI error:', response.status, errorText)
      return NextResponse.json(
        { error: 'Token auth failed', details: errorText },
        { status: response.status }
      )
    }

    const data = await response.json()
    console.log('Token auth response status:', response.status)
    return NextResponse.json(data, { status: response.status })
  } catch (error) {
    console.error('Token auth API Route error:', error)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const errorMessage = (error as any)?.message || String(error)
    return NextResponse.json({ error: 'Token auth proxy failed', details: errorMessage }, { status: 500 })
  }
}