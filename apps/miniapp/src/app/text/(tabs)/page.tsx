'use client'

import { useState, useEffect, useCallback, useRef, useMemo } from 'react'
import { useRouter } from 'next/navigation'
import { backButton } from '@telegram-apps/sdk'
import { createPortal } from 'react-dom'
import SwipeableCard from '@/components/SwipeableCard'
import { useAnalytics } from '@/lib/analytics' // eslint-disable-line @typescript-eslint/no-unused-vars
import { Square, Settings, Circle, ArrowRight, Cpu, MessageSquare } from 'lucide-react'
interface DialogItem {
  id: string
  title: string
  provider_hint: string | null
  model_id: string | null
  is_active: boolean
  is_archived: boolean
  created_at: string | null
  last_message_at: string | null
  message_count: number
}

interface ModelInfo {
  id: string
  name: string
}

type FilterType = 'recent' | 'old' | 'archived'

declare global {
  interface Window {
    Telegram?: {
      WebApp?: {
        close?: () => void
      }
    }
  }
}

const DIALOGS_PER_PAGE = 20

export default function DialogsPage() {
  const router = useRouter()
  const { events } = useAnalytics()
  const [dialogs, setDialogs] = useState<DialogItem[]>([])
  const [models, setModels] = useState<ModelInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [hasMore, setHasMore] = useState(true)
  const [filter, setFilter] = useState<FilterType>('recent')
  const [selectedDialog, setSelectedDialog] = useState<DialogItem | null>(null)
  const [deleteDialogId, setDeleteDialogId] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  const observerTarget = useRef<HTMLDivElement>(null)

  // DEBUG: Логирование перерендеров
  console.log('🔄 [DEBUG] DialogsPage render:', {
    dialogsCount: dialogs.length,
    modelsCount: models.length,
    loading,
    loadingMore,
    hasMore,
    filter,
    selectedDialog: selectedDialog?.id || null
  })

  // Сброс состояния при монтировании компонента
  useEffect(() => {
    setSelectedDialog(null)
    console.log('🔄 /text mounted, selectedDialog reset')
  }, [])

  // Улучшенная логика BackButton с логированием и защитными проверками
  useEffect(() => {
    console.log('🎯 BackButton effect, selectedDialog:', selectedDialog)
    
    if (typeof window !== 'undefined' && backButton.mount.isAvailable()) {
      backButton.mount()
      
      if (selectedDialog) {
        backButton.show()
        const handleBack = () => {
          console.log('⬅️ Back button clicked, resetting selectedDialog')
          setSelectedDialog(null)
        }
        backButton.onClick(handleBack)
        
        return () => {
          backButton.hide()
          backButton.offClick(handleBack)
        }
      } else {
        backButton.hide()
        console.log('🚫 BackButton hidden (no selected dialog)')
      }
    }
  }, [selectedDialog])

  const loadDialogs = useCallback(async (loadMore = false) => {
    console.log('🚀 [DEBUG] loadDialogs called:', { loadMore, dialogsLength: dialogs.length })

    try {
      if (loadMore) {
        setLoadingMore(true)
      } else {
        setLoading(true)
      }

      const token = localStorage.getItem('mitai_token')
      if (!token) {
        router.push('/profile')
        return
      }

      const offset = loadMore ? dialogs.length : 0

      console.log('📡 [DEBUG] Making API calls to /api/me and /api/models')

      const [meRes, modelsRes] = await Promise.all([
        fetch('/api/me', { headers: { 'Authorization': `Bearer ${token}` } }),
        loadMore ? Promise.resolve(null) : fetch('/api/models', { headers: { 'Authorization': `Bearer ${token}` } })
      ])

      console.log('📡 [DEBUG] API responses:', {
        meResOk: meRes.ok,
        modelsResOk: modelsRes?.ok
      })

      if (meRes.ok) {
        const me = await meRes.json()

        if (modelsRes?.ok) {
          const modelsData = await modelsRes.json()
          console.log('📋 Loaded models from API:', modelsData.models?.length || 0)
          console.log('📋 Models data:', modelsData.models)
          setModels(modelsData.models || [])
        }

        const dialogsRes = await fetch(`/api/dialogs/${me.id}?limit=${DIALOGS_PER_PAGE}&offset=${offset}`, {
          headers: { 'Authorization': `Bearer ${token}` }
        })

        if (dialogsRes.ok) {
          const dialogsData = await dialogsRes.json()
          console.log('💬 First dialog model_id:', dialogsData[0]?.model_id)
          console.log('💬 First dialog provider_hint:', dialogsData[0]?.provider_hint)

          if (loadMore) {
            setDialogs(prev => [...prev, ...dialogsData])
          } else {
            setDialogs(dialogsData)
          }

          // Если получили меньше диалогов чем запрашивали, значит это конец
          setHasMore(dialogsData.length === DIALOGS_PER_PAGE)
        }
      }
    } catch (error) {
      console.error('Error loading dialogs:', error)
    } finally {
      setLoading(false)
      setLoadingMore(false)
    }
  }, [router, dialogs.length])

  useEffect(() => {
    loadDialogs(false)
  }, []) // Загружаем только при монтировании

  // Intersection Observer для lazy loading
  useEffect(() => {
    const observer = new IntersectionObserver(
      entries => {
        if (entries[0].isIntersecting && hasMore && !loadingMore && !loading) {
          loadDialogs(true)
        }
      },
      { threshold: 0.1 }
    )

    const currentTarget = observerTarget.current
    if (currentTarget) {
      observer.observe(currentTarget)
    }

    return () => {
      if (currentTarget) {
        observer.unobserve(currentTarget)
      }
    }
  }, [hasMore, loadingMore, loading, loadDialogs])

  const getModelName = (modelId: string | null): string => {
    if (!modelId) {
      console.log('⚠️ ModelId is null/undefined')
      return 'Не указана'
    }
    
    console.log('🔍 Looking for model:', modelId, 'in', models.length, 'models')
    const model = models.find(m => m.id === modelId)
    if (model) {
      console.log('✅ Found model:', model.name)
      return model.name
    }
    console.log('❌ Model not found, using fallback for:', modelId)
    
    // Fallback: упрощенная обработка названий моделей
    if (modelId.includes('claude')) {
      if (modelId.includes('sonnet')) return 'Claude Sonnet'
      if (modelId.includes('haiku')) return 'Claude Haiku'
      if (modelId.includes('opus')) return 'Claude Opus'
      return 'Claude'
    }
    if (modelId.includes('deepseek')) {
      if (modelId.includes('r1')) return 'DeepSeek R1'
      if (modelId.includes('v3')) return 'DeepSeek V3'
      if (modelId.includes('chat')) return 'DeepSeek Chat'
      return 'DeepSeek'
    }
    if (modelId.includes('gemini')) {
      if (modelId.includes('2.5')) return 'Gemini 2.5'
      if (modelId.includes('2.0')) return 'Gemini 2.0'
      return 'Gemini'
    }
    if (modelId.includes('gpt-4o')) return 'GPT-4o'
    if (modelId.includes('gpt-4')) return 'GPT-4'
    if (modelId.includes('gpt-3.5')) return 'GPT-3.5'
    if (modelId.includes('gpt')) return modelId.replace('openai/', '').toUpperCase()
    if (modelId.includes('o1')) return 'o1'
    if (modelId.includes('o4')) return 'o4'
    
    // Последний fallback - показываем ID без префиксов провайдеров
    return modelId.replace(/^(openai|anthropic|google|deepseek)\//g, '')
  }

  const formatDate = (dateStr: string | null): string => {
    if (!dateStr) return 'Давно'
    const date = new Date(dateStr)
    const now = new Date()
    const diff = now.getTime() - date.getTime()
    const days = Math.floor(diff / (1000 * 60 * 60 * 24))
    
    if (days === 0) {
      const hours = Math.floor(diff / (1000 * 60 * 60))
      if (hours === 0) {
        const minutes = Math.floor(diff / (1000 * 60))
        return minutes === 0 ? 'Только что' : `${minutes} мин назад`
      }
      return `${hours} ч назад`
    }
    if (days === 1) return 'Вчера'
    if (days < 7) return `${days} дн назад`
    
    return date.toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })
  }

  const openInBot = (dialogId: string) => {
    console.log(`🔗 Переход к диалогу: ${dialogId}`)
    try {
      const botUsername = process.env.NEXT_PUBLIC_BOT_USERNAME || 'Mit_cryptomeriabot'
      window.location.href = `https://t.me/${botUsername}?start=dialog_${dialogId}`
      
      setTimeout(() => {
        if (window.Telegram?.WebApp?.close) {
          window.Telegram.WebApp.close()
        }
      }, 100)
    } catch (error) {
      console.error('🔗 Ошибка перехода к диалогу:', error)
    }
  }

  const deleteDialog = async (dialogId: string) => {
    setDeleting(true)
    try {
      const token = localStorage.getItem('mitai_token')
      if (!token) return

      const res = await fetch(`/api/dialogs/${dialogId}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` }
      })

      if (res.ok) {
        setDialogs(prev => prev.filter(d => d.id !== dialogId))
        setSelectedDialog(null)
        setDeleteDialogId(null)
      } else {
        console.error('Failed to delete dialog')
      }
    } catch (error) {
      console.error('Error deleting dialog:', error)
    } finally {
      setDeleting(false)
    }
  }

  const switchToDialog = async (dialogId: string) => {
    try {
      const token = localStorage.getItem('mitai_token')
      if (!token) return

      const res = await fetch('/api/dialogs/set-active', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          dialog_id: dialogId
        })
      })

      if (res.ok) {
        setDialogs(prev => prev.map(d => ({
          ...d,
          is_active: d.id === dialogId
        })))

        // Отправляем событие аналитики при открытии диалога
        events.dialogOpened(dialogId)

        console.log(`✅ Активный диалог установлен: ${dialogId}`)
        openInBot(dialogId)
      } else {
        const errorText = await res.text()
        console.error('Failed to set active dialog:', errorText)
        openInBot(dialogId)
      }
    } catch (error) {
      console.error('Error switching dialog:', error)
      openInBot(dialogId)
    }
  }

  const sortedDialogs = useMemo(() => {
    let filtered = [...dialogs]

    // Фильтруем по типу
    if (filter === 'archived') {
      filtered = filtered.filter(d => d.is_archived)
    } else {
      // Новые и Старые показывают только неархивированные
      filtered = filtered.filter(d => !d.is_archived)
    }

    // Сортируем
    if (filter === 'recent') {
      filtered.sort((a, b) => {
        const dateA = new Date(a.last_message_at || a.created_at || 0).getTime()
        const dateB = new Date(b.last_message_at || b.created_at || 0).getTime()
        return dateB - dateA
      })
    } else if (filter === 'old') {
      filtered.sort((a, b) => {
        const dateA = new Date(a.last_message_at || a.created_at || 0).getTime()
        const dateB = new Date(b.last_message_at || b.created_at || 0).getTime()
        return dateA - dateB
      })
    } else if (filter === 'archived') {
      // Архивные сортируем по дате архивирования (последние изменения)
      filtered.sort((a, b) => {
        const dateA = new Date(a.last_message_at || a.created_at || 0).getTime()
        const dateB = new Date(b.last_message_at || b.created_at || 0).getTime()
        return dateB - dateA
      })
    }

    return filtered
  }, [dialogs, filter])

  if (selectedDialog) {
    return (
      <DialogView
        dialog={selectedDialog}
        onOpenBot={switchToDialog}
        onBack={() => setSelectedDialog(null)}
        onDeleted={() => {
          // После удаления перезагружаем список и возвращаемся
          setSelectedDialog(null)
          loadDialogs(false)
        }}
        getModelName={getModelName}
      />
    )
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-[var(--accent-cyan)] text-lg">Загрузка...</div>
      </div>
    )
  }

  return (
    <div className="">
      <div className="px-4 space-y-4 pt-4">
        {/* Filters */}
        <div className="card p-3">
          <div className="flex items-center gap-2 mb-3">
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => setFilter('recent')}
              className={`flex-1 px-3 py-1.5 rounded text-xs font-medium transition-all ${
                filter === 'recent'
                  ? 'bg-[var(--accent-cyan)]/20 text-[var(--accent-cyan)] border border-[var(--accent-cyan)]/50'
                  : 'bg-[var(--glass-bg)] hover:bg-white/5'
              }`}
            >
              Новые
            </button>
            <button
              onClick={() => setFilter('old')}
              className={`flex-1 px-3 py-1.5 rounded text-xs font-medium transition-all ${
                filter === 'old'
                  ? 'bg-[var(--accent-cyan)]/20 text-[var(--accent-cyan)] border border-[var(--accent-cyan)]/50'
                  : 'bg-[var(--glass-bg)] hover:bg-white/5'
              }`}
            >
              Старые
            </button>
            <button
              onClick={() => setFilter('archived')}
              className={`flex-1 px-3 py-1.5 rounded text-xs font-medium transition-all ${
                filter === 'archived'
                  ? 'bg-[var(--accent-cyan)]/20 text-[var(--accent-cyan)] border border-[var(--accent-cyan)]/50'
                  : 'bg-[var(--glass-bg)] hover:bg-white/5'
              }`}
            >
              Архив
            </button>
          </div>
        </div>

        {/* Dialogs Grid */}
        {sortedDialogs.length === 0 ? (
          <div className="card p-8 text-center">
            <div className="text-[var(--text-secondary)]">
              <svg className="w-16 h-16 mx-auto mb-2 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
              </svg>
              {filter === 'archived' ? 'Нет архивных диалогов' : filter === 'recent' ? 'Нет недавних диалогов' : 'Нет старых диалогов'}
            </div>
          </div>
        ) : (
          <>
            <div className="space-y-3">
              {sortedDialogs.map(dialog => (
                <SwipeableCard
                  key={dialog.id}
actions={
                    dialog.is_archived
                      ? [
                          {
                            label: 'Вернуть',
                            icon: '📤',
                            color: 'bg-gradient-to-r from-[#06b6d4] to-[#0ea5e9] hover:from-[#0891b2] hover:to-[#0284c7]',
                            onClick: async () => {
                              try {
                                const token = localStorage.getItem('mitai_token')
                                if (!token) return

                                const res = await fetch(`/api/dialogs/${dialog.id}`, {
                                  method: 'PATCH',
                                  headers: {
                                    'Content-Type': 'application/json',
                                    'Authorization': `Bearer ${token}`
                                  },
                                  body: JSON.stringify({
                                    is_archived: false
                                  })
                                })

                                if (res.ok) {
                                  setDialogs(prev => prev.map(d => 
                                    d.id === dialog.id 
                                      ? { ...d, is_archived: false }
                                      : d
                                  ))
                                }
                              } catch (error) {
                                console.error('Error unarchiving dialog:', error)
                              }
                            }
                          },
                          {
                            label: 'Удалить',
                            icon: <Square className="w-4 h-4" />,
                            color: 'bg-gradient-to-r from-[#f43f5e] to-[#ef4444] hover:from-[#dc2626] hover:to-[#dc2626]',
                            onClick: () => {
                              setDeleteDialogId(dialog.id)
                            }
                          }
                        ]
                      : [
                          {
                            label: 'Открыть',
                            icon: <Square className="w-4 h-4 fill-current" />,
                            color: 'bg-gradient-to-r from-[#8b5cf6] to-[#7c3aed] hover:from-[#7c3aed] hover:to-[#6d28d9]',
                            onClick: () => {
                              switchToDialog(dialog.id)
                            }
                          },
                          {
                            label: 'Архив',
                            icon: '📦',
                            color: 'bg-gradient-to-r from-[#0ea5e9] to-[#06b6d4] hover:from-[#0284c7] hover:to-[#0891b2]',
                            onClick: async () => {
                              try {
                                const token = localStorage.getItem('mitai_token')
                                if (!token) return

                                const res = await fetch(`/api/dialogs/${dialog.id}`, {
                                  method: 'PATCH',
                                  headers: {
                                    'Content-Type': 'application/json',
                                    'Authorization': `Bearer ${token}`
                                  },
                                  body: JSON.stringify({
                                    is_archived: true
                                  })
                                })

                                if (res.ok) {
                                  setDialogs(prev => prev.map(d => 
                                    d.id === dialog.id 
                                      ? { ...d, is_archived: true }
                                      : d
                                  ))
                                }
                              } catch (error) {
                                console.error('Error archiving dialog:', error)
                              }
                            }
                          },
                          {
                            label: 'Удалить',
                            icon: <Square className="w-4 h-4" />,
                            color: 'bg-gradient-to-r from-[#f43f5e] to-[#ef4444] hover:from-[#dc2626] hover:to-[#dc2626]',
                            onClick: () => {
                              setDeleteDialogId(dialog.id)
                            }
                          }
                        ]
                  }
                >
                  <div
                    onClick={() => setSelectedDialog(dialog)}
                    className={`card p-4 cursor-pointer transition-all hover:border-[var(--accent-cyan)]/50 ${
                      dialog.is_active ? 'border-[var(--accent-cyan)]' : ''
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3 mb-2">
                      <h3 className="font-semibold text-base flex-1 line-clamp-2">
                        {dialog.title}
                      </h3>
                      {dialog.is_active && (
                        <span className="px-2 py-0.5 rounded-full bg-[var(--accent-cyan)]/20 text-[var(--accent-cyan)] text-[10px] font-semibold whitespace-nowrap">
                          АКТИВНЫЙ
                        </span>
                      )}
                    </div>
                    
                    <div className="flex items-center gap-3 text-xs text-[var(--text-secondary)]">
                      <span className="flex items-center gap-1">
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
                        </svg>
                        {dialog.message_count}
                      </span>
                      
                      <span className="flex items-center gap-1">
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                        {formatDate(dialog.last_message_at || dialog.created_at)}
                      </span>
                      
                      <span className="flex items-center gap-1 ml-auto">
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                        </svg>
                        {getModelName(dialog.model_id)}
                      </span>
                    </div>
                  </div>
                </SwipeableCard>
              ))}
            </div>
            
            {/* Lazy Load Trigger */}
            {hasMore && (
              <div ref={observerTarget} className="py-4 text-center">
                {loadingMore && (
                  <div className="text-[var(--accent-cyan)] text-sm">Загрузка...</div>
                )}
              </div>
            )}
          </>
        )}
      </div>

      {/* Delete Confirmation Modal - Using Portal */}
      {deleteDialogId && typeof window !== 'undefined' && createPortal(
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-[99999] p-4">
          <div className="card p-6 max-w-sm w-full">
            <h3 className="text-lg font-semibold mb-2">Удалить диалог?</h3>
            <p className="text-sm text-[var(--text-secondary)] mb-4">
              Это действие нельзя отменить. Все сообщения в диалоге будут удалены навсегда.
            </p>
            <div className="flex gap-3">
              <button
                onClick={() => setDeleteDialogId(null)}
                disabled={deleting}
                className="flex-1 px-4 py-2 bg-[var(--glass-bg)] rounded-lg text-sm hover:bg-white/10 transition-all disabled:opacity-50"
              >
                Отмена
              </button>
              <button
                onClick={() => deleteDialogId && deleteDialog(deleteDialogId)}
                disabled={deleting}
                className="flex-1 px-4 py-2 bg-red-500/20 text-red-400 rounded-lg text-sm hover:bg-red-500/30 transition-all disabled:opacity-50"
              >
                {deleting ? 'Удаление...' : 'Удалить'}
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}
    </div>
  )
}

// Dialog View Component
interface MessageData {
  id: number
  role: string
  text: string
}

function DialogView({ dialog, onOpenBot, onBack, onDeleted, getModelName }: {
  dialog: DialogItem
  onOpenBot: (dialogId: string) => void
  onBack: () => void
  onDeleted: () => void
  getModelName: (modelId: string | null) => string
}) {
  const [messages, setMessages] = useState<MessageData[]>([])
  const [loading, setLoading] = useState(true)
  const [showDeleteModal, setShowDeleteModal] = useState(false)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    const loadMessages = async () => {
      try {
        const token = localStorage.getItem('mitai_token')
        if (!token) return

        const res = await fetch(`/api/messages/${dialog.id}`, {
          headers: { 'Authorization': `Bearer ${token}` }
        })

        if (res.ok) {
          const data = await res.json() as MessageData[]
          setMessages(data.filter((m) => m.role !== 'system'))
        }
      } catch (error) {
        console.error('Error loading messages:', error)
      } finally {
        setLoading(false)
      }
    }

    loadMessages()
  }, [dialog.id])

  const unescapeNewlines = (text: string): string => {
    return text.replace(/\\n/g, '\n')
  }

  const handleDelete = async () => {
    setDeleting(true)
    try {
      const token = localStorage.getItem('mitai_token')
      if (!token) return

      const res = await fetch(`/api/dialogs/${dialog.id}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` }
      })

      if (res.ok) {
        setShowDeleteModal(false)
        // Вызываем callback для обновления списка и возврата
        onDeleted()
      } else {
        console.error('Failed to delete dialog')
      }
    } catch (error) {
      console.error('Error deleting dialog:', error)
    } finally {
      setDeleting(false)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-[var(--accent-cyan)] text-lg">Загрузка сообщений...</div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-black text-[var(--text-primary)] pb-20">
      {/* Header */}
      <div className="px-4 pt-4 pb-3">
        <div className="card p-4 mb-4">
          <div className="flex items-center gap-2 mb-2">
            <button 
              onClick={onBack}
              className="p-1 hover:bg-[var(--glass-bg)] rounded"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
              </svg>
            </button>
            <h1 className="text-lg font-bold flex-1 line-clamp-1">
              {dialog.title || 'Диалог с ИИ'}
            </h1>
            {dialog.is_active && (
              <span className="px-2 py-0.5 rounded-full bg-[var(--accent-cyan)]/20 text-[var(--accent-cyan)] text-[10px] font-semibold">
                АКТИВНЫЙ
              </span>
            )}
          </div>
          
          <div className="flex items-center gap-2 text-xs text-[var(--text-secondary)] mb-4">
            <span>{dialog.message_count} сообщений</span>
            <span>•</span>
            <span>{getModelName(dialog.model_id)}</span>
          </div>
          
          <div className="flex gap-2">
            <button
              onClick={() => onOpenBot(dialog.id)}
              className="flex-1 btn--primary py-2 text-sm"
            >
              <div className="flex items-center gap-2">
                <ArrowRight className="w-4 h-4" />
                Продолжить в боте
              </div>
            </button>
            <button
              onClick={(e) => {
                e.stopPropagation()
                setShowDeleteModal(true)
              }}
              className="px-4 py-2 bg-red-500/20 text-red-400 rounded-lg text-sm hover:bg-red-500/30 transition-all"
            >
              <Square className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="px-4 space-y-3">
        {messages.length === 0 ? (
          <div className="card p-8 text-center">
            <div className="text-[var(--text-secondary)]">
              В этом диалоге пока нет сообщений
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <div
              key={msg.id}
              className={`card p-4 ${
                msg.role === 'user' 
                  ? 'bg-[var(--accent-cyan)]/10 border-[var(--accent-cyan)]/30' 
                  : 'bg-[var(--glass-bg)]'
              }`}
            >
              <div className="flex items-center gap-2 mb-2">
                <span className="text-xs font-semibold text-[var(--accent-cyan)]">
                  <div className="flex items-center gap-1">
                    {msg.role === 'user' ? <Circle className="w-4 h-4" /> : <Square className="w-4 h-4" />}
                    {msg.role === 'user' ? 'Вы' : 'AI'}
                  </div>
                </span>
              </div>
              <div className="text-sm whitespace-pre-wrap">
                {unescapeNewlines(msg.text)}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Delete Confirmation Modal - Using Portal */}
      {showDeleteModal && typeof window !== 'undefined' && createPortal(
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-[99999] p-4">
          <div className="card p-6 max-w-sm w-full">
            <h3 className="text-lg font-semibold mb-2">Удалить диалог?</h3>
            <p className="text-sm text-[var(--text-secondary)] mb-4">
              Это действие нельзя отменить. Все сообщения в диалоге будут удалены навсегда.
            </p>
            <div className="flex gap-3">
              <button
                onClick={() => setShowDeleteModal(false)}
                disabled={deleting}
                className="flex-1 px-4 py-2 bg-[var(--glass-bg)] rounded-lg text-sm hover:bg-white/10 transition-all disabled:opacity-50"
              >
                Отмена
              </button>
              <button
                onClick={handleDelete}
                disabled={deleting}
                className="flex-1 px-4 py-2 bg-red-500/20 text-red-400 rounded-lg text-sm hover:bg-red-500/30 transition-all disabled:opacity-50"
              >
                {deleting ? 'Удаление...' : 'Удалить'}
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}
    </div>
  )
}
