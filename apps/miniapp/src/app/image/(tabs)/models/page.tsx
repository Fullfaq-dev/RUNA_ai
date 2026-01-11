'use client'

import { useRouter } from 'next/navigation'
import { Check, Star, Image as ImageIcon } from 'lucide-react'
import { hapticFeedbackSelectionChanged } from '@telegram-apps/sdk'
import { useAuthProtection } from '@/hooks/useAuthProtection'
import PageLoader from '@/components/PageLoader'
import { useImageStore } from '@/store/imageStore'
import { getModelsList, calculatePrice, ImageModelConfig } from '@/config/imageModels'
import { useEffect, useState } from 'react'

export default function ImageModelsPage() {
  const router = useRouter()
  const { activeModel, setActiveModel } = useImageStore()
  const { isLoading, isAuthenticated } = useAuthProtection()
  const [models, setModels] = useState<ImageModelConfig[]>([])

  useEffect(() => {
    setModels(getModelsList())
  }, [])

  if (isLoading || !isAuthenticated) {
    return <PageLoader />
  }

  const handleModelSelect = (modelId: string) => {
    if (activeModel !== modelId) {
      if (hapticFeedbackSelectionChanged.isAvailable()) {
        hapticFeedbackSelectionChanged()
      }
    }
    setActiveModel(modelId)
    router.push('/image/generate')
  }

  const activeModelData = models.find(m => m.id === activeModel)
  const otherModels = models.filter(m => m.id !== activeModel)

  return (
    <div className="">
      <div className="px-4 space-y-3 pt-4">
        {/* Current/Featured Model */}
        {activeModelData && (
          <div className="card p-4 border-2 border-[var(--accent-pink)]" style={{boxShadow: '0 0 20px var(--glow-pink)'}}>
            <div className="flex items-start justify-between mb-2">
              <h3 className="text-sm font-semibold text-[var(--accent-pink)]">Текущая модель:</h3>
              {activeModelData.is_recommended && (
                <div className="flex items-center gap-1 px-2 py-0.5 rounded-full bg-[var(--accent-pink)]/20 text-[var(--accent-pink)] text-[10px] font-semibold">
                  <Star className="w-3 h-3" />
                  Рекомендуем
                </div>
              )}
            </div>
            
            <div className="space-y-2">
              <div className="flex justify-between items-start">
                <h3 className="font-semibold text-lg">{activeModelData.name}</h3>
                <div className="w-6 h-6 rounded-full bg-[var(--accent-pink)] flex items-center justify-center">
                  <Check className="w-4 h-4 text-white" />
                </div>
              </div>

              <div className="text-xs font-medium text-[var(--accent-cyan)] mb-1">
                от {parseFloat(calculatePrice(activeModelData.id).toFixed(2))} ₽/генерация
              </div>
              
              <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
                {activeModelData.description}
              </p>
              
              <div className="flex gap-2 flex-wrap pt-1">
                {activeModelData.tags.map(tag => (
                  <span key={tag} className="px-2 py-1 rounded-md bg-white/5 text-xs text-gray-400">
                    {tag}
                  </span>
                ))}
              </div>

              <button
                onClick={() => router.push('/image/generate')}
                className="w-full mt-3 py-2 bg-[var(--accent-pink)] text-white font-semibold rounded-lg hover:bg-[var(--accent-pink)]/90 transition-colors text-sm"
              >
                Создать картинку
              </button>
            </div>
          </div>
        )}

        {/* Other Models List */}
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-[var(--text-secondary)] px-1">Другие модели:</h3>
          {otherModels.map((model) => (
            <div
              key={model.id}
              onClick={() => handleModelSelect(model.id)}
              className="card p-4 cursor-pointer transition-all border border-transparent hover:bg-[var(--glass-bg)] hover:border-white/10"
            >
              <div className="flex justify-between items-start mb-2">
                <div className="flex items-center gap-2">
                  <h3 className="font-semibold text-lg">{model.name}</h3>
                  {model.is_recommended && (
                    <Star className="w-4 h-4 text-yellow-400 fill-yellow-400" />
                  )}
                </div>
                <div className="text-xs font-medium text-[var(--accent-cyan)]">
                  от {parseFloat(calculatePrice(model.id).toFixed(2))} ₽/генерация
                </div>
              </div>
              <p className="text-sm text-[var(--text-secondary)] mb-3">
                {model.description}
              </p>
              <div className="flex gap-2 flex-wrap">
                {model.tags.map(tag => (
                  <span key={tag} className="px-2 py-1 rounded-md bg-white/5 text-xs text-gray-400">
                    {tag}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
