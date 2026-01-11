import { useRouter } from 'next/navigation'
import { Play, Loader2, AlertCircle, Clock, X } from 'lucide-react'
import { VideoGeneration, useVideoStore } from '@/store/videoStore'
import { getModelDisplayName, calculatePrice } from '@/config/videoModels'
import { useState, useEffect } from 'react'
import { getToken } from '@/lib/auth'

interface VideoCardProps {
  gen: VideoGeneration
}

// Форматирование сообщения об ошибке для пользователя
function formatErrorMessage(error: string | undefined): string {
  if (!error) return 'Сбой генерации'
  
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

export default function VideoCard({ gen }: VideoCardProps) {
  const router = useRouter()
  const { removeGeneration } = useVideoStore()
  const [imageError, setImageError] = useState(false)
  const [isDeleting, setIsDeleting] = useState(false)

  // Reset error state when URL changes (e.g. when refreshed from backend)
  useEffect(() => {
    setImageError(false)
  }, [gen.lastFrameUrl, gen.thumbnailUrl])

  const isProcessing = ['queued', 'starting', 'processing'].includes(gen.status)
  const isFailed = ['failed', 'canceled'].includes(gen.status)
  const isSuccess = gen.status === 'succeeded'

  const handleDelete = async (e: React.MouseEvent) => {
    e.stopPropagation()
    if (isDeleting) return

    setIsDeleting(true)
    try {
      const token = getToken()
      const res = await fetch(`/api/miniapp/video/prediction/${gen.id}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`
        }
      })

      if (res.ok) {
        removeGeneration(gen.id)
      }
    } catch (error) {
      console.error('Failed to delete video:', error)
    } finally {
      setIsDeleting(false)
    }
  }

  // Determine the best image source
  const imageSrc = gen.lastFrameUrl || gen.thumbnailUrl

  // Calculate price
  let displayPrice = 0
  
  if (gen.actualCostCents) {
    // If price is very small (e.g. 0.13), it's likely in dollars, convert to approx rubles/credits
    // Otherwise assume it's already in the correct unit (e.g. 1300 cents)
    displayPrice = gen.actualCostCents < 10 ? gen.actualCostCents * 100 : gen.actualCostCents
  } else if (gen.estimatedCostCents) {
    displayPrice = gen.estimatedCostCents
  } else {
    // Fallback to client-side calculation if no backend cost
    const pricePerSec = calculatePrice(gen.modelId, gen.settings || {})
    const duration = parseInt((gen.settings?.duration as string)?.replace('s', '') || '0')
    displayPrice = pricePerSec * duration
  }

  return (
    <div
      onClick={() => !isProcessing && router.push(`/video/${gen.id}`)}
      className={`card overflow-hidden bg-white/5 border border-white/10 rounded-xl transition-all ${
        isProcessing
          ? 'cursor-default'
          : 'cursor-pointer hover:border-white/20 active:scale-[0.98]'
      }`}
    >
      {/* Thumbnail or Placeholder */}
      <div className="aspect-[16/9] bg-black relative group overflow-hidden">
        {/* Delete Button for Failed Videos */}
        {isFailed && (
          <button
            onClick={handleDelete}
            disabled={isDeleting}
            className="absolute top-2 right-2 p-1.5 rounded-full bg-black/50 text-white/70 hover:bg-red-500/80 hover:text-white transition-all z-10"
          >
            {isDeleting ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <X className="w-4 h-4" />
            )}
          </button>
        )}

        {isSuccess ? (
          <>
            {/* Use lastFrameUrl (thumbnail) instead of full video */}
            {imageSrc && !imageError ? (
              <img
                src={imageSrc}
                alt={gen.prompt}
                className="w-full h-full object-cover opacity-80 group-hover:opacity-100 transition-opacity"
                onError={() => setImageError(true)}
                loading="lazy"
              />
            ) : (
              <div className="w-full h-full flex items-center justify-center bg-white/5">
                <VideoIcon className="w-12 h-12 text-white/20" />
              </div>
            )}
            
            {/* Play Icon Overlay */}
            <div className="absolute inset-0 flex items-center justify-center">
              <div className="w-12 h-12 rounded-full bg-black/50 backdrop-blur-sm flex items-center justify-center group-hover:bg-[var(--accent-cyan)] group-hover:text-black transition-all">
                <Play className="w-5 h-5 fill-current ml-0.5" />
              </div>
            </div>
          </>
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center p-4 text-center">
            {isProcessing && (
              <>
                <Loader2 className="w-8 h-8 text-[var(--accent-cyan)] animate-spin mb-2" />
                <div className="text-sm font-medium">
                  {gen.status === 'queued' ? 'В очереди' : 'Генерация...'}
                </div>
                <div className="text-xs text-[var(--text-secondary)] mt-1">
                  {gen.status === 'queued' ? 'Ожидание начала...' : `${Math.round(gen.progress)}%`}
                </div>
                {/* Progress Bar */}
                <div className="w-32 h-1.5 bg-white/10 rounded-full mt-3 relative">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[var(--accent-cyan)] to-pink-500 shadow-[0_0_10px_rgba(236,72,153,0.8)] animate-pulse transition-all duration-300"
                    style={{ width: `${gen.progress}%` }}
                  />
                </div>
              </>
            )}
            {isFailed && (
              <>
                <AlertCircle className="w-8 h-8 text-red-500 mb-2" />
                <div className="text-sm font-medium text-red-400">Ошибка</div>
                <div className="text-xs text-[var(--text-secondary)] mt-1 max-w-[200px] truncate">
                  {formatErrorMessage(gen.error)}
                </div>
              </>
            )}
            {isSuccess && !gen.resultUrl && (
              <>
                <AlertCircle className="w-8 h-8 text-yellow-500 mb-2" />
                <div className="text-sm font-medium text-yellow-400">Недоступно</div>
              </>
            )}
          </div>
        )}
      </div>

      {/* Info */}
      <div className="p-3">
        <div className="flex items-start justify-between gap-2 mb-1">
          <div className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-white/10 text-[var(--text-secondary)]">
            {getModelDisplayName(gen.modelId)}
          </div>
          <div className="text-[10px] text-[var(--text-secondary)] flex items-center gap-1">
            <Clock className="w-3 h-3" />
            {new Date(gen.createdAt).toLocaleDateString()}
          </div>
        </div>
        <p className="text-sm line-clamp-2 text-[var(--text-primary)] leading-snug mb-2">
          {gen.prompt}
        </p>
        
        {displayPrice > 0 && (
          <div className="flex items-center gap-1 text-[10px] text-[var(--accent-cyan)] font-medium bg-[var(--accent-cyan)]/10 px-2 py-1 rounded w-fit">
            {parseFloat(displayPrice.toFixed(2))} ₽
          </div>
        )}
      </div>
    </div>
  )
}

function VideoIcon({ className }: { className?: string }) {
  return (
    <svg 
      xmlns="http://www.w3.org/2000/svg" 
      viewBox="0 0 24 24" 
      fill="none" 
      stroke="currentColor" 
      strokeWidth="2" 
      strokeLinecap="round" 
      strokeLinejoin="round" 
      className={className}
    >
      <path d="m22 8-6 4 6 4V8Z" />
      <rect width="14" height="12" x="2" y="6" rx="2" ry="2" />
    </svg>
  )
}