'use client'

import { useRouter, useSearchParams } from 'next/navigation'
import { Wand2, Play, Image as ImageIcon, Settings, ChevronDown, ChevronUp, Check } from 'lucide-react'
import CategoryNav from '@/components/CategoryNav'
import { useState, useEffect, Suspense, useRef } from 'react'
import { useAuthProtection } from '@/hooks/useAuthProtection'
import PageLoader from '@/components/PageLoader'
import { useVideoStore } from '@/store/videoStore'
import { validateModelParameters, getModelConfig, getParameterOptions, getModelDisplayName, calculatePrice, VIDEO_MODELS, getDefaultParameters } from '@/config/videoModels'
import { getUserData } from '@/lib/auth'

function VideoGenerateContent() {
  const router = useRouter()
  const searchParams = useSearchParams()
  const { isLoading, isAuthenticated } = useAuthProtection()
  const { startGeneration, activeModel, setActiveModel, modelSettings, updateModelSettings } = useVideoStore()
  const modelConfig = getModelConfig(activeModel)
  
  // Get user balance
  const [userBalance, setUserBalance] = useState<number | null>(null)
  
  useEffect(() => {
    const userData = getUserData()
    // @ts-expect-error balance_tokens might not be in type definition yet but is in API response
    if (userData && typeof userData.balance_tokens !== 'undefined') {
      // @ts-expect-error balance_tokens access
      setUserBalance(userData.balance_tokens) // Convert cents to rubles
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
  const [mode, setMode] = useState<'txt2video' | 'img2video'>('txt2video')

  // Enforce supported modes
  useEffect(() => {
    if (modelConfig?.supportedModes && !modelConfig.supportedModes.includes(mode)) {
      if (modelConfig.supportedModes.length > 0) {
        setMode(modelConfig.supportedModes[0])
      }
    }
  }, [activeModel, modelConfig, mode])

  // Set default values for veo-3.1-fast-enhanced
  useEffect(() => {
    if (activeModel === 'veo-3.1-fast-enhanced') {
      updateModelSettings(activeModel, {
        orientation: 'portrait',
        duration: '8'
      })
    }
  }, [activeModel, updateModelSettings])

  const [enhancePrompt, setEnhancePrompt] = useState(true)
  const [isEnhancing, setIsEnhancing] = useState(false)
  const [imageUrl, setImageUrl] = useState('')
  const [showSettings, setShowSettings] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [seed, setSeed] = useState<number | undefined>(undefined)
  const [isModelDropdownOpen, setIsModelDropdownOpen] = useState(false)
  const dropdownRef = useRef<HTMLDivElement>(null)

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
    const modeParam = searchParams.get('mode')
    
    // Handle "Continue" mode via localStorage
    if (modeParam === 'continue') {
      try {
        const data = localStorage.getItem('mitai_video_continue_data')
        if (data) {
          const parsed = JSON.parse(data)
          if (parsed.prompt) setPrompt(parsed.prompt)
          if (parsed.model) {
            setActiveModel(parsed.model)
            // Ensure settings are loaded for this model
            if (!modelSettings[parsed.model]) {
              // Trigger a re-render or update if needed, though setActiveModel should handle it
            }
          }
          const initVideo = parsed.init_video || parsed.first_frame_url
          if (initVideo) {
            setImageUrl(initVideo)
            setMode('img2video')
          }
          // Clear after use
          localStorage.removeItem('mitai_video_continue_data')
        }
      } catch (e) {
        console.error('Failed to load continue data:', e)
      }
      return
    }

    const urlPrompt = searchParams.get('prompt')
    const urlModel = searchParams.get('model')
    const urlSeed = searchParams.get('seed')
    const urlAspectRatio = searchParams.get('aspect_ratio')
    const urlDuration = searchParams.get('duration')
    const urlFirstFrame = searchParams.get('init_video') || searchParams.get('first_frame_url') || searchParams.get('image_url')

    if (urlModel) {
      setActiveModel(urlModel)
    } else {
      // Ensure activeModel is set to default or current store value
      // This is redundant if store already has it, but good for clarity
      // setActiveModel(activeModel)
    }
    if (urlPrompt) setPrompt(urlPrompt)
    if (urlSeed) setSeed(parseInt(urlSeed))
    
    const updates: Record<string, unknown> = {}
    if (urlAspectRatio) updates.aspectRatio = urlAspectRatio
    if (urlDuration) updates.duration = urlDuration
    
    if (Object.keys(updates).length > 0) {
      // Use urlModel if available, otherwise activeModel (which might not be updated yet in this render cycle)
      updateModelSettings(urlModel || activeModel, updates)
    }

    if (urlFirstFrame) {
      setImageUrl(urlFirstFrame)
      setMode('img2video')
    }
  }, [searchParams, activeModel, updateModelSettings, setActiveModel])

  // Validate parameters during render
  const currentSettings = modelSettings[activeModel] || {}
  const paramsToValidate = {
    ...currentSettings,
    prompt: prompt,
    // Use the correct image field name based on model config
    ...(mode === 'img2video' && imageUrl ? {
      image: imageUrl,
      start_image: imageUrl, // Some models use start_image
      input_reference: imageUrl, // For sora-2-enhanced
    } : {})
  }
  const validation = validateModelParameters(activeModel, paramsToValidate, mode)
  
  console.log('Validation state:', {
    activeModel,
    mode,
    hasPrompt: !!prompt,
    hasImage: !!imageUrl,
    validation,
    paramsToValidate
  })
  
  // Filter out prompt validation error since it's handled by the main UI
  // Also filter out image validation error to avoid annoying popup, but keep button disabled
  const validationErrors = validation.errors.filter(e => !e.includes('Промпт') && !e.includes('Изображение'))
  
  // Consider valid if:
  // 1. All validation passed
  // 2. Only prompt error (handled by button's prompt check)
  // 3. In img2video mode with image - ignore image validation errors
  const hasOnlyPromptError = validation.errors.length === 1 && validation.errors[0].includes('Промпт')
  const hasImageForImgMode = mode === 'img2video' && imageUrl
  const isValid = validation.valid || hasOnlyPromptError || (hasImageForImgMode && prompt && validationErrors.length === 0)

  // Calculate price
  const pricePerSecond = calculatePrice(activeModel, currentSettings)
  const durationVal = currentSettings.duration || currentSettings.seconds
  const duration = typeof durationVal === 'string' ? parseInt(durationVal) : (typeof durationVal === 'number' ? durationVal : 0)
  const totalPrice = parseFloat((pricePerSecond * duration).toFixed(2))
  
  const hasInsufficientBalance = userBalance !== null && userBalance < totalPrice

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) {
      const reader = new FileReader()
      reader.onloadend = () => {
        setImageUrl(reader.result as string)
      }
      reader.readAsDataURL(file)
    }
  }

  const handleSettingChange = (key: string, value: string | number | boolean) => {
    const updates: Record<string, unknown> = { [key]: value }

    // Auto-switch to Pro mode if required by parameter
    const config = getModelConfig(activeModel)
    if (config?.parameters[key]?.requiresPro && value) {
      updates['mode'] = 'pro'
    }

    updateModelSettings(activeModel, updates)
  }

  const handleGenerate = async () => {
    if (!isValid || !prompt) return
    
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

    await startGeneration(finalPrompt, {
      mode,
      image: mode === 'img2video' ? imageUrl : undefined,
      seed: seed
    })
    
    setIsSubmitting(false)
    // Redirect to main page to show background progress
    router.push('/video')
  }

  const randomizeSeed = () => {
    setSeed(Math.floor(Math.random() * 2147483647))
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
    
    // Reset mode if not supported by new model
    const newModelConfig = getModelConfig(modelId)
    if (newModelConfig?.supportedModes && !newModelConfig.supportedModes.includes(mode)) {
      if (newModelConfig.supportedModes.length > 0) {
        setMode(newModelConfig.supportedModes[0])
      }
    }
    
    // Clear image if switching to txt2video only model
    if (mode === 'img2video' && newModelConfig?.supportedModes && !newModelConfig.supportedModes.includes('img2video')) {
      setImageUrl('')
    }
    
    // Close dropdown
    setIsModelDropdownOpen(false)
  }

  // Sort models: recommended first, then alphabetically
  const sortedModels = Object.entries(VIDEO_MODELS).sort(([, a], [, b]) => {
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
        <h1 className="text-lg font-bold">Создание видео</h1>
        {/* Mode Selection */}
        <div className="grid grid-cols-2 gap-2 p-1 bg-white/5 rounded-xl">
          <button
            onClick={() => setMode('txt2video')}
            disabled={!modelConfig?.supportedModes?.includes('txt2video')}
            className={`py-2 rounded-lg text-sm font-medium transition-all flex items-center justify-center gap-2 ${
              mode === 'txt2video'
                ? 'bg-[var(--accent-cyan)] text-black shadow-lg'
                : !modelConfig?.supportedModes?.includes('txt2video')
                ? 'text-white/20 cursor-not-allowed'
                : 'text-[var(--text-secondary)] hover:text-white'
            }`}
          >
            <Wand2 className="w-4 h-4" />
            Текст
          </button>
          <button
            onClick={() => setMode('img2video')}
            disabled={!modelConfig?.supportedModes?.includes('img2video')}
            className={`py-2 rounded-lg text-sm font-medium transition-all flex items-center justify-center gap-2 ${
              mode === 'img2video'
                ? 'bg-[var(--accent-cyan)] text-black shadow-lg'
                : !modelConfig?.supportedModes?.includes('img2video')
                ? 'text-white/20 cursor-not-allowed'
                : 'text-[var(--text-secondary)] hover:text-white'
            }`}
          >
            <ImageIcon className="w-4 h-4" />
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

        {/* Prompt Input */}
        <div className="space-y-2">
          <div className="flex justify-between items-center">
            <label className="text-sm font-medium text-[var(--text-secondary)]">
              Описание видео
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
            placeholder="Опишите, что должно происходить в видео..."
            className={`w-full h-32 bg-white/5 border rounded-xl p-4 text-sm focus:outline-none resize-none placeholder:text-white/20 ${
              prompt.length > 1800
                ? 'border-red-500/50 focus:border-red-500'
                : prompt.length > 1500
                ? 'border-yellow-500/50 focus:border-yellow-500'
                : 'border-white/10 focus:border-[var(--accent-cyan)]'
            }`}
          />
        </div>

        {/* Image Upload (if img2video) */}
        {mode === 'img2video' && (
          <div className="space-y-2">
            <label className="text-sm font-medium text-[var(--text-secondary)]">
              Исходное изображение
            </label>
            <div className="relative h-32 border-2 border-dashed border-white/10 rounded-xl flex flex-col items-center justify-center text-[var(--text-secondary)] hover:border-[var(--accent-cyan)]/50 hover:bg-white/5 transition-all cursor-pointer overflow-hidden">
              <input
                type="file"
                accept="image/jpeg, image/png, image/webp"
                onChange={handleFileChange}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer z-10"
              />
              {imageUrl ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={imageUrl} alt="Preview" className="h-full w-full object-cover" />
              ) : (
                <>
                  <ImageIcon className="w-8 h-8 mb-2 opacity-50" />
                  <span className="text-xs">Нажмите для загрузки</span>
                </>
              )}
            </div>
          </div>
        )}

        {/* Warning for Sora-2 Enhanced with Image */}
        {activeModel === 'sora-2-enhanced' && imageUrl && (
          <div className="p-4 bg-yellow-500/10 border border-yellow-500/20 rounded-xl flex items-start gap-3">
            <div className="w-5 h-5 rounded-full bg-yellow-500/20 flex items-center justify-center flex-shrink-0 mt-0.5">
              <span className="text-yellow-500 text-xs">!</span>
            </div>
            <div className="text-sm text-yellow-200">
              Загрузка изображений, содержащие образы людей, в настоящее время не поддерживается.
            </div>
          </div>
        )}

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

                // Skip parameters not visible in current mode
                if (paramConfig.visibleInModes && !paramConfig.visibleInModes.includes(mode)) {
                  return null
                }

                // Handle Select Inputs
                if (paramConfig.type === 'select' || (!paramConfig.type && paramConfig.options)) {
                  const options = getParameterOptions(activeModel, paramKey)
                  if (!options || options.length === 0) return null

                  const getGridCols = (count: number) => {
                    if (count <= 2) return 'grid-cols-2'
                    if (count <= 3) return 'grid-cols-3'
                    if (count <= 4) return 'grid-cols-4'
                    return 'grid-cols-2'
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

                // Handle Integer Inputs (like duration for Veo)
                if (paramConfig.type === 'integer' && paramConfig.options) {
                  const options = getParameterOptions(activeModel, paramKey)
                  if (!options || options.length === 0) return null

                  // Check if duration should be disabled for veo-3.1-fast-enhanced
                  const isDurationDisabled = activeModel === 'veo-3.1-fast-enhanced' && paramKey === 'duration'

                  return (
                    <div key={paramKey}>
                      <label className="block text-sm font-medium text-[var(--text-secondary)] mb-2">
                        {paramConfig.label}
                      </label>
                      <div className="grid grid-cols-3 gap-2">
                        {options.map((option) => (
                          <button
                            key={option.value}
                            onClick={() => handleSettingChange(paramKey, option.value)}
                            disabled={isDurationDisabled}
                            className={`py-2 rounded-lg font-medium transition-all border text-sm ${
                              currentSettings[paramKey] === option.value
                                ? 'bg-[var(--accent-cyan)]/20 border-[var(--accent-cyan)] text-[var(--accent-cyan)]'
                                : isDurationDisabled
                                ? 'bg-white/5 border-transparent text-white/30 cursor-not-allowed'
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

                // Handle Image Inputs (File Upload)
                if (paramConfig.type === 'image') {
                  // Skip start_image/image if we are in img2video mode as it's handled by main UI
                  // Also skip if it's explicitly marked as required for img2video mode (likely the main input)
                  if (mode === 'img2video') {
                    if (paramKey === 'start_image' || paramKey === 'image') return null
                    if (paramConfig.requiredForModes?.includes('img2video')) return null
                  }

                  return (
                    <div key={paramKey}>
                      <label className="block text-sm font-medium text-[var(--text-secondary)] mb-2">
                        {paramConfig.label}
                      </label>
                      <div className="relative">
                        <input
                          type="file"
                          accept="image/jpeg, image/png, image/webp"
                          onChange={(e) => {
                            const file = e.target.files?.[0]
                            if (file) {
                              const reader = new FileReader()
                              reader.onloadend = () => {
                                handleSettingChange(paramKey, reader.result as string)
                              }
                              reader.readAsDataURL(file)
                            }
                          }}
                          className="hidden"
                          id={`file-${paramKey}`}
                        />
                        <label
                          htmlFor={`file-${paramKey}`}
                          className="flex items-center justify-center w-full h-32 border-2 border-dashed border-white/10 rounded-lg cursor-pointer hover:border-[var(--accent-cyan)]/50 hover:bg-white/5 transition-all overflow-hidden"
                        >
                          {currentSettings[paramKey] ? (
                            // eslint-disable-next-line @next/next/no-img-element
                            <img
                              src={currentSettings[paramKey] as string}
                              alt={paramConfig.label}
                              className="w-full h-full object-cover"
                            />
                          ) : (
                            <div className="text-center text-[var(--text-secondary)]">
                              <div className="text-xs">Нажмите для загрузки</div>
                            </div>
                          )}
                        </label>
                        {!!currentSettings[paramKey] && (
                          <button
                            onClick={() => handleSettingChange(paramKey, '')}
                            className="absolute top-2 right-2 p-1 bg-black/50 rounded-full hover:bg-black/70 text-white text-xs"
                          >
                            ✕
                          </button>
                        )}
                      </div>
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
                {hasInsufficientBalance ? 'Недостаточно средств' : `Создать видео (${totalPrice} ₽)`}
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

export default function VideoGeneratePage() {
  return (
    <Suspense fallback={<PageLoader />}>
      <VideoGenerateContent />
    </Suspense>
  )
}