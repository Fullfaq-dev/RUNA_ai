'use client'

import { retrieveLaunchParams } from '@telegram-apps/sdk'
import { useEffect, useMemo, useState } from 'react'

export default function PlatformTopPadding({ children }: { children: React.ReactNode }) {
  const [platform, setPlatform] = useState<string>('')

  useEffect(() => {
    try {
      const lp = retrieveLaunchParams() as { platform?: string; tgWebAppPlatform?: string }
      const p = lp?.platform ?? lp?.tgWebAppPlatform
      if (p) setPlatform(p)
    } catch {}
    if (!platform) {
      try {
        const ua = navigator.userAgent.toLowerCase()
        if (/iphone|ipad|ipod/.test(ua)) setPlatform('ios')
        else if (/android/.test(ua)) setPlatform('android')
      } catch {}
    }
  }, [platform])

  const isMobilePlatform = useMemo(() => platform === 'ios' || platform === 'android', [platform])

  return (
    <div style={{ paddingTop: isMobilePlatform ? 'calc(var(--tg-content-safe-area-inset-top, 0px) + 2rem)' as string : 0 }}>
      {children}
    </div>
  )
}


