/**
 * Централизованная конфигурация моделей изображений
 */

export const EXCHANGE_RATE = 80

export interface ParameterConfig {
  label: string
  type?: 'select' | 'text' | 'integer' | 'string' | 'image'
  options?: string[]
  default?: string | number
  placeholder?: string
  required?: boolean
  hidden?: boolean
}

export interface PricingConfig {
  base: number
  supplement: number
  variantParameter?: string
  variantPrices?: Record<string, number>
}

export interface ImageModelConfig {
  id: string
  name: string
  description: string
  tags: string[]
  replicateModel: string
  is_recommended?: boolean
  parameters: Record<string, ParameterConfig>
  pricing: PricingConfig
}

export const IMAGE_MODELS: Record<string, ImageModelConfig> = {
  'gemini-3-pro-image-preview': {
    id: 'gemini-3-pro-image-preview',
    name: 'Nano Banana 2',
    description: 'Новейшая модель от Google для генерации высококачественных изображений.',
    tags: ['Google', 'High Quality', 'Fast'],
    replicateModel: 'gemini-3-pro-image-preview', // Placeholder if using Replicate, or internal ID
    is_recommended: true,
    pricing: {
      base: 13, // Adjust pricing as needed
      supplement: 0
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
        options: [
          '21:9', '16:9', '4:3', '3:2',
          '1:1',
          '9:16', '3:4', '2:3',
          '5:4', '4:5'
        ],
        default: '16:9'
      },
      imageSize: {
        label: 'Разрешение',
        type: 'select',
        options: ['1K', '2K', '4K'],
        default: '1K'
      },
      negative_prompt: {
        label: 'Негативный промпт',
        type: 'text',
        placeholder: 'Что исключить из изображения...',
        default: ''
      }
    }
  }
}

// Helper Functions

export function getModelConfig(modelId: string): ImageModelConfig | null {
  return IMAGE_MODELS[modelId] || null
}

export function getModelsList(): ImageModelConfig[] {
  return Object.values(IMAGE_MODELS)
}

export function getModelDisplayName(modelId: string): string {
  return IMAGE_MODELS[modelId]?.name || modelId
}

export function validateModelParameters(
  modelId: string,
  parameters: Record<string, unknown>
): { valid: boolean; errors: string[] } {
  const config = getModelConfig(modelId)
  if (!config) {
    return { valid: false, errors: [`Unknown model: ${modelId}`] }
  }

  const errors: string[] = []

  // Validate parameters based on config
  Object.entries(config.parameters).forEach(([key, paramConfig]) => {
    const value = parameters[key]
    
    // Check required
    if (paramConfig.required) {
      if (value === undefined || value === null || value === '') {
        errors.push(`Параметр "${paramConfig.label}" обязателен для заполнения`)
      }
    }

    if (value !== undefined && value !== null && value !== '') {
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
  const config = IMAGE_MODELS[modelId]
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
    default:
      return value
  }
}

export function calculatePrice(modelId: string, settings: Record<string, unknown> = {}): number {
  const config = IMAGE_MODELS[modelId]
  if (!config?.pricing) return 0

  const { base, supplement, variantParameter, variantPrices } = config.pricing
  let price = base

  if (variantParameter && variantPrices) {
    const value = settings[variantParameter] as string
    if (value && variantPrices[value] !== undefined) {
      price = variantPrices[value]
    }
  }

  return price + supplement
}
