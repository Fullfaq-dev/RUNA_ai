'use client'

import { useState, useEffect, useCallback, useMemo } from 'react'
import { useRouter } from 'next/navigation'
import { backButton, hapticFeedbackSelectionChanged } from '@telegram-apps/sdk'
import { useAnalytics } from '@/lib/analytics' // eslint-disable-line @typescript-eslint/no-unused-vars
import { getUserData, getToken, authHeaders } from '@/lib/auth'
import { Brain, Palette, Bot, User, Briefcase, FileText, Save, Database, Settings, ChevronRight, Circle, Square, Triangle, Globe } from 'lucide-react'

interface AppSettings {
  language: string
  aiMemory: boolean
  notifications: boolean
  theme: string
  enablePersonalization: boolean
  isPublic: boolean
  aiPersonality: string
  userNickname: string
  userProfession: string
  userDetails: string
}

const defaultSettings: AppSettings = {
  language: 'ru',
  aiMemory: false,          // Память ИИ выключена по умолчанию
  notifications: true,
  theme: 'dark',
  enablePersonalization: false,  // Персонализация выключена по умолчанию
  isPublic: false,
  aiPersonality: 'Дружелюбный',
  userNickname: '',
  userProfession: '',
  userDetails: ''
}

export default function SettingsPage() {
  const router = useRouter()
  const { events } = useAnalytics()
  const [settings, setSettings] = useState<AppSettings>(defaultSettings)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)

  // Проверка авторизации
  const userData = useMemo(() => getUserData(), [])
  const isAuthenticated = !!userData?.tg_id

  const loadSettings = useCallback(async () => {
    try {
      const token = getToken()
      if (isAuthenticated && token) {
        const response = await fetch('/api/me', {
          headers: authHeaders()
        })
        
        if (response.ok) {
          const data = await response.json()
          setSettings({
            language: data.lang || 'ru',
            aiMemory: data.ai_memory || false,
            notifications: true, // Пока не приходит с бэка
            theme: 'dark', // Пока не приходит с бэка
            enablePersonalization: data.enable_personalization || false,
            isPublic: data.is_public ?? false,
            aiPersonality: data.ai_personality || 'Дружелюбный',
            userNickname: data.user_nickname || '',
            userProfession: data.user_profession || '',
            userDetails: data.user_details || ''
          })
        }
      } else {
        // Fallback to local storage if not authenticated
        const savedSettings = localStorage.getItem('mitai_app_settings')
        if (savedSettings) {
          const parsed = JSON.parse(savedSettings) as AppSettings
          setSettings(parsed)
        }
      }
    } catch (error) {
      console.error('Error loading settings:', error)
    } finally {
      setLoading(false)
    }
  }, [isAuthenticated])

  useEffect(() => {
    loadSettings()

    // Настраиваем Telegram BackButton
    if (typeof window !== 'undefined' && backButton.mount.isAvailable()) {
      backButton.mount()

      return () => {
        backButton.hide() // Очистка при размонтировании
      }
    }
  }, [loadSettings])

  const saveSettings = useCallback(async () => {
    setSaving(true)
    try {
      // Сохраняем локально как резервную копию
      localStorage.setItem('mitai_app_settings', JSON.stringify(settings))
      
      const token = getToken()
      if (isAuthenticated && token) {
        const personalizationData = {
          enable_personalization: settings.enablePersonalization,
          ai_memory: settings.aiMemory,
          is_public: settings.isPublic,
          ai_personality: settings.aiPersonality,
          user_nickname: settings.userNickname || '',
          user_profession: settings.userProfession || '',
          user_details: settings.userDetails || ''
        }

        console.log('Saving settings to server:', personalizationData)

        const response = await fetch('/api/me/personalization', {
          method: 'PATCH',
          headers: {
            'Content-Type': 'application/json',
            ...authHeaders()
          },
          body: JSON.stringify(personalizationData)
        })

        if (!response.ok) {
          const errorText = await response.text()
          console.error('API Error Response:', errorText)
          throw new Error(`API error: ${response.status} ${response.statusText}`)
        }

        const responseData = await response.json()
        console.log('Settings successfully saved to server:', responseData)
        
        // Update local state with server response to ensure consistency
        setSettings(prev => ({
          ...prev,
          enablePersonalization: responseData.enable_personalization,
          aiMemory: responseData.ai_memory,
          isPublic: responseData.is_public,
          aiPersonality: responseData.ai_personality,
          userNickname: responseData.user_nickname || '',
          userProfession: responseData.user_profession || '',
          userDetails: responseData.user_details || ''
        }))
      }

      setTimeout(() => setSaving(false), 500)
    } catch (error) {
      console.error('Error saving settings:', error)
      alert('Ошибка сохранения настроек на сервере. Локальные данные сохранены.')
      setSaving(false)
    }
  }, [settings, isAuthenticated])

  const updateSetting = useCallback((key: keyof AppSettings, value: string | boolean) => {
    // Haptic feedback for toggles and selects
    if ((typeof value === 'boolean' || key === 'aiPersonality') && hapticFeedbackSelectionChanged.isAvailable()) {
      hapticFeedbackSelectionChanged()
    }

    setSettings(prev => ({
      ...prev,
      [key]: value
    }))

    // Отправляем событие аналитики при изменении настроек
    events.settingsChanged(key, value)
  }, [events])

  // Проверка авторизации перед рендерингом
  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-center">
          <div className="text-[var(--accent-cyan)] text-lg mb-4">Требуется авторизация</div>
          <button
            onClick={() => router.push('/profile')}
            className="btn--primary px-6 py-3"
          >
            Войти
          </button>
        </div>
      </div>
    )
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-[var(--accent-cyan)] text-lg">Загрузка настроек...</div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-black text-[var(--text-primary)] pb-20">
      {/* Removed header - clean UI */}
      <div className="px-4 pt-[calc(16px+1vh)] pb-6">
      </div>

      <div className="px-4 space-y-4">

        {/* AI Memory */}
        <div className="card p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Brain className="w-5 h-5 text-[var(--accent-cyan)]" />
              <h3 className="text-sm font-semibold">Память ИИ</h3>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={settings.aiMemory}
                onChange={(e) => updateSetting('aiMemory', e.target.checked)}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-[var(--glass-bg)] peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[var(--accent-cyan)]"></div>
            </label>
          </div>

          <p className="text-xs text-[var(--text-secondary)]">
            ИИ запоминает важные факты из ваших разговоров
          </p>
        </div>


        {/* Personalization Toggle */}
        <div className="card p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Palette className="w-5 h-5 text-[var(--accent-cyan)]" />
              <h3 className="text-sm font-semibold">Включить персонализацию</h3>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={settings.enablePersonalization}
                onChange={(e) => updateSetting('enablePersonalization', e.target.checked)}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-[var(--glass-bg)] peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[var(--accent-cyan)]"></div>
            </label>
          </div>

          <p className="text-xs text-[var(--text-secondary)]">
            ИИ использует данные вашего профиля (имя, профессия, интересы) при генерации ответов
          </p>
        </div>

        {/* Public Works Toggle */}
        <div className="card p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Globe className="w-5 h-5 text-[var(--accent-cyan)]" />
              <h3 className="text-sm font-semibold">Публичность работ</h3>
            </div>
            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={settings.isPublic}
                onChange={(e) => updateSetting('isPublic', e.target.checked)}
                className="sr-only peer"
              />
              <div className="w-11 h-6 bg-[var(--glass-bg)] peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-[var(--accent-cyan)]"></div>
            </label>
          </div>

          <p className="text-xs text-[var(--text-secondary)]">
            Сделать свои генерации общедоступными
          </p>
        </div>

        {/* AI Personality Select */}
        <div className="card p-4">
          <div className="mb-3">
            <div className="flex items-center gap-2 mb-2">
              <Bot className="w-5 h-5 text-[var(--accent-cyan)]" />
              <h3 className="text-sm font-semibold">Личность ИИ</h3>
            </div>
            <select
              value={settings.aiPersonality}
              onChange={(e) => updateSetting('aiPersonality', e.target.value)}
              className="w-full p-3 rounded-lg bg-[var(--glass-bg)] border border-[var(--glass-border)] text-[var(--text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-cyan)]"
            >
              <option value="Дружелюбный">🤝 Дружелюбный — теплый, поддерживающий</option>
              <option value="Профессиональный">💼 Профессиональный — деловой, точный</option>
              <option value="Откровенный">💬 Откровенный — прямой, честный</option>
              <option value="Причудливый">🎨 Причудливый — креативный, необычный</option>
              <option value="Эффективный">⚡ Эффективный — краткий, конкретный</option>
              <option value="Фанатичный">🔥 Фанатичный — энергичный, восторженный</option>
              <option value="Циничный">🤔 Циничный — скептический, ироничный</option>
            </select>
          </div>
        </div>

        {/* User Nickname Input */}
        <div className="card p-4">
          <div className="mb-3">
            <div className="flex items-center gap-2 mb-2">
              <User className="w-5 h-5 text-[var(--accent-cyan)]" />
              <h3 className="text-sm font-semibold">Ваш псевдоним</h3>
            </div>
            <input
              type="text"
              value={settings.userNickname}
              onChange={(e) => updateSetting('userNickname', e.target.value)}
              placeholder="Введите ваш псевдоним"
              className="w-full p-3 rounded-lg bg-[var(--glass-bg)] border border-[var(--glass-border)] text-[var(--text-primary)] placeholder-[var(--text-secondary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-cyan)]"
            />
          </div>
        </div>

        {/* User Profession Input */}
        <div className="card p-4">
          <div className="mb-3">
            <div className="flex items-center gap-2 mb-2">
              <Briefcase className="w-5 h-5 text-[var(--accent-cyan)]" />
              <h3 className="text-sm font-semibold">Ваша профессия</h3>
            </div>
            <input
              type="text"
              value={settings.userProfession}
              onChange={(e) => updateSetting('userProfession', e.target.value)}
              placeholder="Введите вашу профессию"
              className="w-full p-3 rounded-lg bg-[var(--glass-bg)] border border-[var(--glass-border)] text-[var(--text-primary)] placeholder-[var(--text-secondary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-cyan)]"
            />
          </div>
        </div>

        {/* User Details Textarea with character limit */}
        <div className="card p-4">
          <div className="mb-3">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <FileText className="w-5 h-5 text-[var(--accent-cyan)]" />
                <h3 className="text-sm font-semibold">Больше о вас: интересы, ценности и предпочтения</h3>
              </div>
              <span className={`text-xs font-mono px-2 py-1 rounded ${
                settings.userDetails.length > 450
                  ? 'bg-red-500/20 text-red-400'
                  : settings.userDetails.length > 400
                  ? 'bg-yellow-500/20 text-yellow-400'
                  : 'bg-[var(--glass-bg)] text-[var(--text-secondary)]'
              }`}>
                {settings.userDetails.length}/500
              </span>
            </div>
            <textarea
              value={settings.userDetails}
              onChange={(e) => {
                if (e.target.value.length <= 500) {
                  updateSetting('userDetails', e.target.value)
                }
              }}
              placeholder="Расскажите о себе подробнее..."
              maxLength={500}
              rows={4}
              className="w-full p-3 rounded-lg bg-[var(--glass-bg)] border border-[var(--glass-border)] text-[var(--text-primary)] placeholder-[var(--text-secondary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-cyan)] resize-none"
            />
          </div>
        </div>

        {/* Memory Management Button */}
        <div className="card p-4">
          <button
            onClick={() => router.push('/memory')}
            className="w-full flex items-center justify-between p-3 rounded-lg bg-[var(--glass-bg)] hover:bg-[var(--glass-bg-hover)] transition-colors"
          >
            <div className="flex items-center gap-3">
              <Database className="w-5 h-5 text-[var(--accent-cyan)]" />
              <div className="text-left">
                <div className="text-sm font-semibold">Управление памятью</div>
                <div className="text-xs text-[var(--text-secondary)]">Просмотр и управление сохраненными данными</div>
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-[var(--text-secondary)]" />
          </button>
        </div>

        {/* Model Settings Link */}
        <div className="card p-4">
          <button
            onClick={() => router.push('/text/models/settings')}
            className="w-full flex items-center justify-between p-3 rounded-lg bg-[var(--glass-bg)] hover:bg-[var(--glass-bg-hover)] transition-colors"
          >
            <div className="flex items-center gap-3">
              <Settings className="w-5 h-5 text-[var(--accent-cyan)]" />
              <div className="text-left">
                <div className="text-sm font-semibold">Настройки текстовых моделей</div>
                <div className="text-xs text-[var(--text-secondary)]">Параметры генерации ИИ</div>
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-[var(--text-secondary)]" />
          </button>
        </div>

        {/* Save Button */}
        <div className="card p-4">
          <button
            onClick={saveSettings}
            disabled={saving}
            className="btn--primary w-full py-3 disabled:opacity-50 flex items-center justify-center gap-2"
          >
            <Save className="w-4 h-4" />
            {saving ? 'Сохранение...' : 'Сохранить'}
          </button>
        </div>

        {/* Footer with Developer Info */}
        <div className="mt-8 px-4 py-6 border-t border-[var(--glass-border)]">
          <div className="text-center">
            <p className="text-sm text-gray-500 mb-2 font-medium">
              Разработано{' '}
              <a
                href="https://fullfaq.dev"
                target="_blank"
                rel="noopener noreferrer"
                className="text-gray-400 hover:text-[var(--accent-cyan)] transition-colors underline"
              >
                fullFaq.dev
              </a>
            </p>
            <div className="text-xs text-gray-600 space-y-1">
              <div>ВЕРСИЯ {process.env.NEXT_PUBLIC_APP_VERSION}</div>
              <div>СБОРКА {process.env.NEXT_PUBLIC_BUILD_ID}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}