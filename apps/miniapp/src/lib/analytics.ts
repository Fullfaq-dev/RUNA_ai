import { useMemo } from 'react'
import { useAnalytics as useAnalyticsContext } from '@/components/AnalyticsProvider'

// Типы для событий аналитики
export interface AnalyticsEvent {
  action: string
  category?: string
  label?: string
  value?: number
}

// Прямая функция для отправки событий без использования хука (для использования вне компонентов)
export const trackEventDirect = (event: AnalyticsEvent) => {
  if (typeof window === 'undefined') {
    return;
  }

  const gaTrackingId = process.env.NEXT_PUBLIC_GA_TRACKING_ID;
  const ymId = process.env.NEXT_PUBLIC_YANDEX_METRIKA_ID;

  console.log('Analytics: trackEventDirect called', event, { gaTrackingId, ymId });

  // Отправка в Google Analytics
  if (gaTrackingId && window.dataLayer) {
    console.log('Analytics: Sending to GA', event);
    window.dataLayer.push(['event', event.action, {
      event_category: event.category,
      event_label: event.label,
      value: event.value,
    }]);
  } else {
    console.log('Analytics: GA not available', { gaTrackingId, dataLayerExists: !!window.dataLayer });
  }

  // Отправка в Яндекс.Метрику
  if (ymId && (window as { ym: (...args: unknown[]) => void }).ym) {
    console.log('Analytics: Sending to YM', event);
    (window as { ym: (...args: unknown[]) => void }).ym(ymId, 'reachGoal', event.action, {
      category: event.category,
      label: event.label,
      value: event.value,
    });
  } else {
    console.log('Analytics: YM not available', { ymId, ymExists: !!(window as { ym: (...args: unknown[]) => void }).ym });
  }
};

// Хук для использования аналитики
export const useAnalytics = () => {
  const { trackEvent, trackPageView } = useAnalyticsContext()

  // События аналитики
  const events = useMemo(() => ({
    // Регистрация
    userRegistered: (method: string) => {
      trackEvent({
        action: 'user_registered',
        category: 'auth',
        label: method
      })
    },

    // Первое сообщение
    firstMessageSent: (modelId?: string) => {
      trackEvent({
        action: 'first_message_sent',
        category: 'engagement',
        label: modelId || 'unknown'
      })
    },

    // Изменение настроек
    settingsChanged: (setting: string, value: string | boolean) => {
      trackEvent({
        action: 'settings_changed',
        category: 'settings',
        label: `${setting}:${value}`
      })
    },

    // Просмотр страниц
    pageViewed: (page: string) => {
      trackPageView(page)
    },

    // Дополнительные события
    dialogCreated: (modelId?: string) => {
      trackEvent({
        action: 'dialog_created',
        category: 'engagement',
        label: modelId || 'unknown'
      })
    },

    dialogOpened: (dialogId: string) => {
      trackEvent({
        action: 'dialog_opened',
        category: 'engagement',
        label: dialogId
      })
    },

    modelSelected: (modelId: string) => {
      trackEvent({
        action: 'model_selected',
        category: 'engagement',
        label: modelId
      })
    },

    balanceToppedUp: (amount: number) => {
      trackEvent({
        action: 'balance_topped_up',
        category: 'monetization',
        value: amount
      })
    }
  }), [trackEvent, trackPageView])

  return {
    trackEvent,
    trackPageView,
    events
  }
}