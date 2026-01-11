'use client'

import { useState, useEffect, useCallback, useRef } from 'react'
import { useRouter } from 'next/navigation'
import { backButton } from '@telegram-apps/sdk'
import { createPortal } from 'react-dom'
import { getUserData } from '@/lib/auth'

interface MemoryItem {
  id: string
  content: string
  memory?: string // Поддержка поля memory из mem0
  created_at: string
}

export default function MemoryPage() {
  const router = useRouter()
  const [memoryItems, setMemoryItems] = useState<MemoryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedItem, setSelectedItem] = useState<MemoryItem | null>(null)
  const [deleting, setDeleting] = useState<string | null>(null)
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(true)
  const observer = useRef<IntersectionObserver | null>(null)

  // Проверка авторизации
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [isAuthChecked, setIsAuthChecked] = useState(false)

  useEffect(() => {
    const userData = getUserData()
    setIsAuthenticated(!!userData?.tg_id)
    setIsAuthChecked(true)
  }, [])

  const lastMemoryElementRef = useCallback((node: HTMLDivElement) => {
    if (loading) return
    if (observer.current) observer.current.disconnect()
    observer.current = new IntersectionObserver(entries => {
      if (entries[0].isIntersecting && hasMore) {
        setPage(prevPage => prevPage + 1)
      }
    })
    if (node) observer.current.observe(node)
  }, [loading, hasMore])

  const loadMemoryItems = useCallback(async (pageToLoad: number) => {
    try {
      if (pageToLoad === 1) setLoading(true)
      else setLoading(true)

      const token = localStorage.getItem('mitai_token')
      if (!token) {
        router.push('/profile')
        return
      }

      const res = await fetch(`/api/memory/?page=${pageToLoad}&page_size=10`, {
        headers: { 'Authorization': `Bearer ${token}` }
      })

      if (res.ok) {
        const data = await res.json()
        
        if (Array.isArray(data)) {
          // Нормализуем данные: created_at и content/memory поля
          const normalizedData = data.map(item => ({
            ...item,
            created_at: item.created_at || new Date().toISOString(),
            content: item.content || item.memory || 'Нет содержимого' // Поддержка поля memory из mem0
          }))
          
          if (normalizedData.length < 10) {
            setHasMore(false)
          } else {
            setHasMore(true)
          }

          setMemoryItems(prev => {
            if (pageToLoad === 1) return normalizedData
            const existingIds = new Set(prev.map(p => p.id))
            const uniqueNewItems = normalizedData.filter(p => !existingIds.has(p.id))
            return [...prev, ...uniqueNewItems]
          })
        } else {
          setHasMore(false)
          if (pageToLoad === 1) setMemoryItems([])
        }
      }
    } catch (error) {
      console.error('Error loading memory items:', error)
    } finally {
      setLoading(false)
    }
  }, [router])

  useEffect(() => {
    loadMemoryItems(page)
  }, [page, loadMemoryItems])

  useEffect(() => {
    // Настраиваем Telegram BackButton
    if (typeof window !== 'undefined' && backButton.mount.isAvailable()) {
      backButton.mount()
      backButton.show()

      const handleBack = () => {
        router.push('/settings')
      }
      backButton.onClick(handleBack)

      return () => {
        backButton.hide()
        backButton.offClick(handleBack)
      }
    }
  }, [router])

  const deleteMemoryItem = async (id: string) => {
    setDeleting(id)
    try {
      const token = localStorage.getItem('mitai_token')
      if (!token) return

      const res = await fetch(`/api/memory/${id}/`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` }
      })

      if (res.ok) {
        setMemoryItems(prev => prev.filter(item => item.id !== id))
      } else {
        console.error('Failed to delete memory item')
      }
    } catch (error) {
      console.error('Error deleting memory item:', error)
    } finally {
      setDeleting(null)
    }
  }

  const formatDate = (created_at: string): string => {
    const date = new Date(created_at)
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

  // Проверка авторизации перед рендерингом
  if (isAuthChecked && !isAuthenticated) {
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

  if (loading && page === 1) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="text-[var(--accent-cyan)] text-lg">Загрузка данных памяти...</div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-black text-[var(--text-primary)] pb-20">
      {/* Removed header for clean UI */}
      <div className="px-4 pt-[calc(16px+1vh)] pb-6">
      </div>

      <div className="px-4 space-y-4">
        {memoryItems.length === 0 && !loading ? (
          <div className="card p-8 text-center">
            <div className="text-[var(--text-secondary)]">
              <svg className="w-16 h-16 mx-auto mb-2 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z" />
              </svg>
              Нет сохраненных данных памяти
            </div>
          </div>
        ) : (
          memoryItems.map((item, index) => {
            const isLast = memoryItems.length === index + 1
            return (
              <div
                key={item.id}
                ref={isLast ? lastMemoryElementRef : null}
                className="card p-4"
              >
                <div className="flex items-start justify-between gap-3 mb-3">
                  <div className="flex-1">
                    <p className="text-sm text-[var(--text-secondary)] mb-1">
                      {formatDate(item.created_at)}
                    </p>
                    <p className="text-sm line-clamp-3">
                      {item.content}
                    </p>
                  </div>
                </div>

                <div className="flex gap-2">
                  <button
                    onClick={() => setSelectedItem(item)}
                    className="flex-1 px-4 py-2 bg-[var(--glass-bg)] rounded-lg text-sm hover:bg-[var(--glass-bg-hover)] transition-colors"
                  >
                    Просмотреть
                  </button>
                  <button
                    onClick={() => deleteMemoryItem(item.id)}
                    disabled={deleting === item.id}
                    className="px-4 py-2 bg-red-500/20 text-red-400 rounded-lg text-sm hover:bg-red-500/30 transition-all disabled:opacity-50"
                  >
                    {deleting === item.id ? 'Удаление...' : 'Удалить'}
                  </button>
                </div>
              </div>
            )
          })
        )}
        {loading && page > 1 && (
           <div className="text-center py-4 text-[var(--text-secondary)]">Загрузка...</div>
        )}
      </div>

      {/* View Modal */}
      {selectedItem && typeof window !== 'undefined' && createPortal(
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-[99999] p-4">
          <div className="card p-6 max-w-2xl w-full max-h-[80vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">Содержимое памяти</h3>
              <button
                onClick={() => setSelectedItem(null)}
                className="p-1 hover:bg-[var(--glass-bg)] rounded"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>

            <div className="text-sm text-[var(--text-secondary)] mb-4">
              {formatDate(selectedItem.created_at)}
            </div>

            <div className="text-sm whitespace-pre-wrap">
              {selectedItem.content}
            </div>
          </div>
        </div>,
        document.body
      )}
    </div>
  )
}