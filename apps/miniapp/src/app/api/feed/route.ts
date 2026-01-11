import { NextRequest, NextResponse } from 'next/server'

export async function GET(request: NextRequest) {
  try {
    const url = new URL(request.url)
    const fastApiUrl = `http://api:8000/api/feed/${url.search}`
    
    const headers: HeadersInit = {}
    const authHeader = request.headers.get('Authorization')
    if (authHeader) {
      headers.Authorization = authHeader
    }
    
    console.log('API Route: proxying GET /api/feed/ to FastAPI')
    const response = await fetch(fastApiUrl, {
      method: 'GET',
      headers: {
        ...headers,
        'ngrok-skip-browser-warning': 'true',
      },
    })
    
    const data = await response.json()
    return NextResponse.json(data, { status: response.status })
  } catch (error) {
    console.error('API Route error:', error)
    return NextResponse.json({ error: 'Proxy failed' }, { status: 500 })
  }
}