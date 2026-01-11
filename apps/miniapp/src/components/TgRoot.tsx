'use client'

import { authEnsure } from '@/lib/auth'
import { isTMA } from '@telegram-apps/bridge'
import {
    emitEvent,
    hapticFeedback,
    init,
    mockTelegramEnv,
    retrieveLaunchParams,
    retrieveRawInitData,
    swipeBehavior,
    themeParamsState,
    viewport,
    type ThemeParams
} from '@telegram-apps/sdk'
import { useRouter, usePathname } from 'next/navigation'
import { useEffect, useState, useRef, createContext } from 'react'
import SplashScreen from './SplashScreen'

export const TelegramContext = createContext({ isInitialized: false })

export default function TgRoot({ children }: { children: React.ReactNode }) {
  const router = useRouter()
  const pathname = usePathname()
  const [isInitialized, setIsInitialized] = useState(false)
  const [isSplashDelayFinished, setIsSplashDelayFinished] = useState(false)
  const hasNavigated = useRef(false)
  
  // Синхронная проверка startparam при первом рендере
  const [hasStartParam] = useState(() => {
    if (typeof window === 'undefined') return false
    // Проверяем query параметры
    const urlParams = new URLSearchParams(window.location.search)
    if (urlParams.get('startapp')) return true
    // Проверяем hash параметры
    if (window.location.hash) {
      const hashParams = new URLSearchParams(window.location.hash.substring(1))
      if (hashParams.get('tgWebAppStartParam')) return true
    }
    return false
  })

  useEffect(() => {
    const timeouts: ReturnType<typeof setTimeout>[] = []

    // Ensure splash screen stays for at least 3 seconds
    const splashTimeout = setTimeout(() => {
      setIsSplashDelayFinished(true)
    }, 3000)
    timeouts.push(splashTimeout)

    const run = async () => {
      if (typeof window === 'undefined') return
      
      console.log('TgRoot init: hasStartParam =', hasStartParam)
      
      // Dev-режим: подставляем FAKE_INIT_DATA и пропускаем действия Telegram SDK
      const devFake = process.env.NEXT_PUBLIC_FAKE_INIT_DATA
      const isDev = process.env.NODE_ENV !== 'production'
      
      if (isDev && devFake) {
        // Dev-режим с fake данными
        try { await authEnsure(devFake) } catch {}
        setIsInitialized(true)
        return
      }
      
      // Production режим - проверяем Telegram
      const isInTelegram = await isTMA('complete', { timeout: 800 })
      if (!isInTelegram) {
        console.warn('Not running in Telegram - will try to auth anyway')
        // Не прерываем выполнение! Пытаемся авторизоваться по токену из URL
        try {
          await authEnsure()
          console.log('Auth successful (non-Telegram mode)')
        } catch (err) {
          console.error('Auth failed:', err)
        }
        setIsInitialized(true)
        return
      }
      
      init()

      // Progressive haptic feedback sequence
      if (hapticFeedback.impactOccurred.isAvailable()) {
        const sequence: { style: 'light' | 'medium' | 'heavy' | 'rigid'; delay: number }[] = [
          // Light (x3) - Slow start (250ms interval)
          { style: 'light', delay: 0 },
          { style: 'light', delay: 250 },
          { style: 'light', delay: 500 },
          // Medium (x4) - Faster (200ms interval)
          { style: 'medium', delay: 700 },
          { style: 'medium', delay: 900 },
          { style: 'medium', delay: 1100 },
          { style: 'medium', delay: 1300 },
          // Heavy (x4) - Faster (150ms interval)
          { style: 'heavy', delay: 1450 },
          { style: 'heavy', delay: 1600 },
          { style: 'heavy', delay: 1750 },
          { style: 'heavy', delay: 1900 },
          // Medium (x5) - Very fast (100ms interval)
          { style: 'medium', delay: 2000 },
          { style: 'medium', delay: 2100 },
          { style: 'medium', delay: 2200 },
          { style: 'medium', delay: 2300 },
          { style: 'medium', delay: 2400 },
          // Rigid (x5) - Max density (80ms interval)
          { style: 'rigid', delay: 2500 },
          { style: 'rigid', delay: 2580 },
          { style: 'rigid', delay: 2660 },
          { style: 'rigid', delay: 2740 },
          { style: 'rigid', delay: 2820 },
        ]

        sequence.forEach(({ style, delay }) => {
          const timeoutId = setTimeout(() => {
            try {
              hapticFeedback.impactOccurred(style)
            } catch {
              // Ignore errors
            }
          }, delay)
          timeouts.push(timeoutId)
        })
      }

      // Получаем launch params и initData СРАЗУ после init()
      const lp = retrieveLaunchParams()
      const platform = (lp as { platform?: string; tgWebAppPlatform?: string }).platform ?? 
                       (lp as { platform?: string; tgWebAppPlatform?: string }).tgWebAppPlatform
      const isMacOS = platform === 'macos'
      const isMobile = platform === 'ios' || platform === 'android'
      
      const initDataRaw = retrieveRawInitData()
      // startParam может быть в startapp или tgWebAppStartParam
      const startParam = (lp as { startapp?: string; tgWebAppStartParam?: string }).startapp ?? 
                         (lp as { startapp?: string; tgWebAppStartParam?: string }).tgWebAppStartParam
      
      console.log('initData retrieved:', initDataRaw ? 'present' : 'missing')
      console.log('startParam:', startParam)
      console.log('Full lp:', lp)

      if (viewport.mount.isAvailable()) {
        try {
          if (isMacOS) {
            let firstThemeSent = false
            mockTelegramEnv({
              onEvent(event, next) {
                // Игнорируем viewport_changed с null
                if (event[0] === 'viewport_changed') {
                  return
                }
                if (event[0] === 'web_app_request_theme') {
                  let tp: ThemeParams = {}
                  if (firstThemeSent) {
                    tp = themeParamsState() as ThemeParams
                  } else {
                    firstThemeSent = true
                    tp ||= (lp as { tgWebAppThemeParams?: Record<string, `#${string}` | undefined> }).tgWebAppThemeParams as ThemeParams || {}
                  }
                  return emitEvent('theme_changed', { theme_params: tp })
                }
                if (event[0] === 'web_app_request_safe_area') {
                  return emitEvent('safe_area_changed', { left: 0, top: 0, right: 0, bottom: 0 })
                }
                if (event[0] === 'web_app_request_content_safe_area') {
                  return emitEvent('content_safe_area_changed', { left: 0, top: 0, right: 0, bottom: 0 })
                }
                next()
              },
            })
          } else {
            // Для других платформ тоже игнорируем viewport_changed
            mockTelegramEnv({
              onEvent(event, next) {
                if (event[0] === 'viewport_changed') {
                  return
                }
                next()
              },
            })
          }

          await viewport.mount()
          if (viewport.bindCssVars.isAvailable()) {
            viewport.bindCssVars()
          }
          if (isMacOS && viewport.expand.isAvailable()) {
            viewport.expand()
          }
          if ((isMobile) && viewport.requestFullscreen.isAvailable()) {
            await viewport.requestFullscreen()
          }
        } catch (e) {
          console.warn('viewport mount failed:', e)
        }
      }

      if (swipeBehavior.mount.isAvailable()) {
        try {
          await swipeBehavior.mount()
          await swipeBehavior.disableVertical()
        } catch (e) {
          console.warn('swipeBehavior failed:', e)
        }
      }

      // Авторизация - authEnsure сам определит метод (токен из URL или initData)
      try {
        if (initDataRaw) {
          // Если есть initData - используем его (direct link)
          await authEnsure(initDataRaw)
        } else {
          // Иначе пытаемся авторизоваться по токену из URL или из localStorage
          await authEnsure()
        }
        console.log('Auth successful')
      } catch (err) {
        console.error('authEnsure error:', err)
        // Не прерываем выполнение - пользователь может остаться без авторизации,
        // но хотя бы увидит интерфейс
      }

      // Обработка startParam для навигации
      // ВАЖНО: делаем навигацию только если мы на главной странице И ещё не навигировали
      if (pathname === '/' && !hasNavigated.current) {
        hasNavigated.current = true
        if (startParam) {
          console.log('✅ Using startParam:', startParam)
          const path = startParam.replace(/_/g, '/')
          const fullPath = path.startsWith('/') ? path : `/${path}`
          console.log('✅ Navigating to:', fullPath)
          router.replace(fullPath)
        } else {
          console.log('⚠️ No startParam found in lp, checking URL params...')
          // Проверяем URL параметры напрямую
          const urlParams = new URLSearchParams(window.location.search)
          const urlStartParam = urlParams.get('startapp')
          if (urlStartParam) {
            console.log('✅ Found startapp in URL:', urlStartParam)
            const path = urlStartParam.replace(/_/g, '/')
            const fullPath = path.startsWith('/') ? path : `/${path}`
            console.log('✅ Navigating to:', fullPath)
            router.replace(fullPath)
          } else {
            console.log('⚠️ No startParam anywhere, redirecting to profile')
            router.replace('/profile')
          }
        }
      } else {
        console.log('ℹ️ Skipping navigation. pathname:', pathname, 'hasNavigated:', hasNavigated.current)
      }
      
      setIsInitialized(true)
    }
    run()

    return () => {
      timeouts.forEach(clearTimeout)
    }
  }, [router, hasStartParam])

  // Не блокируем рендер - позволяем странице отображаться
  // TgRoot выполнит навигацию асинхронно
  return (
    <TelegramContext.Provider value={{ isInitialized }}>
      {(!isInitialized || !isSplashDelayFinished) && <SplashScreen />}
      {children}
    </TelegramContext.Provider>
  )
}

