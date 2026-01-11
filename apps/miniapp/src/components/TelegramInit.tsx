'use client'

import { miniApp, viewport } from '@telegram-apps/sdk-react'
import { useEffect } from 'react'

export function TelegramInit() {
	useEffect(() => {
		try {
			if (viewport.expand.isAvailable()) viewport.expand()
			if (miniApp.ready.isAvailable()) miniApp.ready()
		} catch {}
	}, [])
	return null
}
