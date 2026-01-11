import { NextRequest, NextResponse } from 'next/server'

export async function DELETE(request: NextRequest, { params }: { params: Promise<{ id: string }> }) {
  try {
    const { id } = await params
    const url = new URL(request.url)
    const fastApiUrl = `http://api:8000/api/memory/${id}/${url.search}`
    
    // Копируем заголовки авторизации
    const headers: HeadersInit = {}
    const authHeader = request.headers.get('Authorization') || request.headers.get('authorization')
    if (authHeader) {
      headers.Authorization = authHeader
      console.log(`Memory API Route: Found auth header for DELETE ${id}, proxying to FastAPI`)
    }
    
    console.log(`Memory API Route: proxying DELETE /api/memory/${id}/ to FastAPI`)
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

export async function GET(request: NextRequest, { params }: { params: Promise<{ id: string }> }) {
  try {
    const { id } = await params
    const url = new URL(request.url)
    const fastApiUrl = `http://api:8000/api/memory/${id}/${url.search}`
    
    // Копируем заголовки авторизации
    const headers: HeadersInit = {}
    const authHeader = request.headers.get('Authorization') || request.headers.get('authorization')
    if (authHeader) {
      headers.Authorization = authHeader
    }
    
    console.log(`Memory API Route: proxying GET /api/memory/${id}/ to FastAPI`)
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
    console.error('Memory API Route GET error:', error)
    return NextResponse.json({ error: 'Proxy failed' }, { status: 500 })
  }
}