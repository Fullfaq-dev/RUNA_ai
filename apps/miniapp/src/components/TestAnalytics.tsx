'use client';

import React, { useState } from 'react';
import { trackEventDirect } from '@/lib/analytics';

declare global {
  interface Window {
    gtag?: (command: string, targetId: string, config?: Record<string, unknown>) => void;
  }
}

const TestAnalytics: React.FC = () => {
  const [testResult, setTestResult] = useState<string>('');

  const sendTestEvent = () => {
    setTestResult('Отправка тестового события...');

    try {
      trackEventDirect({
        action: 'test_event_debug',
        category: 'debug',
        label: 'manual_test',
        value: 1
      });
      setTestResult('Тестовое событие отправлено! Проверьте логи браузера и GA в реальном времени.');
    } catch (error) {
      console.error('Error sending test event', error);
      setTestResult('Ошибка при отправке события: ' + (error as Error).message);
    }
  };

  const checkGAStatus = () => {
    const gaTrackingId = process.env.NEXT_PUBLIC_GA_TRACKING_ID;
    const ymId = process.env.NEXT_PUBLIC_YANDEX_METRIKA_ID;
    const dataLayerExists = !!window.dataLayer;
    const currentDomain = window.location.hostname;
    const allowedDomains = process.env.NEXT_PUBLIC_GA_ALLOWED_DOMAINS?.split(',') || ['localhost'];

    const status = {
      gaTrackingId,
      ymId,
      dataLayerExists,
      currentDomain,
      allowedDomains,
      isDomainAllowed: allowedDomains.some(domain => currentDomain.includes(domain) || domain === '*' || currentDomain === 'localhost'),
      dataLayerLength: window.dataLayer?.length || 0,
      ymExists: !!(window as { ym: (...args: unknown[]) => void }).ym,
      dataLayerContents: window.dataLayer ? window.dataLayer.slice(-5) : [], // последние 5 элементов
      gtagExists: typeof window.gtag === 'function'
    };

    console.log('TestAnalytics: GA Status Check', status);
    setTestResult(`Статус GA: ${JSON.stringify(status, null, 2)}`);
  };

  return (
    <div style={{ padding: '20px', border: '1px solid #ccc', margin: '20px' }}>
      <h3>Тестирование Google Analytics</h3>
      <button onClick={sendTestEvent} style={{ marginRight: '10px' }}>
        Отправить тестовое событие
      </button>
      <button onClick={checkGAStatus}>
        Проверить статус GA
      </button>
      {testResult && (
        <pre style={{ marginTop: '10px', background: '#f5f5f5', padding: '10px' }}>
          {testResult}
        </pre>
      )}
    </div>
  );
};

export default TestAnalytics;