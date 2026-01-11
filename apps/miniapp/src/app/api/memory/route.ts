import { NextRequest, NextResponse } from 'next/server'

export async function GET(request: NextRequest) {
  try {
    const url = new URL(request.url)
    const fastApiUrl = `http://api:8000/api/memory${url.search}`
    
    // Копируем заголовки авторизации
    const headers: HeadersInit = {}
    const authHeader = request.headers.get('Authorization') || request.headers.get('authorization')
    if (authHeader) {
      headers.Authorization = authHeader
      console.log('Memory API Route: Found auth header, proxying to FastAPI')
    } else {
      console.log('Memory API Route: NO auth header found! Headers:', Object.fromEntries(request.headers.entries()))
    }
    
    console.log('Memory API Route: proxying GET /api/memory/ to FastAPI:', fastApiUrl)
    const response = await fetch(fastApiUrl, {
      method: 'GET',
      headers: {
        ...headers,
        'ngrok-skip-browser-warning': 'true',
      },
    })
    
    console.log('Memory API Route: FastAPI response status:', response.status)
    const data = await response.json()
    console.log('Memory API Route: FastAPI response data:', JSON.stringify(data, null, 2))
    
    return NextResponse.json(data, { status: response.status })
  } catch (error) {
    console.error('Memory API Route error:', error)
    return NextResponse.json({ error: 'Proxy failed' }, { status: 500 })
  }
}

export async function DELETE(request: NextRequest) {
  try {
    const url = new URL(request.url)
    const path = url.pathname.replace('/api/memory', '')
    const fastApiUrl = `http://api:8000/api/memory${path}${url.search}`
    
    // Копируем заголовки авторизации
    const headers: HeadersInit = {}
    const authHeader = request.headers.get('Authorization') || request.headers.get('authorization')
    if (authHeader) {
      headers.Authorization = authHeader
      console.log('Memory API Route: Found auth header for DELETE, proxying to FastAPI')
    }
    
    console.log('Memory API Route: proxying DELETE to FastAPI:', fastApiUrl)
    const response = await fetch(fastApiUrl, {
      method: 'DELETE',
      headers: {
        ...headers,
        'ngrok-skip-browser-warning': 'true',
      },
    })
    
    const data = await response.json()
    return NextResponse.json(data, { status: response.status })
  } catch (error) {
    console.error('Memory API Route DELETE error:', error)
    return NextResponse.json({ error: 'Proxy failed' }, { status: 500 })
  }
}