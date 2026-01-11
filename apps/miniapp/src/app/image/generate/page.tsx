'use client'

import { useRouter, useSearchParams } from 'next/navigation'
import { Wand2, Play, Settings, ChevronDown, ChevronUp, Check, Image as ImageIcon, X, Upload } from 'lucide-react'
import CategoryNav from '@/components/CategoryNav'
import { useState, useEffect, Suspense, useRef } from 'react'
import { useAuthProtection } from '@/hooks/useAuthProtection'
import PageLoader from '@/components/PageLoader'
import { useImageStore } from '@/store/imageStore'
import { validateModelParameters, getModelConfig, getParameterOptions, getModelDisplayName, calculatePrice, IMAGE_MODELS, getDefaultParameters } from '@/config/imageModels'
import { getUserData } from '@/lib/auth'

function ImageGenerateContent() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const { isLoading, isAuthenticated } = useAuthProtection()
  const { startGeneration, activeModel, setActiveModel, modelSettings, updateModelSettings } = useImageStore()
  const modelConfig = getModelConfig(activeModel)
  
  // Get user balance
  const [userBalance, setUserBalance] = useState<number | null>(null)
  
  useEffect(() => {
    const userData = getUserData()
    // @ts-expect-error balance_tokens might not be in type definition yet but is in API response
    if (userData && typeof userData.balance_tokens !== 'undefined') {
      // @ts-expect-error balance_tokens access
      setUserBalance(userData.balance_tokens / 100) // Convert cents to rubles
    } else {
      // Fallback: fetch profile if balance not in local storage
      fetch('/api/me/', { headers: { 'Authorization': `Bearer ${localStorage.getItem('mitai_token')}` } })
        .then(res => res.ok ? res.json() : null)
        .then(data => {
          if (data && typeof data.balance !== 'undefined') {
            setUserBalance(data.balance)
          }
        })
        .catch(console.error)
    }
  }, [])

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
  
  const [prompt, setPrompt] = useState('')
  const [enhancePrompt, setEnhancePrompt] = useState(true)
  const [isEnhancing, setIsEnhancing] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [isModelDropdownOpen, setIsModelDropdownOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)
  
  const [activeTab, setActiveTab] = useState<'text' | 'image'>('text')
  const [selectedImage, setSelectedImage] = useState<string | null>(null)
  const [isSourceLoading, setIsSourceLoading] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsModelDropdownOpen(false)
      }
    }

    if (isModelDropdownOpen) {
      document.addEventListener('mousedown', handleClickOutside)
      return () => document.removeEventListener('mousedown', handleClickOutside)
    }
  }, [isModelDropdownOpen])

  // Initialize from URL params
  useEffect(() => {
    const urlPrompt = searchParams.get('prompt')
    const urlModel = searchParams.get('model')
    const urlAspectRatio = searchParams.get('aspect_ratio')
    const continueFrom = searchParams.get('continueFrom')

    if (urlModel) {
      setActiveModel(urlModel)
    }
    if (urlPrompt) setPrompt(urlPrompt)
    
    const updates: Record<string, unknown> = {}
    if (urlAspectRatio) updates.aspectRatio = urlAspectRatio
    
    if (Object.keys(updates).length > 0) {
      updateModelSettings(urlModel || activeModel, updates)
    }

    // Handle continue workflow
    if (continueFrom) {
      setActiveTab('image') // Switch tab immediately
      const fetchSource = async () => {
        setIsSourceLoading(true)
        try {
          const token = localStorage.getItem('mitai_token')
          const res = await fetch(`/api/miniapp/image/status/${continueFrom}`, {
            headers: { 'Authorization': `Bearer ${token}` }
          })
          if (res.ok) {
            const data = await res.json()
            if (data.prompt) setPrompt(data.prompt)
            
            // Try to load image (prefer thumbnail)
            const imageUrl = data.thumbnail_s3_presigned_url || data.s3_presigned_url || data.output_image_url
            if (imageUrl) {
              try {
                const imgRes = await fetch(imageUrl)
                const blob = await imgRes.blob()
                const reader = new FileReader()
                reader.onloadend = () => {
                  setSelectedImage(reader.result as string)
                  setIsSourceLoading(false)
                }
                reader.readAsDataURL(blob)
              } catch (e) {
                console.error("Failed to load source image blob", e)
                setIsSourceLoading(false)
              }
            } else {
              setIsSourceLoading(false)
            }
          } else {
            setIsSourceLoading(false)
          }
        } catch (e) {
          console.error("Failed to load source image", e)
          setIsSourceLoading(false)
        }
      }
      fetchSource()
    }
  }, [searchParams, activeModel, updateModelSettings, setActiveModel])

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    console.log('[File Upload] Change event triggered')
    const file = e.target.files?.[0]
    
    if (!file) {
      console.log('[File Upload] No file selected')
      return
    }
    
    console.log('[File Upload] File selected:', {
      name: file.name,
      type: file.type,
      size: file.size
    })
    
    // Validate size (e.g. 10MB)
    if (file.size > 10 * 1024 * 1024) {
      alert('Файл слишком большой (макс. 10MB)')
      return
    }
    
    const reader = new FileReader()
    reader.onloadend = () => {
      console.log('[File Upload] FileReader complete, data length:', (reader.result as string)?.length)
      setSelectedImage(reader.result as string)
    }
    reader.onerror = (error) => {
      console.error('[File Upload] FileReader error:', error)
    }
    reader.readAsDataURL(file)
  }

  // Validate parameters during render
  const currentSettings = modelSettings[activeModel] || {}
  const paramsToValidate = {
    ...currentSettings,
    prompt: prompt,
  }
  const validation = validateModelParameters(activeModel, paramsToValidate)
  
  // Filter out prompt validation error since it's handled by the main UI
  const validationErrors = validation.errors.filter(e => !e.includes('Промпт'))
  
  const hasOnlyPromptError = validation.errors.length === 1 && validation.errors[0].includes('Промпт')
  const isValid = validation.valid || hasOnlyPromptError

  // Calculate price
  const totalPrice = calculatePrice(activeModel, currentSettings)
  
  const hasInsufficientBalance = userBalance !== null && userBalance < totalPrice

  const handleSettingChange = (key: string, value: string | number | boolean) => {
    const updates: Record<string, unknown> = { [key]: value }
    updateModelSettings(activeModel, updates)
  }

  const handleGenerate = async () => {
    console.log('[Image Generate] handleGenerate called', {
      isValid,
      hasPrompt: !!prompt,
      activeTab,
      hasImage: !!selectedImage
    })
    
    if (!isValid || !prompt) {
      console.log('[Image Generate] Validation failed, returning')
      return
    }
    
    setIsSubmitting(true)
    let finalPrompt = prompt

    if (enhancePrompt) {
      setIsEnhancing(true)
      try {
        const res = await fetch('/api/enhance-prompt', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ prompt })
        })
        if (res.ok) {
          const data = await res.json()
          if (data.enhancedPrompt) {
            finalPrompt = data.enhancedPrompt
            setPrompt(finalPrompt) // Update UI to show enhanced prompt
          }
        }
      } catch (e) {
        console.error("Failed to enhance prompt", e)
      } finally {
        setIsEnhancing(false)
      }
    }

    console.log('[Image Generate] Calling startGeneration', {
      promptLength: finalPrompt.length,
      hasImage: activeTab === 'image' && !!selectedImage,
      imageDataLength: selectedImage?.length
    })
    
    try {
      await startGeneration(finalPrompt, {}, activeTab === 'image' ? selectedImage : null)
      console.log('[Image Generate] startGeneration completed successfully')
    } catch (error) {
      console.error('[Image Generate] startGeneration failed:', error)
    }
    
    setIsSubmitting(false)
    // Redirect to main page to show background progress
    router.push('/image')
  }

  const handleModelSelect = (modelId: string) => {
    if (modelId === activeModel) {
      setIsModelDropdownOpen(false)
      return
    }
    
    // Update active model
    setActiveModel(modelId)
    
    // Reset settings to defaults for new model
    const defaults = getDefaultParameters(modelId)
    updateModelSettings(modelId, defaults)
    
    // Close dropdown
    setIsModelDropdownOpen(false)
  }

  // Sort models: recommended first, then alphabetically
  const sortedModels = Object.entries(IMAGE_MODELS).sort(([, a], [, b]) => {
    if (a.is_recommended && !b.is_recommended) return -1
    if (!a.is_recommended && b.is_recommended) return 1
    return a.name.localeCompare(b.name)
  })

  if (isLoading || !isAuthenticated) {
    return <PageLoader />
  }

  return (
    <div className="min-h-screen bg-black text-[var(--text-primary)] pb-32">
      <div className="px-4 pt-6 space-y-6 pb-24">
        <h1 className="text-lg font-bold">Создание изображения</h1>

        {/* Tabs */}
        <div className="flex p-1 bg-white/5 rounded-xl">
          <button
            onClick={() => setActiveTab('text')}
            className={`flex-1 py-2 text-sm font-medium rounded-lg transition-all ${
              activeTab === 'text'
                ? 'bg-[var(--accent-cyan)] text-black shadow-lg'
                : 'text-[var(--text-secondary)] hover:text-white'
            }`}
          >
            Текст
          </button>
          <button
            onClick={() => setActiveTab('image')}
            className={`flex-1 py-2 text-sm font-medium rounded-lg transition-all ${
              activeTab === 'image'
                ? 'bg-[var(--accent-cyan)] text-black shadow-lg'
                : 'text-[var(--text-secondary)] hover:text-white'
            }`}
          >
            Картинка
          </button>
        </div>

        {/* Model Selector Dropdown */}
        <div className="relative" ref={dropdownRef}>
          <button
            onClick={() => setIsModelDropdownOpen(!isModelDropdownOpen)}
            className="w-full flex items-center justify-between p-4 bg-white/5 rounded-xl hover:bg-white/10 transition-all border border-white/10 hover:border-[var(--accent-cyan)]/50"
          >
            <div className="flex items-center gap-2">
              <span className="text-sm text-[var(--text-secondary)]">Модель:</span>
              <span className="text-sm font-medium text-[var(--accent-cyan)]">
                {getModelDisplayName(activeModel)}
              </span>
              {modelConfig?.is_recommended && <span className="text-yellow-400">⭐</span>}
            </div>
            <ChevronDown className={`w-4 h-4 text-[var(--text-secondary)] transition-transform ${
              isModelDropdownOpen ? 'rotate-180' : ''
            }`} />
          </button>

          {/* Dropdown Menu */}
          {isModelDropdownOpen && (
            <div className="absolute top-full left-0 right-0 mt-2 bg-[#1a1a1a] border border-white/10 rounded-xl overflow-hidden shadow-2xl z-50 animate-in fade-in slide-in-from-top-2 duration-200">
              <div className="max-h-[400px] overflow-y-auto">
                {sortedModels.map(([modelId, model]) => (
                  <button
                    key={modelId}
                    onClick={() => handleModelSelect(modelId)}
                    className={`w-full p-4 flex items-center justify-between hover:bg-white/10 transition-colors border-b border-white/5 last:border-b-0 ${
                      modelId === activeModel ? 'bg-[var(--accent-cyan)]/10' : ''
                    }`}
                  >
                    <div className="flex flex-col items-start gap-1">
                      <div className="flex items-center gap-2">
                        <span className={`text-sm font-medium ${
                          modelId === activeModel ? 'text-[var(--accent-cyan)]' : 'text-white'
                        }`}>
                          {model.name}
                        </span>
                        {model.is_recommended && <span className="text-yellow-400 text-xs">⭐</span>}
                      </div>
                      <span className="text-xs text-[var(--text-secondary)] text-left">
                        {model.description}
                      </span>
                      <div className="flex gap-1 mt-1 flex-wrap">
                        {model.tags.map(tag => (
                          <span key={tag} className="text-xs px-2 py-0.5 bg-white/5 rounded text-[var(--text-secondary)]">
                            {tag}
                          </span>
                        ))}
                      </div>
                    </div>
                    {modelId === activeModel && (
                      <Check className="w-5 h-5 text-[var(--accent-cyan)] flex-shrink-0" />
                    )}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Image Upload (only for Image tab) */}
        {activeTab === 'image' && (
          <div className="space-y-2">
            <label className="text-sm font-medium text-[var(--text-secondary)]">
              Исходное изображение
            </label>
            <div
              onClick={() => fileInputRef.current?.click()}
              className="relative h-32 border-2 border-dashed border-white/10 rounded-xl flex flex-col items-center justify-center text-[var(--text-secondary)] hover:border-[var(--accent-cyan)]/50 hover:bg-white/5 transition-all cursor-pointer overflow-hidden"
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg, image/png, image/webp"
                onChange={handleFileChange}
                className="hidden"
              />
              {selectedImage ? (
                <img src={selectedImage} alt="Preview" className="h-full w-full object-cover" />
              ) : (
                <>
                  <Upload className="w-8 h-8 mb-2 opacity-50" />
                  <span className="text-xs">Нажмите для загрузки</span>
                </>
              )}
            </div>
          </div>
        )}

        {/* Prompt Input */}
        <div className="space-y-2">
          <div className="flex justify-between items-center">
            <label className="text-sm font-medium text-[var(--text-secondary)]">
              Описание изображения
            </label>
            <span className={`text-xs font-mono px-2 py-1 rounded ${
              prompt.length > 1800
                ? 'bg-red-500/20 text-red-400'
                : prompt.length > 1500
                ? 'bg-yellow-500/20 text-yellow-400'
                : 'bg-[var(--glass-bg)] text-[var(--text-secondary)]'
            }`}>
              {prompt.length}/2000
            </span>
          </div>
          <textarea
            value={prompt}
            onChange={(e) => {
              if (e.target.value.length <= 2000) {
                setPrompt(e.target.value)
              }
            }}
            maxLength={2000}
            placeholder="Опишите, что должно быть на изображении..."
            className={`w-full h-32 bg-white/5 border rounded-xl p-4 text-sm focus:outline-none resize-none placeholder:text-white/20 ${
              prompt.length > 1800
                ? 'border-red-500/50 focus:border-red-500'
                : prompt.length > 1500
                ? 'border-yellow-500/50 focus:border-yellow-500'
                : 'border-white/10 focus:border-[var(--accent-cyan)]'
            }`}
          />
        </div>

        {/* Settings Section */}
        <div className="bg-white/5 rounded-xl overflow-hidden">
          <button
            onClick={() => setShowSettings(!showSettings)}
            className="w-full p-4 flex items-center justify-between text-sm font-medium hover:bg-white/5 transition-colors"
          >
            <div className="flex items-center gap-2">
              <Settings className="w-4 h-4" />
              Настройки генерации
            </div>
            {showSettings ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
          
          {showSettings && (
            <div className="p-4 pt-0 space-y-4 border-t border-white/5 mt-4">
              {modelConfig?.parameters && Object.entries(modelConfig.parameters).map(([paramKey, paramConfig]) => {
                // Skip hidden parameters and prompt
                if (paramConfig.hidden || paramKey === 'prompt') return null

                // Handle Select Inputs
                if (paramConfig.type === 'select' || (!paramConfig.type && paramConfig.options)) {
                  const options = getParameterOptions(activeModel, paramKey)
                  if (!options || options.length === 0) return null

                  const getGridCols = (count: number) => {
                    if (count <= 2) return 'grid-cols-2'
                    if (count <= 3) return 'grid-cols-3'
                    if (count <= 4) return 'grid-cols-4'
                    return 'grid-cols-3' // Default for aspect ratios
                  }

                  const getButtonSize = (count: number) => {
                    return count > 4 ? 'text-xs' : 'text-sm'
                  }

                  return (
                    <div key={paramKey}>
                      <label className="block text-sm font-medium text-[var(--text-secondary)] mb-2">
                        {paramConfig.label}
                      </label>
                      <div className={`grid ${getGridCols(options.length)} gap-2`}>
                        {options.map((option) => (
                          <button
                            key={option.value}
                            onClick={() => handleSettingChange(paramKey, option.value)}
                            className={`py-2 rounded-lg font-medium transition-all border ${getButtonSize(options.length)} ${
                              currentSettings[paramKey] === option.value
                                ? 'bg-[var(--accent-cyan)]/20 border-[var(--accent-cyan)] text-[var(--accent-cyan)]'
                                : 'bg-white/5 border-transparent hover:bg-white/10'
                            }`}
                          >
                            {option.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  )
                }

                // Handle Text Inputs
                if (paramConfig.type === 'text') {
                  return (
                    <div key={paramKey}>
                      <label className="block text-sm font-medium text-[var(--text-secondary)] mb-2">
                        {paramConfig.label}
                      </label>
                      <input
                        type="text"
                        value={(currentSettings[paramKey] as string) || ''}
                        onChange={(e) => handleSettingChange(paramKey, e.target.value)}
                        placeholder={paramConfig.placeholder}
                        className="w-full bg-white/5 border border-white/10 rounded-lg px-4 py-2 text-sm focus:outline-none focus:border-[var(--accent-cyan)] transition-colors"
                      />
                    </div>
                  )
                }

                return null
              })}
            </div>
          )}
        </div>

        {/* Enhance Toggle */}
        <div className="flex items-center justify-between p-4 bg-white/5 rounded-xl">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-purple-500/20 flex items-center justify-center">
              <Wand2 className="w-4 h-4 text-purple-400" />
            </div>
            <div>
              <div className="text-sm font-medium">Улучшить промпт</div>
              <div className="text-xs text-[var(--text-secondary)]">AI сделает описание детальнее</div>
            </div>
          </div>
          <button
            onClick={() => setEnhancePrompt(!enhancePrompt)}
            className={`w-12 h-6 rounded-full transition-colors relative ${
              enhancePrompt ? 'bg-[var(--accent-cyan)]' : 'bg-white/10'
            }`}
          >
            <div className={`w-4 h-4 rounded-full bg-white absolute top-1 transition-all ${
              enhancePrompt ? 'left-7' : 'left-1'
            }`} />
          </button>
        </div>

        {/* Validation Errors */}
        {validationErrors.length > 0 && (
          <div className="p-4 bg-red-500/10 border border-red-500/20 rounded-xl space-y-1">
            {validationErrors.map((error, index) => (
              <div key={index} className="text-sm text-red-400 flex items-center gap-2">
                <div className="w-1.5 h-1.5 rounded-full bg-red-400" />
                {error}
              </div>
            ))}
          </div>
        )}

        {/* Generate Button */}
        <div className="space-y-2">
          <button
            onClick={handleGenerate}
            disabled={!isValid || !prompt || isSubmitting || isEnhancing || hasInsufficientBalance}
            className={`w-full py-4 rounded-xl font-bold text-lg flex items-center justify-center gap-2 transition-all ${
              !isValid || !prompt || isSubmitting || isEnhancing || hasInsufficientBalance
                ? 'bg-white/10 text-white/30 cursor-not-allowed'
                : 'bg-gradient-to-r from-pink-500 to-rose-500 text-white shadow-[0_0_20px_rgba(244,63,94,0.4)] hover:shadow-[0_0_30px_rgba(244,63,94,0.6)]'
            }`}
          >
            {isSubmitting || isEnhancing ? (
              <>
                <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                {isEnhancing ? 'Улучшение промпта...' : 'Запуск генерации...'}
              </>
            ) : (
              <>
                <Play className="w-5 h-5 fill-current" />
                {hasInsufficientBalance ? 'Недостаточно средств' : `Создать (${totalPrice} ₽)`}
              </>
            )}
          </button>
          
          {hasInsufficientBalance && (
            <div className="text-center text-sm text-red-400">
              Ваш баланс: {userBalance?.toFixed(2)} ₽. Требуется: {totalPrice} ₽.
              <br />
              <button
                onClick={() => router.push('/profile')}
                className="text-[var(--accent-cyan)] hover:underline mt-1"
              >
                Пополнить баланс
              </button>
            </div>
          )}
        </div>
      </div>

      <CategoryNav />
    </div>
  )
}

export default function ImageGeneratePage() {
  return (
    <Suspense fallback={<PageLoader />}>
      <ImageGenerateContent />
    </Suspense>
  )
}
