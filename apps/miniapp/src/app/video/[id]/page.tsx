'use client'

import { useEffect, useState } from 'react'
import { useRouter, useParams } from 'next/navigation'
import { Download, Maximize, Repeat, ArrowRight, Clock, AlertCircle, Loader2 } from 'lucide-react'
import { useVideoStore, VideoGeneration } from '@/store/videoStore'
import { getModelDisplayName } from '@/config/videoModels'
import { getToken } from '@/lib/auth'
import PageLoader from '@/components/PageLoader'

// Форматирование сообщения об ошибке для пользователя
function formatErrorMessage(error: string | undefined): string {
  if (!error) return 'Что-то пошло не так'
  
  // Детекция китайских символов (от внешнего API)
  const hasChinese = /[\u4e00-\u9fa5]/.test(error)
  
  if (hasChinese) {
    // Словарь переводов для известных сообщений
    const providerMessages: Record<string, string> = {
      '服务器升级中': 'Сервис временно недоступен. Попробуйте позже.',
      '联系客服': 'Сервис временно недоступен. Попробуйте позже.',
    }
    
    // Проверяем известные сообщения
    for (const [keyword, translation] of Object.entries(providerMessages)) {
      if (error.includes(keyword)) {
        return translation
      }
    }
    
    // Если неизвестное китайское сообщение
    return 'Ошибка генерации видео. Попробуйте ещё раз.'
  }
  
  // Технические термины, которые не должны показываться пользователям
  const technicalTerms = [
    'task stuck',
    'cleaned up',
    'integration issue',
    'routing fix',
    'webhook',
    'internal error',
    'timeout',
    'connection',
    'backend'
  ]
  
  const lowerError = error.toLowerCase()
  
  // Проверяем, содержит ли ошибка технические термины
  const isTechnical = technicalTerms.some(term => lowerError.includes(term))
  
  if (isTechnical) {
    return 'Ошибка генерации видео. Попробуйте ещё раз.'
  }
  
  // Оставляем реальные API ошибки (от LaoZhang/Replicate)
  return error
}

export default function VideoDetailPage() {
  const router = useRouter()
  const params = useParams()
  const id = params.id as string
  const { generations } = useVideoStore()
  
  const [video, setVideo] = useState<VideoGeneration | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Handle Telegram Back Button
  useEffect(() => {
    if (typeof window !== 'undefined' && window.Telegram?.WebApp) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const tg = window.Telegram.WebApp as any
      tg.BackButton.show()
      
      const handleBack = () => {
        router.back()
      }
      
      tg.BackButton.onClick(handleBack)
      
      return () => {
        tg.BackButton.offClick(handleBack)
        tg.BackButton.hide()
      }
    }
  }, [router])

  // Initial load - only depends on id, not on generations
  useEffect(() => {
    const loadVideo = async () => {
      // 1. Try to find in store first
      const existingVideo = generations.find(g => g.id === id)
      
      // Even if found in store, we might want to refresh if it's old to get fresh URLs
      // But show cached version immediately for better UX
      if (existingVideo) {
        setVideo(existingVideo)
        setLoading(false)
        
        // If it's a final state, we should check if we need to refresh the URL
        // We'll do a background fetch to update the store and local state
        // This fixes 403 errors on stale presigned URLs
      }

      // 2. If not in store, fetch from API
      try {
        const token = getToken()
        if (!token) {
          throw new Error('Not authenticated')
        }

        const response = await fetch(`/api/miniapp/video/status/${id}`, {
          headers: {
            'Authorization': `Bearer ${token}`
          }
        })

        if (!response.ok) {
          if (response.status === 404) {
            throw new Error('Video not found')
          }
          throw new Error('Failed to load video')
        }

        const data = await response.json()
        
        // Map API response to VideoGeneration interface
        const mappedVideo: VideoGeneration = {
          id: data.prediction_id,
          status: data.status,
          progress: data.progress,
          prompt: data.prompt || '',
          modelId: data.model_id || 'unknown',
          resultUrl: data.s3_presigned_url || data.output_video_url,
          s3Url: data.s3_presigned_url,
          lastFrameUrl: data.last_frame_url,
          lastFrameS3Key: data.last_frame_s3_key,
          error: data.error_message,
          createdAt: new Date(data.created_at).getTime(),
          // We might not have settings/thumbnailUrl from this endpoint unless we add them
        }
        
        setVideo(mappedVideo)
      } catch (err) {
        console.error('Error loading video:', err)
        setError(err instanceof Error ? err.message : 'Failed to load video')
      } finally {
        setLoading(false)
      }
    }

    if (id) {
      loadVideo()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]) // Only depend on id, not generations

  // Separate polling effect - only for videos in processing state
  useEffect(() => {
    if (!video || !id) return

    // Only poll if video is in processing state
    const isProcessing = ['queued', 'starting', 'processing'].includes(video.status)
    if (!isProcessing) return

    const pollInterval = setInterval(async () => {
      try {
        const token = getToken()
        if (!token) return

        const response = await fetch(`/api/miniapp/video/status/${id}`, {
          headers: {
            'Authorization': `Bearer ${token}`
          }
        })

        if (!response.ok) return

        const data = await response.json()
        
        // Map API response to VideoGeneration interface
        const updatedVideo: VideoGeneration = {
          id: data.prediction_id,
          status: data.status,
          progress: data.progress,
          prompt: data.prompt || '',
          modelId: data.model_id || 'unknown',
          resultUrl: data.s3_presigned_url || data.output_video_url,
          s3Url: data.s3_presigned_url,
          lastFrameUrl: data.last_frame_url,
          lastFrameS3Key: data.last_frame_s3_key,
          error: data.error_message,
          createdAt: new Date(data.created_at).getTime(),
        }
        
        setVideo(updatedVideo)

        // Stop polling if reached final state
        if (!['queued', 'starting', 'processing'].includes(data.status)) {
          clearInterval(pollInterval)
        }
      } catch (err) {
        console.error('Polling error:', err)
      }
    }, 3000) // Poll every 3 seconds

    return () => clearInterval(pollInterval)
  }, [video?.status, id]) // Only re-run if status changes

  const handleDownload = async (url: string, filename: string) => {
    // Telegram Mini App handling
    if (typeof window !== 'undefined' && window.Telegram?.WebApp) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const webApp = window.Telegram.WebApp as any
      
      if (webApp.downloadFile) {
        webApp.downloadFile({ url, file_name: filename })
        return
      }
      
      if (webApp.openLink) {
        webApp.openLink(url, { try_instant_view: false })
        return
      }
    }

    try {
      const response = await fetch(url)
      const blob = await response.blob()
      const blobUrl = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = blobUrl
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(blobUrl)
    } catch (error) {
      console.error('Download failed:', error)
      window.open(url, '_blank')
    }
  }

  const handleRepeat = () => {
    if (!video) return
    const params = new URLSearchParams()
    params.set('prompt', video.prompt)
    params.set('model', video.modelId)
    
    if (video.settings) {
      if (video.settings.seed) params.set('seed', String(video.settings.seed))
      if (video.settings.aspect_ratio) params.set('aspect_ratio', String(video.settings.aspect_ratio))
      if (video.settings.duration) params.set('duration', String(video.settings.duration))
    }
    
    router.push(`/video/generate?${params.toString()}`)
  }

  const handleExtend = () => {
    if (!video) return
    
    // ✅ Всегда использовать URL для отображения в UI
    // Backend сам извлечет S3 key из URL при необходимости
    const imageRef = video.lastFrameUrl
    
    if (!imageRef) {
      console.error('Last frame not available for this video')
      return
    }
    
    try {
      localStorage.setItem('mitai_video_continue_data', JSON.stringify({
        prompt: video.prompt,
        init_video: imageRef,
        model: video.modelId
      }))
      router.push('/video/generate?mode=continue')
    } catch (error) {
      console.error('Failed to save continue data:', error)
    }
  }

  if (loading) return <PageLoader />

  if (error || !video) {
    return (
      <div className="min-h-screen bg-black text-white p-4 flex flex-col items-center justify-center text-center">
        <AlertCircle className="w-12 h-12 text-red-500 mb-4" />
        <h1 className="text-xl font-bold mb-2">Ошибка</h1>
        <p className="text-white/60 mb-6">{error || 'Видео не найдено'}</p>
        <button
          onClick={() => router.back()}
          className="px-6 py-2 bg-white/10 rounded-lg hover:bg-white/20 transition-colors"
        >
          Назад
        </button>
      </div>
    )
  }

  const isProcessing = ['queued', 'starting', 'processing'].includes(video.status)
  const isFailed = ['failed', 'canceled'].includes(video.status)
  const isSuccess = video.status === 'succeeded'

  return (
    <div className="min-h-screen bg-black text-[var(--text-primary)] pb-safe">
      <div className="pt-8 px-4 pb-32 space-y-6">
        {/* Video Player Area */}
        <div className="aspect-[16/9] bg-black relative rounded-xl overflow-hidden border border-white/10 shadow-2xl">
          {isSuccess && video.resultUrl ? (
            <>
              <video
                src={video.resultUrl}
                controls
                autoPlay
                loop
                playsInline
                className="w-full h-full object-contain z-0"
                poster={video.lastFrameUrl || video.thumbnailUrl}
                onError={(e) => {
                  console.error('Video playback error:', e)
                  // Optional: show error UI over video if needed
                }}
              />
              {/* Overlay Actions */}
              <div className="absolute top-4 right-4 flex gap-2">
                <button
                  onClick={() => {
                    const v = document.querySelector('video')
                    if (v?.requestFullscreen) v.requestFullscreen()
                  }}
                  className="p-2 bg-black/60 hover:bg-black/80 rounded-full backdrop-blur-sm transition-colors"
                >
                  <Maximize className="w-5 h-5 text-white" />
                </button>
                <button
                  onClick={() => handleDownload(video.resultUrl!, `video-${video.id}.mp4`)}
                  className="p-2 bg-black/60 hover:bg-black/80 rounded-full backdrop-blur-sm transition-colors"
                >
                  <Download className="w-5 h-5 text-white" />
                </button>
              </div>
            </>
          ) : (
            <div className="w-full h-full flex flex-col items-center justify-center p-6 text-center bg-white/5">
              {isProcessing && (
                <>
                  <Loader2 className="w-10 h-10 text-[var(--accent-cyan)] animate-spin mb-4" />
                  <div className="text-lg font-medium">Генерация видео...</div>
                  <div className="text-sm text-white/60 mt-2">
                    {video.status === 'queued' ? 'В очереди' : `${Math.round(video.progress)}%`}
                  </div>
                  <div className="w-48 h-1.5 bg-white/10 rounded-full mt-4 relative">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[var(--accent-cyan)] to-pink-500 shadow-[0_0_10px_rgba(236,72,153,0.8)] animate-pulse transition-all duration-300"
                      style={{ width: `${video.progress}%` }}
                    />
                  </div>
                </>
              )}
              {isFailed && (
                <>
                  <AlertCircle className="w-10 h-10 text-red-500 mb-4" />
                  <div className="text-lg font-medium text-red-400">Ошибка генерации</div>
                  <p className="text-sm text-white/60 mt-2 max-w-xs">
                    {formatErrorMessage(video.error)}
                  </p>
                </>
              )}
            </div>
          )}
        </div>

        {/* Info Section */}
        <div className="space-y-4">
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="text-xs font-medium px-2 py-1 rounded-md bg-white/10 text-[var(--text-secondary)] inline-block">
                {getModelDisplayName(video.modelId)}
              </div>
              <div className="text-xs text-[var(--text-secondary)] flex items-center gap-1 mt-2">
                <Clock className="w-3 h-3" />
                {new Date(video.createdAt).toLocaleString()}
              </div>
            </div>
          </div>

          <div className="bg-white/5 rounded-xl p-4 border border-white/10">
            <h3 className="text-xs font-medium text-[var(--text-secondary)] mb-2 uppercase tracking-wider">Промпт</h3>
            <p className="text-sm leading-relaxed text-[var(--text-primary)]">
              {video.prompt}
            </p>
          </div>

          {/* Actions */}
          {isSuccess && (
            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={handleRepeat}
                className="py-3 px-4 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 transition-all flex items-center justify-center gap-2 font-medium text-sm"
              >
                <Repeat className="w-4 h-4" />
                Повторить
              </button>
              <button
                onClick={handleExtend}
                disabled={!video.lastFrameUrl}
                className={`py-3 px-4 rounded-xl bg-[var(--accent-cyan)]/10 hover:bg-[var(--accent-cyan)]/20 border border-[var(--accent-cyan)]/20 text-[var(--accent-cyan)] transition-all flex items-center justify-center gap-2 font-medium text-sm ${!video.lastFrameUrl ? 'opacity-50 cursor-not-allowed' : ''}`}
              >
                <ArrowRight className="w-4 h-4" />
                Продолжить
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}