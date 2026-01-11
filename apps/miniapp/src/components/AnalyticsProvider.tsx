'use client';

import React, { createContext, useContext, useEffect, ReactNode } from 'react';
import { usePathname } from 'next/navigation';

// Типы для событий аналитики
interface AnalyticsEvent {
  action: string;
  category?: string;
  label?: string;
  value?: number;
}

// Контекст для аналитики
interface AnalyticsContextType {
  trackEvent: (event: AnalyticsEvent) => void;
  trackPageView: (page: string) => void;
}

const AnalyticsContext = createContext<AnalyticsContextType | undefined>(undefined);

// Провайдер аналитики
interface AnalyticsProviderProps {
  children: ReactNode;
}

export const AnalyticsProvider: React.FC<AnalyticsProviderProps> = ({ children }) => {
  // Получаем ID из переменных окружения
  const gaTrackingId = process.env.NEXT_PUBLIC_GA_TRACKING_ID;
  const ymId = process.env.NEXT_PUBLIC_YANDEX_METRIKA_ID;
  const pathname = usePathname();

  useEffect(() => {
    // Проверка разрешенных доменов для GA
    const allowedDomains = process.env.NEXT_PUBLIC_GA_ALLOWED_DOMAINS?.split(',') || ['localhost'];
    const currentDomain = typeof window !== 'undefined' ? window.location.hostname : '';
    const isDomainAllowed = allowedDomains.some(domain => currentDomain.includes(domain) || domain === '*' || currentDomain === 'localhost');

    console.log('AnalyticsProvider: GA Initialization Check', {
      gaTrackingId,
      currentDomain,
      allowedDomains,
      isDomainAllowed,
      ymId,
      envVars: {
        NEXT_PUBLIC_GA_TRACKING_ID: process.env.NEXT_PUBLIC_GA_TRACKING_ID,
        NEXT_PUBLIC_GA_ALLOWED_DOMAINS: process.env.NEXT_PUBLIC_GA_ALLOWED_DOMAINS,
        NEXT_PUBLIC_YANDEX_METRIKA_ID: process.env.NEXT_PUBLIC_YANDEX_METRIKA_ID
      }
    });

    // Инициализация Google Analytics
    if (gaTrackingId && typeof window !== 'undefined' && isDomainAllowed) {
      // Добавляем async script для загрузки gtag
      const script1 = document.createElement('script');
      script1.async = true;
      script1.src = `https://www.googletagmanager.com/gtag/js?id=${gaTrackingId}`;
      document.head.appendChild(script1);

      // Добавляем inline script для инициализации gtag
      const script2 = document.createElement('script');
      script2.innerHTML = `
        window.dataLayer = window.dataLayer || [];
        function gtag(){dataLayer.push(arguments);}
        gtag('js', new Date());
        gtag('config', '${gaTrackingId}');
      `;
      document.head.appendChild(script2);

      console.log('AnalyticsProvider: GA scripts added to head', { gaTrackingId });
    }

    // Инициализация Яндекс.Метрики
    if (ymId && typeof window !== 'undefined') {
      // Загружаем скрипт Яндекс.Метрики
      const script = document.createElement('script');
      script.async = true;
      script.src = 'https://mc.yandex.ru/metrika/tag.js';
      document.head.appendChild(script);

      script.onload = () => {
        // Инициализируем Метрику
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (window as any).ym = (window as any).ym || function(...args: unknown[]) {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          ((window as any).ym.a = (window as any).ym.a || []).push(args);
        };
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (window as any).ym.l = +new Date();
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        (window as any).ym(ymId, 'init', {
          clickmap: true,
          trackLinks: true,
          accurateTrackBounce: true,
          webvisor: true
        });
      };
    }
  }, [gaTrackingId, ymId]);

  // Отслеживание просмотров страниц при изменении pathname
  useEffect(() => {
    if (pathname) {
      trackPageView(pathname);
    }
  }, [pathname]);

  // Функция для отправки событий
  const trackEvent = (event: AnalyticsEvent) => {
    if (typeof window === 'undefined') {
      return;
    }

    console.log('AnalyticsProvider: trackEvent called', event);

    // Отправка в Google Analytics
    if (gaTrackingId && window.dataLayer) {
      console.log('AnalyticsProvider: Sending to GA', event);
      window.dataLayer.push(['event', event.action, {
        event_category: event.category,
        event_label: event.label,
        value: event.value,
      }]);
    } else {
      console.log('AnalyticsProvider: GA not available', { gaTrackingId, dataLayerExists: !!window.dataLayer });
    }

    // Отправка в Яндекс.Метрику
    if (ymId && (window as { ym: (...args: unknown[]) => void }).ym) {
      console.log('AnalyticsProvider: Sending to YM', event);
      (window as { ym: (...args: unknown[]) => void }).ym(ymId, 'reachGoal', event.action, {
        category: event.category,
        label: event.label,
        value: event.value,
      });
    } else {
      console.log('AnalyticsProvider: YM not available', { ymId, ymExists: !!(window as { ym: (...args: unknown[]) => void }).ym });
    }
  };

  // Функция для отслеживания просмотров страниц
  const trackPageView = (page: string) => {
    if (typeof window === 'undefined') {
      return;
    }

    console.log('AnalyticsProvider: trackPageView called', page);

    // Google Analytics
    if (gaTrackingId && window.dataLayer) {
      console.log('AnalyticsProvider: Sending page view to GA', page);
      window.dataLayer.push(['config', gaTrackingId, {
        page_path: page,
      }]);
    } else {
      console.log('AnalyticsProvider: GA not available for page view', { gaTrackingId, dataLayerExists: !!window.dataLayer });
    }

    // Яндекс.Метрика
    if (ymId && (window as { ym: (...args: unknown[]) => void }).ym) {
      console.log('AnalyticsProvider: Sending page view to YM', page);
      (window as { ym: (...args: unknown[]) => void }).ym(ymId, 'hit', page);
    } else {
      console.log('AnalyticsProvider: YM not available for page view', { ymId, ymExists: !!(window as { ym: (...args: unknown[]) => void }).ym });
    }
  };

  const value: AnalyticsContextType = {
    trackEvent,
    trackPageView,
  };

  return (
    <AnalyticsContext.Provider value={value}>
      {children}
    </AnalyticsContext.Provider>
  );
};

// Хук для использования аналитики
export const useAnalytics = (): AnalyticsContextType => {
  const context = useContext(AnalyticsContext);
  if (!context) {
    // Возвращаем заглушки, если контекст не доступен
    console.warn('useAnalytics: AnalyticsProvider not found, using no-op functions');
    return {
      trackEvent: (event: AnalyticsEvent) => {
        console.warn('AnalyticsProvider not available, skipping event tracking', event);
      },
      trackPageView: (page: string) => {
        console.warn('AnalyticsProvider not available, skipping page view tracking', page);
      },
    };
  }
  return context;
};

// Глобальные типы для TypeScript
declare global {
  interface Window {
    dataLayer: unknown[];
    ym: (...args: unknown[]) => void;
  }
}