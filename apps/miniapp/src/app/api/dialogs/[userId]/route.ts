import { NextRequest, NextResponse } from 'next/server'

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ userId: string }> }
) {
  try {
    const authHeader = request.headers.get('authorization')
    if (!authHeader) {
      return NextResponse.json({ error: 'Unauthorized' }, { status: 401 })
    }

    const { userId } = await params
    const { searchParams } = new URL(request.url)
    const limit = searchParams.get('limit')
    const offset = searchParams.get('offset') || '0'
    
    let fastApiUrl = `http://api:8000/api/dialogs/${userId}?offset=${offset}`
    if (limit) {
      fastApiUrl += `&limit=${limit}`
    }
    
    console.log('📋 Fetching dialogs from:', fastApiUrl)
    
    const response = await fetch(fastApiUrl, {
      headers: {
        'Authorization': authHeader,
        'ngrok-skip-browser-warning': 'true',
      },
    })

    if (!response.ok) {
      const errorText = await response.text()
      console.error('FastAPI error:', response.status, errorText)
      return NextResponse.json(
        { error: 'Failed to fetch dialogs' },
        { status: response.status }
      )
    }

    const data = await response.json()
    console.log('📋 Dialogs received:', data.length)
    if (data.length > 0) {
      console.log('📋 First dialog:', {
        id: data[0].id,
        title: data[0].title,
        model_id: data[0].model_id,
        provider_hint: data[0].provider_hint
      })
    }
    
    return NextResponse.json(data)
  } catch (error) {
    console.error('Error fetching dialogs:', error)
    return NextResponse.json(
      { error: 'Internal server error' },
      { status: 500 }
    )
  }
}