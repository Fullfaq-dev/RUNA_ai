import { NextRequest, NextResponse } from 'next/server'

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ postId: string }> }
) {
  try {
    const { postId } = await params
    const fastApiUrl = `http://api:8000/api/posts/${postId}/like`
    
    const headers: HeadersInit = {}
    const authHeader = request.headers.get('Authorization')
    if (authHeader) {
      headers.Authorization = authHeader
    }
    
    console.log('API Route: proxying POST /api/posts/[postId]/like to FastAPI')
    const response = await fetch(fastApiUrl, {
      method: 'POST',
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