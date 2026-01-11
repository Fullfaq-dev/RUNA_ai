'use client'

import { Music } from 'lucide-react'
import CategoryNav from '@/components/CategoryNav'
import { useAuthProtection } from '@/hooks/useAuthProtection'
import PageLoader from '@/components/PageLoader'

export default function AudioPage() {
  const { isLoading, isAuthenticated } = useAuthProtection()

  if (isLoading || !isAuthenticated) {
    return <PageLoader />
  }

  return (
    <div className="min-h-screen bg-black text-[var(--text-primary)] pb-32">
      {/* Content Area - Placeholder */}
      <div className="px-4 pt-[calc(16px+1vh)] space-y-4">
        <div className="card p-8 text-center">
          <div className="text-[var(--text-secondary)]">
            <Music className="w-16 h-16 mx-auto mb-2 opacity-50" />
            <p>Раздел Аудио в разработке</p>
            <p className="text-sm mt-2 opacity-70">Скоро здесь появятся инструменты для работы со звуком</p>
          </div>
        </div>
      </div>

      <CategoryNav />
    </div>
  )
}