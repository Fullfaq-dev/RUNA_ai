import { NextRequest, NextResponse } from 'next/server'

export async function GET(request: NextRequest) {
  try {
    // Проксируем запрос к FastAPI серверу
    const url = new URL(request.url)
    // Use internal Docker network URL if available, otherwise fallback to public URL
    const apiBaseUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
    const fastApiUrl = `${apiBaseUrl}/api/me${url.search}`
    
    // Копируем заголовки авторизации
    const headers: HeadersInit = {}
    const authHeader = request.headers.get('Authorization') || request.headers.get('authorization')
    if (authHeader) {
      headers.Authorization = authHeader
      console.log('API Route: Found auth header, proxying to FastAPI')
    } else {
      console.log('API Route: NO auth header found! Headers:', Object.fromEntries(request.headers.entries()))
    }
    
    const response = await fetch(fastApiUrl, {
      method: 'GET',
      headers: {
        ...headers,
        'ngrok-skip-browser-warning': 'true',
      },
    })
    
    if (!response.ok) {
      const errorText = await response.text()
      console.error('FastAPI error:', response.status, errorText)
      return NextResponse.json(
        { error: 'Failed to fetch user data', details: errorText },
        { status: response.status }
      )
    }

    const data = await response.json()
    return NextResponse.json(data, { status: response.status })
  } catch (error) {
    console.error('API Route error:', error)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const errorMessage = (error as any)?.message || String(error)
    return NextResponse.json({ error: 'Proxy failed', details: errorMessage }, { status: 500 })
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.text()
    const url = new URL(request.url)
    // Use internal Docker network URL if available, otherwise fallback to public URL
    const apiBaseUrl = process.env.API_INTERNAL_URL || 'http://api:8000';
    const fastApiUrl = `${apiBaseUrl}/api/me${url.search}`
    
    // Копируем заголовки
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    }
    const authHeader = request.headers.get('Authorization')
    if (authHeader) {
      headers.Authorization = authHeader
    }
    
    console.log('API Route: proxying POST /api/me to FastAPI')
    const response = await fetch(fastApiUrl, {
      method: 'POST',
      headers: {
        ...headers,
        'ngrok-skip-browser-warning': 'true',
      },
      body,
    })
    
    if (!response.ok) {
      const errorText = await response.text()
      console.error('FastAPI error:', response.status, errorText)
      return NextResponse.json(
        { error: 'Failed to update user data' },
        { status: response.status }
      )
    }

    const data = await response.json()
    return NextResponse.json(data, { status: response.status })
  } catch (error) {
    console.error('API Route error:', error)
    return NextResponse.json({ error: 'Proxy failed' }, { status: 500 })
  }
}