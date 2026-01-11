/**
 * Централизованная конфигурация видео моделей
 * Содержит специфичные параметры для каждой модели
 */

export const EXCHANGE_RATE = 80

export interface ParameterConfig {
  label: string
  type?: 'select' | 'text' | 'integer' | 'string' | 'image'
  options?: string[]
  default?: string | number
  placeholder?: string
  required?: boolean
  requiredForModes?: ('txt2video' | 'img2video')[]
  visibleInModes?: ('txt2video' | 'img2video')[]
  hidden?: boolean
  requiresPro?: boolean
}

export interface PricingConfig {
  base: number
  supplement: number
  variantParameter?: string
  variantPrices?: Record<string, number>
}

export interface VideoModelConfig {
  id: string
  name: string
  description: string
  tags: string[]
  replicateModel: string
  supportedModes: ('txt2video' | 'img2video')[]
  is_recommended?: boolean
  parameters: Record<string, ParameterConfig>
  pricing: PricingConfig
}

export const VIDEO_MODELS: Record<string, VideoModelConfig> = {
  'veo-3.1-fast-enhanced': {
    id: 'veo-3.1-fast-enhanced',
    name: 'Veo 3.1 Fast Enhanced',
    description: 'Быстрая модель Google Veo 3.1 с поддержкой portrait и landscape',
    tags: ['Fast', 'Versatile', '🔥'],
    replicateModel: 'veo-3.1-fast-enhanced',
    supportedModes: ['txt2video', 'img2video'],
    is_recommended: true,
    pricing: {
      base: 8,
      supplement: 1
    },
    parameters: {
      orientation: {
        label: 'Соотношение сторон',
        type: 'select',
        options: ['portrait', 'landscape'],
        default: 'landscape'
      },
      duration: {
        label: 'Длительность (сек)',
        type: 'select',
        options: ['4', '6', '8'],
        default: '8'
      },
      end_image: {
        label: 'Конечный кадр',
        type: 'image',
        visibleInModes: ['img2video'],
        default: ''
      }
    }
  },

  'veo-3': {
    id: 'veo-3',
    name: 'Google Veo 3.1',
    description: 'Базовая модель Google Veo 3.1',
    tags: ['Google', 'Veo'],
    replicateModel: 'veo-3',
    supportedModes: ['txt2video', 'img2video'],
    pricing: {
      base: 8,
      supplement: 1
    },
    parameters: {
      aspectRatio: {
        label: 'Соотношение сторон',
        type: 'select',
        options: ['16:9', '9:16'],
        default: '16:9'
      },
      duration: {
        label: 'Длительность (сек)',
        type: 'select',
        options: ['4', '6', '8'],
        default: '4'
      },
      last_frame: {
        label: 'Конечный кадр',
        type: 'image',
        visibleInModes: ['img2video'],
        default: ''
      },
      image: {
        label: 'Изображение',
        type: 'image',
        required: true,
        visibleInModes: ['img2video'],
        default: ''
      }
    }
  },
  
  'openai/sora-2': {
    id: 'openai/sora-2',
    name: 'OpenAI Sora 2',
    description: 'Новейшая модель от OpenAI для создания реалистичных и креативных видео.',
    tags: ['Realistic', 'High Motion', 'Creative'],
    replicateModel: 'openai/sora-2',
    supportedModes: ['txt2video', 'img2video'],
    pricing: {
      base: 8,
      supplement: 1
    },
    parameters: {
      prompt: {
        label: 'Промпт',
        type: 'text',
        required: true,
        hidden: true,
        default: ''
      },
      aspectRatio: {
        label: 'Соотношение сторон',
        type: 'select',
        options: ['landscape', 'portrait'],
        default: 'landscape'
      },
      duration: {
        label: 'Длительность (сек)',
        type: 'integer',
        options: ['4', '8', '12'],
        default: '4'
      },
      negative_prompt: {
        label: 'Негативный промпт',
        type: 'text',
        placeholder: 'Что исключить из видео...',
        default: ''
      }
    }
  },

  'sora-2-enhanced': {
    id: 'sora-2-enhanced',
    name: 'Sora 2 Enhanced',
    description: 'Улучшенная версия Sora 2 с поддержкой длинных видео и более стабильной генерацией.',
    tags: ['Enhanced', 'Stable', 'Long Video', '🔥'],
    replicateModel: 'sora-2-enhanced', // Not actually Replicate, but used for ID
    supportedModes: ['txt2video', 'img2video'],
    pricing: {
      base: 8,
      supplement: 1
    },
    parameters: {
      prompt: {
        label: 'Промпт',
        type: 'text',
        required: true,
        hidden: true,
        default: ''
      },
      size: {
       label: 'Соотношение сторон',
        type: 'select',
        options: ['1280x720', '720x1280'],
        default: '1280x720'
      },
      seconds: {
        label: 'Длительность (сек)',
        type: 'select',
        options: ['10', '15'],
        default: '10'
      },
      input_reference: {
        label: 'Референс',
        type: 'image',
        requiredForModes: ['img2video'],
        visibleInModes: ['img2video'],
        default: ''
      }
    }
  },

  'kwaivgi/kling-v2.1': {
    id: 'kwaivgi/kling-v2.1',
    name: 'Kling v2.1',
    description: 'Продвинутая модель от Kuaishou для генерации высококачественных видео с отличной детализацией.',
    tags: ['High Detail', 'Professional', 'Fast Generation'],
    replicateModel: 'kwaivgi/kling-v2.1',
    supportedModes: ['img2video'],
    pricing: {
      base: 4,
      supplement: 1,
      variantParameter: 'mode',
      variantPrices: {
        'standard': 4,
        'pro': 7
      }
    },
    parameters: {
      prompt: {
        label: 'Промпт',
        type: 'text',
        required: true,
        hidden: true,
        default: ''
      },
      duration: {
        label: 'Длительность (сек)',
        type: 'integer',
        options: ['5', '10'],
        default: '5'
      },
      mode: {
        label: 'Режим генерации',
        type: 'select',
        options: ['standard', 'pro'],
        default: 'standard'
      },
      negative_prompt: {
        label: 'Негативный промпт',
        type: 'text',
        placeholder: 'Что исключить из видео...',
        default: ''
      },
      start_image: {
        label: 'Начальный кадр',
        type: 'image',
        required: true,
        visibleInModes: ['img2video'],
        default: ''
      },
      end_image: {
        label: 'Конечный кадр',
        type: 'image',
        requiresPro: true,
        visibleInModes: ['img2video'],
        default: ''
      }
    }
  },
  

  'bytedance/seedance-1-pro-fast': {
    id: 'bytedance/seedance-1-pro-fast',
    name: 'Seedance 1 Pro Fast',
    description: 'Быстрая модель от ByteDance для генерации видео с возможностью использования изображения.',
    tags: ['Fast', 'ByteDance', 'Image-to-Video'],
    replicateModel: 'bytedance/seedance-1-pro-fast',
    supportedModes: ['txt2video', 'img2video'],
    pricing: {
      base: 1,
      supplement: 1,
      variantParameter: 'resolution',
      variantPrices: {
        '480p': 1,
        '720p': 2,
        '1080p': 5
      }
    },
    parameters: {
      prompt: {
        label: 'Промпт',
        type: 'text',
        required: true,
        hidden: true,
        default: ''
      },
      resolution: {
        label: 'Разрешение',
        type: 'select',
        options: ['480p', '720p', '1080p'],
        default: '480p'
      },
      aspectRatio: {
        label: 'Соотношение сторон',
        type: 'select',
        options: ['16:9', '4:3', '1:1', '3:4', '9:16', '21:9', '9:21'],
        default: '16:9'
      },
      duration: {
        label: 'Длительность (сек)',
        type: 'integer',
        options: ['4', '8', '12'],
        default: '4'
      },
      image: {
        label: 'Изображение',
        type: 'image',
        requiredForModes: ['img2video'],
        visibleInModes: ['img2video'],
        default: ''
      }
    }
  }
}

// Helper Functions

export function getModelConfig(modelId: string): VideoModelConfig | null {
  return VIDEO_MODELS[modelId] || null
}

export function getModelsList(): VideoModelConfig[] {
  return Object.values(VIDEO_MODELS)
}

export function getModelDisplayName(modelId: string): string {
  return VIDEO_MODELS[modelId]?.name || modelId
}

export function getReplicateModelName(modelId: string): string {
  return VIDEO_MODELS[modelId]?.replicateModel || modelId
}

export function validateModelParameters(
  modelId: string,
  parameters: Record<string, unknown>,
  mode?: 'txt2video' | 'img2video'
): { valid: boolean; errors: string[] } {
  const config = getModelConfig(modelId)
  if (!config) {
    return { valid: false, errors: [`Unknown model: ${modelId}`] }
  }

  const errors: string[] = []

  // Validate parameters based on config
  Object.entries(config.parameters).forEach(([key, paramConfig]) => {
    // Skip validation if parameter is not visible in current mode
    if (mode && paramConfig.visibleInModes && !paramConfig.visibleInModes.includes(mode)) {
      return
    }

    const value = parameters[key]
    
    // Check required
    let isRequired = paramConfig.required
    
    if (mode && paramConfig.requiredForModes) {
      if (paramConfig.requiredForModes.includes(mode)) {
        isRequired = true
      }
    }

    if (isRequired) {
      if (value === undefined || value === null || value === '') {
        errors.push(`Параметр "${paramConfig.label}" обязателен для заполнения`)
      }
    }

    if (value !== undefined && value !== null && value !== '') {
      if (paramConfig.requiresPro) {
        const modeParam = config.parameters['mode']
        const currentMode = parameters['mode'] || modeParam?.default
        if (currentMode !== 'pro') {
          errors.push(`Параметр "${paramConfig.label}" требует режим "Pro"`)
        }
      }

      if (paramConfig.type === 'select' && paramConfig.options && typeof value === 'string') {
        if (!paramConfig.options.includes(value)) {
          errors.push(`Неверно ${key} для ${config.name}: Должно быть одно из ${paramConfig.options.join(', ')}`)
        }
      }
    }
  })

  return {
    valid: errors.length === 0,
    errors
  }
}

export function getDefaultParameters(modelId: string): Record<string, unknown> {
  const config = getModelConfig(modelId)
  if (!config) return {}

  const defaults: Record<string, unknown> = {}

  Object.entries(config.parameters).forEach(([key, paramConfig]) => {
    if (paramConfig.default !== undefined) {
      defaults[key] = paramConfig.default
    }
  })

  return defaults
}
export interface ParameterOption {
  value: string
  label: string
}

export function getParameterOptions(modelId: string, parameterKey: string): ParameterOption[] {
  const config = VIDEO_MODELS[modelId]
  const param = config?.parameters?.[parameterKey]
  
  if (!param || !param.options || param.options.length === 0) return []

  return param.options.map((option: string) => ({
    value: option,
    label: getParameterLabel(parameterKey, option)
  }))
}

function getParameterLabel(parameterKey: string, value: string): string {
  switch (parameterKey) {
    case 'aspectRatio':
      return value
    case 'duration':
      return value
    case 'quality':
      return value === 'Standard' ? 'Стандартное' : 'Высокое'
    case 'animationType':
      return value === 'replace' ? 'Замена' : 'Анимация'
    case 'mode':
      return value === 'standard' ? 'Стандарт' : 'Pro'
    case 'orientation':
      return value === 'portrait' ? 'Портретный' : 'Ландшафтный'
    default:
      return value
  }
}
export function calculatePrice(modelId: string, settings: Record<string, unknown> = {}): number {
  const config = VIDEO_MODELS[modelId]
  if (!config?.pricing) return 0

  const { base, supplement, variantParameter, variantPrices } = config.pricing
  let price = base

  if (variantParameter && variantPrices) {
    const value = settings[variantParameter] as string
    if (value && variantPrices[value] !== undefined) {
      price = variantPrices[value]
    }
  }

  return price * supplement
}
