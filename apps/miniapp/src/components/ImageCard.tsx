import { useRouter } from 'next/navigation'
import { Loader2, AlertCircle, Clock, X, Download, RefreshCw } from 'lucide-react'
import { ImageGeneration, useImageStore } from '@/store/imageStore'
import { getModelDisplayName, calculatePrice } from '@/config/imageModels'
import { useState } from 'react'
import { getToken } from '@/lib/auth'

interface ImageCardProps {
  gen: ImageGeneration
}

// Форматирование сообщения об ошибке для пользователя
function formatErrorMessage(error: string | undefined): string {
  if (!error) return 'Сбой генерации'
  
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
    return 'Ошибка генерации. Попробуйте ещё раз.'
  }
  
  return error
}

export default function ImageCard({ gen }: ImageCardProps) {
  const router = useRouter()
  const { removeGeneration } = useImageStore()
  const [imageError, setImageError] = useState(false)
  const [isDeleting, setIsDeleting] = useState(false)

  const isProcessing = ['queued', 'starting', 'processing'].includes(gen.status)
  const isFailed = ['failed', 'canceled'].includes(gen.status)
  const isSuccess = gen.status === 'succeeded'

  const handleDelete = async (e: React.MouseEvent) => {
    e.stopPropagation()
    if (isDeleting) return

    setIsDeleting(true)
    try {
      const token = getToken()
      const res = await fetch(`/api/miniapp/image/prediction/${gen.id}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`
        }
      })

      if (res.ok) {
        removeGeneration(gen.id)
      }
    } catch (error) {
      console.error('Failed to delete image:', error)
    } finally {
      setIsDeleting(false)
    }
  }

  // Determine the best image source
  const imageSrc = gen.thumbnailS3Url || gen.s3Url || gen.resultUrl
  const fullImageSrc = gen.s3Url || gen.resultUrl

  // Calculate price
  let displayPrice = 0
  
  if (gen.actualCostCents) {
    displayPrice = gen.actualCostCents
  } else if (gen.estimatedCostCents) {
    displayPrice = gen.estimatedCostCents
  } else {
    // Fallback to client-side calculation if no backend cost
    displayPrice = calculatePrice(gen.modelId, gen.settings || {})
  }

  return (
    <div
      className={`card overflow-hidden bg-white/5 border border-white/10 rounded-xl transition-all ${
        isProcessing
          ? 'cursor-default'
          : 'cursor-pointer hover:border-white/20 active:scale-[0.98]'
      }`}
      onClick={() => {
        if (!isProcessing) {
          router.push(`/image/${gen.id}`)
        }
      }}
    >
      {/* Image or Placeholder */}
      <div className="aspect-square bg-black relative group overflow-hidden">
        {/* Delete Button */}
        {!isProcessing && (
          <button
            onClick={handleDelete}
            disabled={isDeleting}
            className={`absolute top-2 right-2 p-1.5 rounded-full bg-black/50 text-white/70 hover:bg-red-500/80 hover:text-white transition-all z-10 ${
              isFailed ? '' : 'opacity-0 group-hover:opacity-100'
            }`}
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
            {imageSrc && !imageError ? (
              <img
                src={imageSrc}
                alt={gen.prompt}
                className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                onError={() => setImageError(true)}
                loading="lazy"
              />
            ) : (
              <div className="w-full h-full flex items-center justify-center bg-white/5">
                <ImageIcon className="w-12 h-12 text-white/20" />
              </div>
            )}
            
            {/* Download/View Action Overlay */}
            <div className="absolute inset-0 flex items-center justify-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity bg-black/30 backdrop-blur-[2px]">
               {fullImageSrc && (
                 <>
                   <a
                     href={fullImageSrc}
                     target="_blank"
                     rel="noopener noreferrer"
                     className="p-3 rounded-full bg-white/10 hover:bg-white/20 text-white backdrop-blur-md transition-all transform hover:scale-110"
                     onClick={(e) => e.stopPropagation()}
                     title="Скачать"
                   >
                     <Download className="w-6 h-6" />
                   </a>
                   <button
                     className="p-3 rounded-full bg-white/10 hover:bg-white/20 text-white backdrop-blur-md transition-all transform hover:scale-110"
                     onClick={(e) => {
                       e.stopPropagation()
                       router.push(`/image/generate?continueFrom=${gen.id}`)
                     }}
                     title="Продолжить"
                   >
                     <RefreshCw className="w-6 h-6" />
                   </button>
                 </>
               )}
            </div>
          </>
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center p-4 text-center">
            {isProcessing && (
              <>
                <Loader2 className="w-8 h-8 text-[var(--accent-cyan)] animate-spin mb-2" />
                <div className="text-sm font-medium">
                  {gen.status === 'queued'
                    ? 'В очереди'
                    : `${Math.round(Math.max(gen.progress || 0, 5))}%`
                  }
                </div>
                <div className="w-24 h-1 bg-white/10 rounded-full overflow-hidden mt-2">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[var(--accent-cyan)] to-pink-500 shadow-[0_0_10px_rgba(236,72,153,0.8)] animate-pulse transition-all duration-300"
                    style={{ width: `${Math.max(gen.progress || 0, 5)}%` }}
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

function ImageIcon({ className }: { className?: string }) {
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
      <rect width="18" height="18" x="3" y="3" rx="2" ry="2" />
      <circle cx="9" cy="9" r="2" />
      <path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21" />
    </svg>
  )
}
