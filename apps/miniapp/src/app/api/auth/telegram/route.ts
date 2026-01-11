import { NextRequest, NextResponse } from 'next/server'

export async function POST(request: NextRequest) {
  try {
    const body = await request.text()
    const fastApiUrl = `http://api:8000/api/auth/telegram`
    
    console.log('API Route: proxying POST /api/auth/telegram to FastAPI')
    const response = await fetch(fastApiUrl, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'ngrok-skip-browser-warning': 'true',
      },
      body,
    })
    
    const data = await response.json()
    console.log('Auth response status:', response.status)
    return NextResponse.json(data, { status: response.status })
  } catch (error) {
    console.error('Auth API Route error:', error)
    return NextResponse.json({ error: 'Auth proxy failed' }, { status: 500 })
  }
}