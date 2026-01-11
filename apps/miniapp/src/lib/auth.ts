export function getInitDataRaw(): string | null {
  try {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const win: any = window
    const raw = win?.Telegram?.WebApp?.initData as string | undefined
    if (raw) return raw
  } catch {}
  // Второй способ получения initDataRaw через провайдер даём через побочный эффект в TelegramAppProvider
  return null
}

/**
 * Получает токен пользователя из URL параметров
 * Проверяет query параметры и hash параметры
 */
export function getUserTokenFromUrl(): string | null {
  try {
    if (typeof window === 'undefined') return null
    
    // Проверяем query параметры (?token=...)
    const urlParams = new URLSearchParams(window.location.search)
    const tokenFromQuery = urlParams.get('token')
    if (tokenFromQuery) {
      console.log('Found token in query params')
      return tokenFromQuery
    }
    
    // Проверяем hash параметры (#token=...)
    if (window.location.hash) {
      const hashParams = new URLSearchParams(window.location.hash.substring(1))
      const tokenFromHash = hashParams.get('token')
      if (tokenFromHash) {
        console.log('Found token in hash params')
        return tokenFromHash
      }
    }
    
    console.log('No token found in URL')
    return null
  } catch (e) {
    console.error('Error extracting token from URL:', e)
    return null
  }
}

const TOKEN_KEY = 'mitai_token'
const USER_DATA_KEY = 'mitai_user_data'

export type UserData = {
  id?: string
  tg_id: number
  username?: string | null
  first_name?: string | null
  last_name?: string | null
  avatar_url?: string | null
  lang?: string
}

export function getToken(): string | null {
  try { return localStorage.getItem(TOKEN_KEY) } catch { return null }
}

export function setToken(t: string) {
  try { localStorage.setItem(TOKEN_KEY, t) } catch {}
}

export function getUserData(): UserData | null {
  try {
    const data = localStorage.getItem(USER_DATA_KEY)
    if (!data) return null
    return JSON.parse(data) as UserData
  } catch {
    return null
  }
}

export function setUserData(data: UserData) {
  try {
    localStorage.setItem(USER_DATA_KEY, JSON.stringify(data))
  } catch {}
}

export function clearUserData() {
  try {
    localStorage.removeItem(USER_DATA_KEY)
    localStorage.removeItem(TOKEN_KEY)
  } catch {}
}

export async function authEnsure(initDataRawParam?: string): Promise<void> {
  // Всегда используем относительные пути для работы через Next.js API routes
  const buildUrl = (path: string) => {
    return path.startsWith('/') ? path : `/${path}`
  }

  // Если явно передан initDataRaw, выполняем авторизацию по нему без предварительной проверки токена
  if (initDataRawParam) {
    const r = await fetch(buildUrl('/api/auth/telegram'), { method: 'POST', headers: { 'Content-Type': 'application/json', 'ngrok-skip-browser-warning': 'true' }, body: JSON.stringify({ initDataRaw: initDataRawParam }) })
    if (!r.ok) return
    const j = await r.json()
    if (j?.access_token) {
      setToken(j.access_token)
      if (j?.user) setUserData(j.user)
      console.log('Saved user data from initData auth')

      // Отправляем событие аналитики о регистрации
      if (typeof window !== 'undefined') {
        try {
          const { trackEventDirect } = await import('./analytics')
          trackEventDirect({
            action: 'user_registered',
            category: 'auth',
            label: 'telegram_initdata'
          })
        } catch (e) {
          console.error('Failed to track registration event:', e)
        }
      }
    }
    return
  }

  // Проверяем наличие токена пользователя в URL (приоритет 1 - открытие из бота)
  const userToken = getUserTokenFromUrl()
  if (userToken) {
    try {
      const r = await fetch(buildUrl('/api/auth/token'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'ngrok-skip-browser-warning': 'true' },
        body: JSON.stringify({ token: userToken })
      })
      if (r.ok) {
        const j = await r.json()
        if (j?.access_token) {
          setToken(j.access_token)
          if (j?.user) {
            setUserData(j.user)
            console.log('Saved user data from token auth:', j.user)

            // Отправляем событие аналитики о регистрации через токен
            if (typeof window !== 'undefined') {
              try {
                const { trackEventDirect } = await import('./analytics')
                trackEventDirect({
                  action: 'user_registered',
                  category: 'auth',
                  label: 'token_url'
                })
              } catch (e) {
                console.error('Failed to track registration event:', e)
              }
            }
          }
          return
        }
      }
    } catch (e) {
      console.error('Token auth failed:', e)
      // Продолжаем к следующему методу авторизации
    }
  }

  // Проверяем существующий JWT токен в localStorage
  const token = getToken()
  if (token) {
    try {
      const ping = await fetch(buildUrl('/api/me/'), { headers: { Authorization: `Bearer ${token}`, 'ngrok-skip-browser-warning': 'true' } })
      if (ping.ok) {
        const profile = await ping.json()
        const currentUser = getUserData()
        
        // Update user data with UUID from profile
        // We merge with existing data to preserve fields that might be named differently in ProfileOut
        if (currentUser) {
          setUserData({
            ...currentUser,
            id: profile.id,
            tg_id: profile.tg_id || currentUser.tg_id
          })
        } else {
          // Fallback if local storage was cleared but token exists
          setUserData({
            id: profile.id,
            tg_id: profile.tg_id,
            username: profile.username,
            first_name: profile.name, // Approximate mapping
            avatar_url: profile.avatarUrl
          })
        }
        return
      }
    } catch (e) {
      console.error('Auth check failed:', e)
    }
  }
  
  // Fallback: авторизация по initDataRaw (приоритет 3 - direct link)
  const initDataRaw = getInitDataRaw()
  if (!initDataRaw) return
  const r = await fetch(buildUrl('/api/auth/telegram'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'ngrok-skip-browser-warning': 'true' },
    body: JSON.stringify({ initDataRaw })
  })
  if (!r.ok) return
  const j = await r.json()
  if (j?.access_token) {
    setToken(j.access_token)
    if (j?.user) {
      setUserData(j.user)
      console.log('Saved user data from initData fallback')

      // Отправляем событие аналитики о регистрации через fallback
      if (typeof window !== 'undefined') {
        try {
          const { trackEventDirect } = await import('./analytics')
          trackEventDirect({
            action: 'user_registered',
            category: 'auth',
            label: 'telegram_fallback'
          })
        } catch (e) {
          console.error('Failed to track registration event:', e)
        }
      }
    }
  }
}

export function authHeaders(): HeadersInit {
  const t = getToken()
  return t ? { Authorization: `Bearer ${t}` } : {}
}
