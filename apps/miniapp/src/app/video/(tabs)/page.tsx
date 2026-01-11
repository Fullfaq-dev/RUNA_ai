'use client'

import { useRouter } from 'next/navigation'
import { Video, Play, Loader2 } from 'lucide-react'
import { useAuthProtection } from '@/hooks/useAuthProtection'
import PageLoader from '@/components/PageLoader'
import { useVideoStore } from '@/store/videoStore'
import { useEffect, useRef } from 'react'
import VideoCard from '@/components/VideoCard'
import VideoCardSkeleton from '@/components/VideoCardSkeleton'

export default function VideoPage() {
  const router = useRouter()
  const { isLoading, isAuthenticated } = useAuthProtection()
  const { generations, fetchHistory, isLoadingHistory, hasMore } = useVideoStore()
  const observerTarget = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (isAuthenticated) {
      // Always fetch fresh history on mount to update presigned URLs
      // Pass offset 0 to trigger the refresh logic in store
      fetchHistory(0, 10)
    }
  }, [isAuthenticated, fetchHistory])

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && hasMore && !isLoadingHistory) {
          fetchHistory(generations.length, 10)
        }
      },
      { threshold: 1.0 }
    )

    if (observerTarget.current) {
      observer.observe(observerTarget.current)
    }

    return () => observer.disconnect()
  }, [hasMore, isLoadingHistory, generations.length, fetchHistory])

  if (isLoading || !isAuthenticated) {
    return <PageLoader />
  }



  return (
    <div className="">
      {/* Content Area */}
      <div className="px-4 space-y-4 pt-4">
        {isLoadingHistory && generations.length === 0 ? (
          <div className="space-y-4">
            <div className="w-full h-12 bg-white/5 rounded-xl animate-pulse" />
            {[1, 2, 3].map((i) => (
              <VideoCardSkeleton key={i} />
            ))}
          </div>
        ) : generations.length > 0 ? (
          <div className="space-y-4">
            <button
              onClick={() => router.push('/video/generate')}
              disabled={generations.some(g => ['queued', 'starting', 'processing'].includes(g.status))}
              className={`w-full py-3 rounded-xl font-bold transition-all flex items-center justify-center gap-2 ${
                generations.some(g => ['queued', 'starting', 'processing'].includes(g.status))
                  ? 'bg-white/10 text-white/30 cursor-not-allowed'
                  : 'bg-[var(--accent-cyan)] text-black hover:bg-[var(--accent-cyan)]/90'
              }`}
            >
              <Play className="w-4 h-4 fill-current" />
              Создать новое видео
            </button>
            
            <div className="space-y-4">
              {generations.map(gen => (
                <VideoCard key={gen.id} gen={gen} />
              ))}
            </div>
            
            {/* Loading Sentinel */}
            <div ref={observerTarget} className="h-10 flex items-center justify-center">
              {isLoadingHistory && (
                <Loader2 className="w-6 h-6 text-[var(--accent-cyan)] animate-spin" />
              )}
            </div>
          </div>
        ) : (
          <div className="card p-8 text-center">
            <div className="text-[var(--text-secondary)]">
              <Video className="w-16 h-16 mx-auto mb-2 opacity-50" />
              <p>История генераций пуста</p>
              <p className="text-sm mt-2 opacity-70">Выберите модель и создайте свое первое видео</p>
            </div>
            <button 
              onClick={() => router.push('/video/generate')}
              className="mt-6 px-6 py-3 bg-[var(--accent-cyan)] text-black font-bold rounded-xl hover:bg-[var(--accent-cyan)]/90 transition-all flex items-center gap-2 mx-auto"
            >
              <Play className="w-4 h-4 fill-current" />
              Создать видео
            </button>
          </div>
        )}
      </div>
    </div>
  )
}