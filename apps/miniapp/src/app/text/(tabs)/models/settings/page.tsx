'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { backButton } from '@telegram-apps/sdk'
import { useAnalytics } from '@/lib/analytics' // eslint-disable-line @typescript-eslint/no-unused-vars
import { Square, Settings, Star, Circle, Cpu, MessageSquare, Thermometer, Layers, Hash, Repeat, Minimize, TrendingUp, TrendingDown, Dices } from 'lucide-react'

interface ModelInfo {
  id: string
  name: string
  description: string
  provider: string
  context_length: number
  is_recommended: boolean
}

interface ModelSettings {
  systemPrompt: string
  temperature: number
  topP: number
  topK: number
  frequencyPenalty: number
  presencePenalty: number
  repetitionPenalty: number
  minP: number
  topA: number
  seed: number | null
  enableStreaming: boolean
  enableJsonMode: boolean
  enableWebSearch: boolean
}

// Тип для хранения настроек всех моделей
interface AllModelSettings {
  [modelId: string]: ModelSettings
}

const defaultSettings: ModelSettings = {
  systemPrompt: '',
  temperature: 1.0,
  topP: 1.0,
  topK: 0,
  frequencyPenalty: 0.0,
  presencePenalty: 0.0,
  repetitionPenalty: 1.0,
  minP: 0.0,
  topA: 0.0,
  seed: null,
  enableStreaming: true,
  enableJsonMode: false,
  enableWebSearch: false
}

export default function ModelSettingsPage() {
  const router = useRouter()
  const { events } = useAnalytics()
  const [models, setModels] = useState<ModelInfo[]>([])
  const [currentModelId, setCurrentModelId] = useState<string>('')
  const [selectedModelId, setSelectedModelId] = useState<string>('')
  const [allSettings, setAllSettings] = useState<AllModelSettings>({})
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [activeTab, setActiveTab] = useState<'models' | 'settings'>('settings')

  // DEBUG: Логирование перерендеров
  console.log('🔄 [DEBUG] ModelSettingsPage render:', {
    modelsCount: models.length,
    currentModelId,
    selectedModelId,
    loading,
    saving,
    activeTab,
    allSettingsKeys: Object.keys(allSettings)
  })

  useEffect(() => {
    loadSettings()


    // Настраиваем Telegram BackButton
    if (typeof window !== 'undefined' && backButton.mount.isAvailable()) {
      backButton.mount()
      backButton.show()

      const handleBack = () => {
        router.push('/text/models')
      }

      backButton.onClick(handleBack)

      return () => {
        backButton.hide()
        backButton.offClick(handleBack)
      }
    }
  }, [router, events])

  const loadSettings = async () => {
    console.log('🚀 [DEBUG] loadSettings called in ModelSettingsPage')

    try {
      const token = localStorage.getItem('mitai_token')
      if (!token) {
        router.push('/profile')
        return
      }

      console.log('📡 [DEBUG] Making API calls to /api/me and /api/models in ModelSettingsPage')

      // Загружаем список моделей и текущую модель
      const [profileRes, modelsRes] = await Promise.all([
        fetch('/api/me', {
          headers: { 'Authorization': `Bearer ${token}` }
        }),
        fetch('/api/models', {
          headers: { 'Authorization': `Bearer ${token}` }
        })
      ])

      console.log('📡 [DEBUG] API responses in ModelSettingsPage:', {
        profileResOk: profileRes.ok,
        modelsResOk: modelsRes.ok
      })

      if (profileRes.ok && modelsRes.ok) {
        const modelsData = await modelsRes.json()

        setModels(modelsData.models)
        setCurrentModelId(modelsData.current_model_id)
        setSelectedModelId(modelsData.current_model_id)

        // Загружаем настройки для всех моделей из localStorage
        const savedSettings = localStorage.getItem('mitai_model_settings_v2')
        if (savedSettings) {
          const parsed = JSON.parse(savedSettings) as AllModelSettings
          setAllSettings(parsed)
        } else {
          // Инициализируем настройки по умолчанию для текущей модели
          const initialSettings: AllModelSettings = {}
          modelsData.models.forEach((model: ModelInfo) => {
            initialSettings[model.id] = { ...defaultSettings }
          })
          setAllSettings(initialSettings)
        }
      }
    } catch (error) {
      console.error('Error loading settings:', error)
    } finally {
      setLoading(false)
    }
  }

  const saveSettings = async () => {
    if (!selectedModelId) {
      console.error('❌ No model selected')
      return
    }
    
    setSaving(true)
    try {
      const token = localStorage.getItem('mitai_token')
      if (!token) {
        console.error('❌ No auth token found')
        setSaving(false)
        return
      }
      
      const settings = allSettings[selectedModelId]
      if (!settings) {
        console.error('❌ No settings found for selected model')
        setSaving(false)
        return
      }
      
      // DEBUG: Логируем сохраняемые настройки
      console.log('\n🔧 === DEBUG: FRONTEND SETTINGS SAVE ===')
      console.log('📱 Frontend - Сохраняем настройки модели:', selectedModelId)
      console.log('   🌡️  Temperature:', settings.temperature)
      console.log('   🎯 Top P:', settings.topP)
      console.log('   🔢 Top K:', settings.topK)
      console.log('   📊 Frequency Penalty:', settings.frequencyPenalty)
      console.log('   👁️  Presence Penalty:', settings.presencePenalty)
      console.log('   🔄 Repetition Penalty:', settings.repetitionPenalty)
      console.log('   📉 Min P:', settings.minP)
      console.log('   📈 Top A:', settings.topA)
      console.log('   🌱 Seed:', settings.seed)
      console.log('   📝 System Prompt:', settings.systemPrompt ? `"${settings.systemPrompt.substring(0, 50)}..."` : 'None')
      console.log('   ⚡ Streaming:', settings.enableStreaming)
      console.log('   📋 JSON Mode:', settings.enableJsonMode)
      console.log('   🌐 Web Search:', settings.enableWebSearch)
      
      // Сохраняем настройки в localStorage
      localStorage.setItem('mitai_model_settings_v2', JSON.stringify(allSettings))
      console.log('💾 Settings saved to localStorage')
      
      // Сохраняем в API
      const response = await fetch('/api/text/model-settings', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          model_id: selectedModelId,
          settings: {
            systemPrompt: settings.systemPrompt,
            temperature: settings.temperature,
            topP: settings.topP,
            topK: settings.topK,
            frequencyPenalty: settings.frequencyPenalty,
            presencePenalty: settings.presencePenalty,
            repetitionPenalty: settings.repetitionPenalty,
            minP: settings.minP,
            topA: settings.topA,
            seed: settings.seed,
            enableStreaming: settings.enableStreaming,
            enableJsonMode: settings.enableJsonMode,
            enableWebSearch: settings.enableWebSearch
          }
        })
      })
      
      if (response.ok) {
        console.log(`✅ Successfully saved to API: ${selectedModelId}`)
      } else {
        const errorText = await response.text()
        console.error(`❌ API error: ${response.status} - ${errorText}`)
      }
      
      console.log('🔧 === END DEBUG SAVE ===\n')
      
      // Показываем уведомление об успешном сохранении
      setTimeout(() => setSaving(false), 500)
    } catch (error) {
      console.error('❌ Error saving settings:', error)
      setSaving(false)
    }
  }

  const resetToDefaults = () => {
    if (selectedModelId) {
      setAllSettings(prev => ({
        ...prev,
        [selectedModelId]: { ...defaultSettings }
      }))
    }
  }

  const updateSetting = (key: keyof ModelSettings, value: string | number | boolean | null) => {
    if (selectedModelId) {
      console.log(`\n🔨 === DEBUG: SETTING UPDATE ===`)
      console.log(`📱 Frontend - Updating setting for model: ${selectedModelId}`)
      console.log(`🔧 Parameter: ${key}`)
      console.log(`📊 New value: ${value}`)
      console.log(`🔨 === END DEBUG UPDATE ===\n`)
      
      setAllSettings(prev => ({
        ...prev,
        [selectedModelId]: {
          ...(prev[selectedModelId] || defaultSettings),
          [key]: value
        }
      }))
    }
  }

  // Получаем настройки для выбранной модели
  const currentSettings = selectedModelId 
    ? (allSettings[selectedModelId] || defaultSettings)
    : defaultSettings

  // Получаем информацию о выбранной модели
  const selectedModel = models.find(m => m.id === selectedModelId)

  if (loading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-[var(--accent-cyan)] text-lg">Загрузка настроек...</div>
      </div>
    )
  }

  return (
    <div className="">
      <div className="px-4 space-y-4 pt-4">
        {/* Model Selection */}
        <div className="card p-4">
          <div className="flex items-center gap-2 mb-3">
            <Cpu className="w-5 h-5 text-[var(--accent-cyan)]" />
            <h3 className="text-sm font-semibold">Выберите модель для настройки</h3>
          </div>
          
          <select
            value={selectedModelId}
            onChange={(e) => setSelectedModelId(e.target.value)}
            className="input w-full px-3 py-2 text-sm scrollbar-dropdown"
          >
            {models.map(model => (
              <option key={model.id} value={model.id}>
                {model.id === currentModelId ? '★ ' : ''}{model.name} ({model.provider})
              </option>
            ))}
          </select>
          
          {selectedModel && (
            <div className="mt-3 p-2 rounded-lg bg-[var(--glass-bg)] backdrop-blur-[8px] border border-[var(--glass-border)]">
              <div className="text-xs">
                <div className="font-semibold mb-1">
                  {selectedModel.id === currentModelId && '★ Активная модель: '}{selectedModel.name}
                </div>
                <div className="text-[var(--text-secondary)]">{selectedModel.description}</div>
                <div className="text-[var(--text-secondary)] mt-1">
                  Контекст: {selectedModel.context_length.toLocaleString()} токенов
                </div>
              </div>
            </div>
          )}
        </div>

        {/* System Prompt */}
        <div className="card p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <MessageSquare className="w-5 h-5 text-[var(--accent-cyan)]" />
              <h3 className="text-sm font-semibold">Системный промт</h3>
            </div>
            <span className={`text-xs font-mono px-2 py-1 rounded ${
              currentSettings.systemPrompt.length > 1800
                ? 'bg-red-500/20 text-red-400'
                : currentSettings.systemPrompt.length > 1500
                ? 'bg-yellow-500/20 text-yellow-400'
                : 'bg-[var(--glass-bg)] text-[var(--text-secondary)]'
            }`}>
              {currentSettings.systemPrompt.length}/2000
            </span>
          </div>
          <textarea
            value={currentSettings.systemPrompt}
            onChange={(e) => {
              if (e.target.value.length <= 2000) {
                updateSetting('systemPrompt', e.target.value)
              }
            }}
            placeholder="Введите системную инструкцию для AI модели..."
            maxLength={2000}
            className="input w-full h-20 px-3 py-2 text-sm resize-none"
          />
          <p className="text-xs text-[var(--text-secondary)] mt-2">
            Инструкции, которые AI будет учитывать во всех диалогах для этой модели
          </p>
        </div>

        {/* Advanced Parameters */}
        <div className="card p-4">
          <div className="flex items-center gap-2 mb-4">
            <Settings className="w-5 h-5 text-[var(--accent-cyan)]" />
            <h3 className="text-sm font-semibold">Параметры генерации</h3>
          </div>

          <div className="space-y-6">
            {/* Temperature */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <Thermometer className="w-4 h-4" />
                  Temperature
                </label>
                <span className="slider-value text-xs font-mono">
                  {currentSettings.temperature.toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min="0"
                max="2"
                step="0.01"
                value={currentSettings.temperature}
                onChange={(e) => updateSetting('temperature', parseFloat(e.target.value))}
                className="slider-thumb w-full"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Контролирует креативность. 0.0 = детерминированно, 2.0 = очень креативно
              </p>
            </div>

            {/* Top P */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <Layers className="w-4 h-4" />
                  Top P
                </label>
                <span className="slider-value text-xs font-mono">
                  {currentSettings.topP.toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.01"
                value={currentSettings.topP}
                onChange={(e) => updateSetting('topP', parseFloat(e.target.value))}
                className="slider-thumb w-full"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Nucleus sampling: рассматривать только топ P% вероятных токенов
              </p>
            </div>

            {/* Top K */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <Hash className="w-4 h-4" />
                  Top K
                </label>
                <span className="slider-value text-xs font-mono">
                  {currentSettings.topK}
                </span>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                step="1"
                value={currentSettings.topK}
                onChange={(e) => updateSetting('topK', parseInt(e.target.value))}
                className="slider-thumb w-full"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Ограничить выбор до K наиболее вероятных токенов (0 = отключено)
              </p>
            </div>

            {/* Frequency Penalty */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <TrendingDown className="w-4 h-4" />
                  Frequency Penalty
                </label>
                <span className="slider-value text-xs font-mono">
                  {currentSettings.frequencyPenalty.toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min="-2"
                max="2"
                step="0.01"
                value={currentSettings.frequencyPenalty}
                onChange={(e) => updateSetting('frequencyPenalty', parseFloat(e.target.value))}
                className="slider-thumb w-full"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Штраф за частоту повторений. Положительные значения снижают повторы
              </p>
            </div>

            {/* Presence Penalty */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <Circle className="w-4 h-4" />
                  Presence Penalty
                </label>
                <span className="slider-value text-xs font-mono">
                  {currentSettings.presencePenalty.toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min="-2"
                max="2"
                step="0.01"
                value={currentSettings.presencePenalty}
                onChange={(e) => updateSetting('presencePenalty', parseFloat(e.target.value))}
                className="slider-thumb w-full"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Штраф за присутствие токенов в тексте. Способствует новым темам
              </p>
            </div>

            {/* Repetition Penalty */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <Repeat className="w-4 h-4" />
                  Repetition Penalty
                </label>
                <span className="slider-value text-xs font-mono">
                  {currentSettings.repetitionPenalty.toFixed(2)}
                </span>
              </div>
              <input
                type="range"
                min="0"
                max="2"
                step="0.01"
                value={currentSettings.repetitionPenalty}
                onChange={(e) => updateSetting('repetitionPenalty', parseFloat(e.target.value))}
                className="slider-thumb w-full"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Альтернативный штраф за повторения. 1.0 = нет эффекта
              </p>
            </div>

            {/* Min P */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <TrendingDown className="w-4 h-4" />
                  Min P
                </label>
                <span className="slider-value text-xs font-mono">
                  {currentSettings.minP.toFixed(3)}
                </span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.001"
                value={currentSettings.minP}
                onChange={(e) => updateSetting('minP', parseFloat(e.target.value))}
                className="slider-thumb w-full"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Минимальная вероятность для рассмотрения токена
              </p>
            </div>

            {/* Top A */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <TrendingUp className="w-4 h-4" />
                  Top A
                </label>
                <span className="slider-value text-xs font-mono">
                  {currentSettings.topA.toFixed(3)}
                </span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.001"
                value={currentSettings.topA}
                onChange={(e) => updateSetting('topA', parseFloat(e.target.value))}
                className="slider-thumb w-full"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Адаптивный порог отсечения токенов (0 = отключено)
              </p>
            </div>

            {/* Seed */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium flex items-center gap-2">
                  <Square className="w-4 h-4" />
                  Seed
                </label>
                <button
                  onClick={() => updateSetting('seed', Math.floor(Math.random() * 1000000))}
                  className="text-xs btn--secondary px-2 py-1 flex items-center gap-1"
                >
                  <Dices className="w-3 h-3" />
                  Случайный
                </button>
              </div>
              <input
                type="number"
                placeholder="Оставьте пустым для случайного"
                value={currentSettings.seed || ''}
                onChange={(e) => updateSetting('seed', e.target.value ? parseInt(e.target.value) : null)}
                className="input w-full px-3 py-2 text-sm"
              />
              <p className="text-xs text-[var(--text-secondary)] mt-1">
                Фиксированное число для воспроизводимых результатов
              </p>
            </div>
          </div>
        </div>


        {/* Save Button */}
        <div className="card p-4">
          <button
            onClick={saveSettings}
            disabled={saving || !selectedModelId}
            className="btn--primary w-full py-3 disabled:opacity-50"
          >
            <div className="flex items-center justify-center gap-2">
              <Square className="w-4 h-4" />
              {saving ? 'Сохранение...' : 'Сохранить'}
            </div>
          </button>
          
   
        </div>
      </div>
    </div>
  )
}