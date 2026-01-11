import { useEffect, useState, useContext } from 'react'
import { useRouter } from 'next/navigation'
import { TelegramContext } from '@/components/TgRoot'

export function useAuthProtection() {
  const router = useRouter()
  const { isInitialized } = useContext(TelegramContext)
  const [isLoading, setIsLoading] = useState(true)
  const [isAuthenticated, setIsAuthenticated] = useState(false)

  useEffect(() => {
    // Wait for Telegram initialization to complete (which handles auth)
    if (!isInitialized) return

    const checkAuth = () => {
      const token = localStorage.getItem('mitai_token')
      if (!token) {
        console.log('🚫 No token found, redirecting to profile')
        router.replace('/profile')
      } else {
        setIsAuthenticated(true)
      }
      setIsLoading(false)
    }

    checkAuth()
  }, [router, isInitialized])

  return { isLoading, isAuthenticated }
}