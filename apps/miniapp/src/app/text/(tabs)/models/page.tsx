'use client'

import { useState, useEffect, useCallback, useMemo } from 'react'
import { useRouter } from 'next/navigation'
import { backButton, hapticFeedbackSelectionChanged } from '@telegram-apps/sdk'
import { useAnalytics } from '@/lib/analytics' // eslint-disable-line @typescript-eslint/no-unused-vars
import { Square, Circle, Triangle, Settings, Star, Check, Cpu, MessageSquare } from 'lucide-react'

interface ModelInfo {
  id: string
  name: string
  description: string
  provider: string
  context_length: number
  is_recommended: boolean
}

interface Profile {
  preferredTextModelId: string
  freeRequestsRemaining: number
  balance: number
}

export default function TextModelsPage() {
  const router = useRouter()
  const { events } = useAnalytics()
  const [models, setModels] = useState<ModelInfo[]>([])
  const [selectedModel, setSelectedModel] = useState<string>('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedProvider, setSelectedProvider] = useState<string>('all')
  const [activeTab, setActiveTab] = useState<'models' | 'settings'>('models')

  // DEBUG: Логирование перерендеров
  console.log('🔄 [DEBUG] TextModelsPage render:', {
    modelsCount: models.length,
    selectedModel,
    loading,
    saving,
    searchTerm,
    selectedProvider,
    activeTab
  })

  const loadData = useCallback(async () => {
    console.log('🚀 [DEBUG] loadData called in TextModelsPage')

    try {
      const token = localStorage.getItem('mitai_token')
      if (!token) {
        router.push('/profile')
        return
      }

      console.log('📡 [DEBUG] Making API calls to /api/me and /api/models in TextModelsPage')

      // Загружаем профиль и модели параллельно
      const [profileRes, modelsRes] = await Promise.all([
        fetch('/api/me', {
          headers: { 'Authorization': `Bearer ${token}` }
        }),
        fetch('/api/models', {
          headers: { 'Authorization': `Bearer ${token}` }
        })
      ])

      console.log('📡 [DEBUG] API responses in TextModelsPage:', {
        profileResOk: profileRes.ok,
        modelsResOk: modelsRes.ok
      })

      if (profileRes.ok && modelsRes.ok) {
        const modelsData = await modelsRes.json()

        // Используем current_model_id из API (он уже валидирован на бэкенде)
        const preferredModelId = modelsData.current_model_id

        setSelectedModel(preferredModelId)

        // Сортируем модели по алфавиту
        const sortedModels = modelsData.models.sort((a: ModelInfo, b: ModelInfo) => {
          return a.name.localeCompare(b.name)
        })

        setModels(sortedModels)

        console.log('Loaded models:', modelsData.models.length)
        console.log('Current model:', preferredModelId)
      }
    } catch (error) {
      console.error('Error loading data:', error)
    } finally {
      setLoading(false)
    }
  }, [router])

  useEffect(() => {
    loadData()

    // Настраиваем Telegram BackButton
    if (typeof window !== 'undefined' && backButton.mount.isAvailable()) {
      backButton.mount()
      backButton.show()

      const handleBack = () => {
        console.log('⬅️ Navigating back to /text from /text/models')
        router.push('/text')
      }

      backButton.onClick(handleBack)

      return () => {
        backButton.hide()
        backButton.offClick(handleBack)
      }
    }
  }, [router, loadData])

  const handleModelChange = useCallback(async (modelId: string) => {
    if (hapticFeedbackSelectionChanged.isAvailable()) {
      hapticFeedbackSelectionChanged()
    }

    setSaving(true)
    try {
      const token = localStorage.getItem('mitai_token')
      const response = await fetch('/api/models/set-model', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ model_id: modelId }),
      })

      if (response.ok) {
        setSelectedModel(modelId)
        // Отправляем событие аналитики при выборе модели
        events.modelSelected(modelId)
        // Перезагружаем данные чтобы обновить порядок моделей
        await loadData()
      } else {
        console.error('Failed to set model, status:', response.status)
      }
    } catch (error) {
      console.error('Error setting model:', error)
    } finally {
      setSaving(false)
    }
  }, [events, loadData])

  const selectedModelData = useMemo(() => models.find(m => m.id === selectedModel), [models, selectedModel])

  // Получаем уникальных провайдеров
  const uniqueProviders = useMemo(() => [...new Set(models.map(m => m.provider))].sort(), [models])

  // Фильтрация моделей
  const filteredModels = useMemo(() => models.filter(model => {
    const matchesSearch = model.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
                          model.provider.toLowerCase().includes(searchTerm.toLowerCase()) ||
                          model.description.toLowerCase().includes(searchTerm.toLowerCase())
    const matchesProvider = selectedProvider === 'all' || model.provider === selectedProvider
    return matchesSearch && matchesProvider
  }), [models, searchTerm, selectedProvider])

  if (loading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-[var(--accent-cyan)] text-lg">Загрузка...</div>
      </div>
    )
  }

  return (
    <div className="">
      {/* Filters */}
      <div className="px-4 pb-3 space-y-3 pt-4">
        {/* Provider Filter */}
        <div className="card p-3">
          <div className="flex items-center gap-2 mb-2">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4" />
              <span className="text-sm font-semibold">Провайдер:</span>
            </div>
            <span className="text-xs text-[var(--text-secondary)]">
              ({filteredModels.length} из {models.length})
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => setSelectedProvider('all')}
              className={`px-3 py-1 rounded-lg text-xs transition-all ${
                selectedProvider === 'all'
                  ? 'bg-[var(--accent-pink)]/20 text-[var(--accent-pink)] border border-[var(--accent-pink)]'
                  : 'bg-[var(--glass-bg)] backdrop-blur-[8px] border border-[var(--glass-border)]'
              }`}
            >
              Все
            </button>
            {uniqueProviders.map(provider => (
              <button
                key={provider}
                onClick={() => setSelectedProvider(provider)}
                className={`px-3 py-1 rounded-lg text-xs transition-all ${
                  selectedProvider === provider
                    ? 'bg-[var(--accent-pink)]/20 text-[var(--accent-pink)] border border-[var(--accent-pink)]'
                    : 'bg-[var(--glass-bg)] backdrop-blur-[8px] border border-[var(--glass-border)]'
                }`}
              >
                <div className="flex items-center gap-1">
                  {provider === 'OpenAI' ? <Square className="w-3 h-3" /> :
                   provider === 'Anthropic' ? <Circle className="w-3 h-3" /> :
                   provider === 'Google' ? <Triangle className="w-3 h-3" /> :
                   provider === 'DeepSeek' ? <Star className="w-3 h-3" /> : <Square className="w-3 h-3" />}
                  {provider}
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Search */}
        <div className="card p-3">
          <input
            type="text"
            placeholder="Поиск моделей..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="input w-full px-3 py-2 text-sm"
          />
        </div>
      </div>

      {/* Main Content */}
      <div className="px-4 space-y-3">
        {/* Current Model Info */}
        {selectedModelData && (
          <div className="card p-4 border-2 border-[var(--accent-pink)]" style={{boxShadow: '0 0 20px var(--glow-pink)'}}>
            <div className="flex items-start justify-between mb-2">
              <h3 className="text-sm font-semibold">Текущая модель:</h3>
              {selectedModelData.is_recommended && (
                <div className="flex items-center gap-1 px-2 py-0.5 rounded-full bg-[var(--accent-pink)]/20 text-[var(--accent-pink)] text-[10px] font-semibold">
                  <Star className="w-3 h-3" />
                  Рекомендуем
                </div>
              )}
            </div>
            
            <div className="space-y-2 text-xs">
              <div className="flex items-center gap-2">
                {selectedModelData.provider === 'OpenAI' ? <Square className="w-4 h-4 text-[var(--accent-pink)]" /> :
                 selectedModelData.provider === 'Anthropic' ? <Circle className="w-4 h-4 text-[var(--accent-pink)]" /> :
                 selectedModelData.provider === 'Google' ? <Triangle className="w-4 h-4 text-[var(--accent-pink)]" /> :
                 selectedModelData.provider === 'DeepSeek' ? <Star className="w-4 h-4 text-[var(--accent-pink)]" /> : <Square className="w-4 h-4 text-[var(--accent-pink)]" />}
                <div>
                  <div className="font-semibold">{selectedModelData.name}</div>
                  <div className="text-[var(--text-secondary)]">{selectedModelData.provider}</div>
                </div>
              </div>
              
              <p className="text-[var(--text-secondary)] leading-relaxed">
                {selectedModelData.description}
              </p>
              
              <div className="flex items-center gap-2 pt-1">
                <span className="text-[var(--text-secondary)]">Контекст:</span>
                <span className="font-mono text-[10px] text-[var(--accent-pink)]">
                  {selectedModelData.context_length.toLocaleString()} токенов
                </span>
              </div>
            </div>
          </div>
        )}

        {/* Model List */}
        <div className="card p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Выберите модель:</h3>
            <span className="text-xs text-[var(--text-secondary)]">
              {filteredModels.length} {filteredModels.length === 1 ? 'модель' : 'моделей'}
            </span>
          </div>
          
          {filteredModels.length === 0 ? (
            <div className="text-center py-8">
              <div className="mb-2 flex justify-center">
                <Circle className="w-16 h-16 text-[var(--text-secondary)]" />
              </div>
              <p className="text-sm text-[var(--text-secondary)]">
                Модели не найдены
              </p>
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Попробуйте изменить фильтры или поисковый запрос
              </p>
            </div>
          ) : (
            <div className="space-y-2">
              {filteredModels.map(model => (
              <button
                key={model.id}
                onClick={() => handleModelChange(model.id)}
                disabled={saving || model.id === selectedModel}
                className={`w-full p-3 rounded-xl text-left transition-all ${
                  model.id === selectedModel
                    ? 'bg-[var(--accent-pink)]/20 border-2 border-[var(--accent-pink)]'
                    : 'bg-[var(--glass-bg)] backdrop-blur-[12px] border border-[var(--glass-border)] hover:border-[var(--accent-pink)]/50'
                } disabled:opacity-50`}
              >
                <div className="flex items-start justify-between mb-1">
                  <div className="flex items-center gap-2">
                    <div className="text-[var(--accent-pink)]">
                      {model.provider === 'OpenAI' ? <Square className="w-4 h-4" /> :
                       model.provider === 'Anthropic' ? <Circle className="w-4 h-4" /> :
                       model.provider === 'Google' ? <Triangle className="w-4 h-4" /> :
                       model.provider === 'DeepSeek' ? <Star className="w-4 h-4" /> : <Square className="w-4 h-4" />}
                    </div>
                    <div>
                      <div className="text-sm font-semibold flex items-center gap-2">
                        <div className="flex items-center gap-1">
                          {model.is_recommended && <Star className="w-3 h-3 text-yellow-400" />}
                          <span>{model.name}</span>
                        </div>
                        {model.id === selectedModel && (
                          <Check className="w-4 h-4 text-[var(--accent-pink)]" />
                        )}
                      </div>
                      <div className="text-[10px] text-[var(--text-secondary)]">
                        {model.provider}
                      </div>
                    </div>
                  </div>
                  {model.is_recommended && model.id !== selectedModel && (
                    <div className="px-1.5 py-0.5 rounded-full bg-[var(--accent-pink)]/20 text-yellow-400 text-[9px] font-semibold whitespace-nowrap flex items-center">
                      <Star className="w-3 h-3" />
                    </div>
                  )}
                </div>
                
                <p className="text-[10px] text-[var(--text-secondary)] leading-relaxed">
                  {model.description}
                </p>
              </button>
              ))}
            </div>
          )}
          
          {saving && (
            <div className="mt-3 text-xs text-[var(--accent-pink)] text-center">
              Сохранение...
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
