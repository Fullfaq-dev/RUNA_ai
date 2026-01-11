import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { hapticFeedbackNotificationOccurred } from '@telegram-apps/sdk'
import { getToken } from '@/lib/auth'
import { getDefaultParameters } from '@/config/imageModels'

export interface ImageGeneration {
  id: string
  status: 'queued' | 'starting' | 'processing' | 'succeeded' | 'failed' | 'canceled'
  progress: number
  prompt: string
  modelId: string
  resultUrl?: string
  s3Url?: string
  thumbnailS3Url?: string
  error?: string
  createdAt: number
  settings?: Record<string, unknown>
  estimatedCostCents?: number
  actualCostCents?: number
  _simulatedProgress?: number // Internal: smooth animation between real progress updates
  _progressInterval?: ReturnType<typeof setInterval> // Internal: interval for progress animation
  _isFinishing?: boolean // Internal: flag to indicate we are animating to 100%
}

interface ImageState {
  // Generation state
  generations: ImageGeneration[]
  activeModel: string
  modelSettings: Record<string, Record<string, unknown>>
  
  // Polling state
  isPolling: boolean
  pollingInterval: ReturnType<typeof setInterval> | null

  // History pagination
  isLoadingHistory: boolean
  hasMore: boolean
  
  // Progress simulation
  simulateProgress: (predictionId: string) => void
  stopProgressSimulation: (predictionId: string) => void
  
  // Actions
  setActiveModel: (id: string) => void
  updateModelSettings: (modelId: string, settings: Record<string, unknown>) => void
  startGeneration: (prompt: string, options: Record<string, unknown>, image?: string | null) => Promise<void>
  fetchHistory: (offset?: number, limit?: number) => Promise<void>
  reset: () => void
  checkStatus: () => Promise<void>
  refreshGeneration: (id: string) => Promise<void>
  removeGeneration: (id: string) => void
  
  // Polling management
  startPolling: () => void
  stopPolling: () => void
}

export const useImageStore = create<ImageState>()(
  persist(
    (set, get) => ({
      // Generation state
      generations: [],
      activeModel: 'gemini-3-pro-image-preview',
      modelSettings: {
        'gemini-3-pro-image-preview': getDefaultParameters('gemini-3-pro-image-preview'),
      },

      // Polling state
      isPolling: false,
      pollingInterval: null,

      // History pagination
      isLoadingHistory: false,
      hasMore: true,

      simulateProgress: (predictionId: string) => {
        set((state) => {
          const generations = [...state.generations]
          const index = generations.findIndex(g => g.id === predictionId)
          
          if (index === -1) return state
          
          const gen = generations[index]
          
          // Only simulate if in active status and progress is low
          const isActive = ['queued', 'starting', 'processing'].includes(gen.status)
          if (!isActive || gen.progress >= 95) return state
          
          // Clear existing interval if any
          if (gen._progressInterval) {
            clearInterval(gen._progressInterval)
          }
          
          // Start at current progress or 5%
          const startProgress = gen.progress || 5
          let currentSimulated = gen._simulatedProgress || startProgress
          
          // Increment progress gradually from current to 95%
          const interval = setInterval(() => {
            set((currentState) => {
              const gens = [...currentState.generations]
              const idx = gens.findIndex(g => g.id === predictionId)
              
              if (idx === -1) {
                clearInterval(interval)
                return currentState
              }
              
              const g = gens[idx]

              // Handle finishing state (animate to 100%)
              if (g._isFinishing) {
                // Sync with actual progress if it jumped ahead
                if (g.progress > currentSimulated) {
                  currentSimulated = g.progress
                }

                // Accelerate to 100%
                const remaining = 100 - currentSimulated
                const step = Math.max(5, remaining / 2) // Finish in ~2s max
                currentSimulated = Math.min(100, currentSimulated + step)

                if (currentSimulated >= 100) {
                  clearInterval(interval)
                  gens[idx] = {
                    ...g,
                    status: 'succeeded',
                    progress: 100,
                    _simulatedProgress: 100,
                    _isFinishing: false,
                    _progressInterval: undefined
                  }
                } else {
                  gens[idx] = {
                    ...g,
                    progress: Math.round(currentSimulated),
                    _simulatedProgress: currentSimulated
                  }
                }
                return { generations: gens }
              }
              
              // Stop if no longer in active status or reached 95%
              const isActive = ['queued', 'starting', 'processing'].includes(g.status)
              if (!isActive || currentSimulated >= 95) {
                if (g._progressInterval) {
                  clearInterval(g._progressInterval)
                }
                gens[idx] = {
                  ...g,
                  _progressInterval: undefined
                }
                return { generations: gens }
              }
              
              // Sync with actual progress if it jumped ahead (e.g. via polling)
              if (g.progress > currentSimulated) {
                currentSimulated = g.progress
              }

              // Increment by larger random amount (2-4% per second for images)
              if (currentSimulated < 95) {
                const increment = Math.random() * 2.0 + 2.0  // 2-4%
                currentSimulated = Math.min(95, currentSimulated + increment)
              }
              
              gens[idx] = {
                ...g,
                progress: Math.round(currentSimulated),
                _simulatedProgress: currentSimulated
              }
              
              return { generations: gens }
            })
          }, 1000) // Update every second
          
          generations[index] = {
            ...gen,
            _progressInterval: interval,
            _simulatedProgress: startProgress
          }
          
          return { generations }
        })
      },
      
      stopProgressSimulation: (predictionId: string) => {
        set((state) => {
          const generations = [...state.generations]
          const index = generations.findIndex(g => g.id === predictionId)
          
          if (index !== -1 && generations[index]._progressInterval) {
            clearInterval(generations[index]._progressInterval)
            generations[index] = {
              ...generations[index],
              _progressInterval: undefined,
              _simulatedProgress: undefined
            }
          }
          
          return { generations }
        })
      },

      setActiveModel: (id) => set({ activeModel: id }),
      
      updateModelSettings: (modelId, settings) => set((state) => ({
        modelSettings: {
          ...state.modelSettings,
          [modelId]: { ...state.modelSettings[modelId], ...settings }
        }
      })),

      startGeneration: async (prompt, options, image) => {
        const { activeModel, modelSettings } = get();
        
        try {
          const userData = localStorage.getItem('mitai_user_data')
          const user = userData ? JSON.parse(userData) : null
          const sessionId = `session-${Date.now()}`
          
          const token = getToken()
          const currentSettings = { ...modelSettings[activeModel] }
          const aspectRatio = (currentSettings.aspectRatio || currentSettings.aspect_ratio || "1:1") as string
          
          const response = await fetch('/api/miniapp/image/generate', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              ...(token ? { 'Authorization': `Bearer ${token}` } : {})
            },
            body: JSON.stringify({
              prompt,
              model_id: activeModel,
              settings: currentSettings,
              aspect_ratio: aspectRatio,
              session_id: sessionId,
              image,
              ...options
            }),
          });

          if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Failed to start generation');
          }

          const prediction = await response.json();
          
          // Add new generation to list
          const newGenId = prediction.prediction_id
          set((state) => ({
            generations: [
              {
                id: newGenId,
                status: 'processing',
                progress: 5,
                prompt,
                modelId: activeModel,
                createdAt: Date.now(),
                settings: { ...modelSettings[activeModel], ...options }
              },
              ...state.generations
            ]
          }))
          
          console.log(`Image generation started: ${newGenId}`)
          
          // Start progress simulation
          setTimeout(() => get().simulateProgress(newGenId), 100)
          
          // Start polling
          get().startPolling()
          
        } catch (error: unknown) {
          console.error("Generation error:", error)
        }
      },
      
      startPolling: () => {
        const { pollingInterval } = get()
        
        if (pollingInterval) {
          return
        }
        
        console.log('Starting image polling')
        
        const interval = setInterval(async () => {
          const state = get()
          
          // Find active generations
          const activeGenerations = state.generations.filter(g =>
            ['queued', 'starting', 'processing'].includes(g.status)
          )
          
          if (activeGenerations.length === 0) {
            state.stopPolling()
            return
          }
          
          // Poll for each active generation
          for (const gen of activeGenerations) {
            // Check for timeout (10 minutes)
            const timeSinceCreation = Date.now() - gen.createdAt
            if (timeSinceCreation > 10 * 60 * 1000 && gen.status === 'queued') {
               set((currentState) => {
                  const generations = [...currentState.generations]
                  const index = generations.findIndex(g => g.id === gen.id)
                  if (index !== -1) {
                    generations[index] = {
                      ...generations[index],
                      status: 'failed',
                      error: 'Task stuck in queue - please retry'
                    }
                  }
                  return { generations }
               })
               continue
            }

            try {
              const token = getToken()
              const response = await fetch(`/api/miniapp/image/status/${gen.id}`, {
                headers: {
                  ...(token ? { 'Authorization': `Bearer ${token}` } : {})
                }
              })
              if (response.ok) {
                const data = await response.json()
                
                set((currentState) => {
                  const generations = [...currentState.generations]
                  const index = generations.findIndex(g => g.id === gen.id)
                  
                  if (index !== -1) {
                    const existing = generations[index]

                    // Handle completion with animation
                    if (data.status === 'succeeded' && existing.status !== 'succeeded' && existing._progressInterval) {
                      generations[index] = {
                        ...existing,
                        _isFinishing: true,
                        // Store final data but keep status as processing for now
                        resultUrl: data.output_image_url,
                        s3Url: data.s3_presigned_url,
                        thumbnailS3Url: data.thumbnail_s3_presigned_url,
                      }
                      
                      // Trigger haptic feedback
                      if (hapticFeedbackNotificationOccurred.isAvailable()) {
                        hapticFeedbackNotificationOccurred('success')
                      }
                      
                      return { generations }
                    }

                    // Stop progress simulation if status is final
                    if (['succeeded', 'failed', 'canceled'].includes(data.status)) {
                      console.log(`[Progress Final] ${gen.id}: Status ${data.status}. Stopping simulation.`)
                      get().stopProgressSimulation(gen.id)
                    } else if (['queued', 'starting', 'processing'].includes(data.status) && !existing._progressInterval) {
                      // Start smooth progress animation if not running yet
                      console.log(`[Progress Start] ${gen.id}: Status ${data.status}. Starting simulation.`)
                      setTimeout(() => get().simulateProgress(gen.id), 100)
                    }

                    // Trigger haptic feedback on success
                    if (data.status === 'succeeded' && existing.status !== 'succeeded') {
                      if (hapticFeedbackNotificationOccurred.isAvailable()) {
                        hapticFeedbackNotificationOccurred('success')
                      }
                    }

                    generations[index] = {
                      ...existing,
                      status: data.status,
                      progress: data.progress || (data.status === 'succeeded' ? 100 : existing.progress),
                      resultUrl: data.output_image_url,
                      s3Url: data.s3_presigned_url,
                      thumbnailS3Url: data.thumbnail_s3_presigned_url,
                      error: data.error_message
                    }
                  }
                  
                  return { generations }
                })
              }
            } catch (error) {
              console.error(`Polling error for ${gen.id}:`, error)
            }
          }
        }, 3000) // Poll every 3 seconds
        
        set({
          isPolling: true,
          pollingInterval: interval as ReturnType<typeof setInterval>
        })
      },
      
      stopPolling: () => {
        const { pollingInterval } = get()
        if (pollingInterval) {
          clearInterval(pollingInterval)
          set({
            isPolling: false,
            pollingInterval: null
          })
          console.log('Stopped image polling')
        }
      },

      fetchHistory: async (offset = 0, limit = 10) => {
        set({ isLoadingHistory: true })
        try {
          const token = getToken()
          if (!token) {
            set({ isLoadingHistory: false })
            return
          }

          const params = new URLSearchParams({
            offset: offset.toString(),
            limit: limit.toString()
          })

          const res = await fetch(`/api/miniapp/image/history?${params}`, {
            headers: {
              'Authorization': `Bearer ${token}`
            }
          })

          if (!res.ok) {
            throw new Error(`Failed to fetch history: ${res.status}`)
          }

          const data = await res.json()
          const predictions = data.predictions || []
          
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const mappedGenerations: ImageGeneration[] = predictions.map((p: any) => {
            // For active tasks, start at 5% if no progress yet, for succeeded set 100%, for failed/canceled leave at 0
            let initialProgress = 0
            if (p.status === 'succeeded') {
              initialProgress = 100
            } else if (['queued', 'starting', 'processing'].includes(p.status)) {
              initialProgress = 5
            }
            
            return {
              id: p.prediction_id,
              status: p.status,
              progress: initialProgress,
              prompt: p.prompt,
              modelId: p.model_id,
              resultUrl: p.output_image_url,
              s3Url: p.s3_presigned_url,
              thumbnailS3Url: p.thumbnail_s3_presigned_url,
              error: p.error_message,
              createdAt: new Date(p.created_at).getTime(),
              estimatedCostCents: p.estimated_cost_cents,
              actualCostCents: p.actual_cost_cents
            }
          })

          set((state) => {
            const fetchedIds = new Set(mappedGenerations.map(g => g.id))
            let newGenerations: ImageGeneration[] = []
            
            if (offset === 0) {
               // Preserve active generations not in backend response
               const activeMissing = state.generations.filter(g =>
                 ['queued', 'starting', 'processing'].includes(g.status) &&
                 !fetchedIds.has(g.id)
               )
               
               newGenerations = [...activeMissing, ...mappedGenerations]
               newGenerations.sort((a, b) => b.createdAt - a.createdAt)
            } else {
               const existingMap = new Map(state.generations.map(g => [g.id, g]))
               mappedGenerations.forEach(g => {
                 existingMap.set(g.id, g)
               })
               newGenerations = Array.from(existingMap.values())
               newGenerations.sort((a, b) => b.createdAt - a.createdAt)
            }
            
            return {
              generations: newGenerations,
              hasMore: predictions.length === limit,
              isLoadingHistory: false
            }
          })
          
          // Start progress simulation for active generations
          const state = get()
          const activeGens = state.generations.filter(g =>
            ['queued', 'starting', 'processing'].includes(g.status)
          )
          
          if (activeGens.length > 0) {
            // Start polling
            state.startPolling()
            
            // Start progress simulation for each active generation
            activeGens.forEach(gen => {
              setTimeout(() => get().simulateProgress(gen.id), 100)
            })
          }
        } catch (error) {
          console.error('Error fetching history:', error)
          set({ isLoadingHistory: false })
        }
      },

      reset: () => {
        get().stopPolling()
        set({
          generations: [],
        })
      },

      checkStatus: async () => {
        const { generations, startPolling } = get()
        const hasActive = generations.some(g =>
          ['queued', 'starting', 'processing'].includes(g.status)
        )
        
        if (hasActive) {
          startPolling()
        }
      },

      refreshGeneration: async (id: string) => {
        try {
          const token = getToken()
          const response = await fetch(`/api/miniapp/image/status/${id}`, {
            headers: {
              ...(token ? { 'Authorization': `Bearer ${token}` } : {})
            }
          })
          
          if (response.ok) {
            const data = await response.json()
            
            set((currentState) => {
              const generations = [...currentState.generations]
              const index = generations.findIndex(g => g.id === id)
              
              if (index !== -1) {
                const existing = generations[index]
                generations[index] = {
                  ...existing,
                  status: data.status,
                  progress: data.progress || (data.status === 'succeeded' ? 100 : existing.progress),
                  resultUrl: data.output_image_url,
                  s3Url: data.s3_presigned_url,
                  thumbnailS3Url: data.thumbnail_s3_presigned_url,
                  error: data.error_message
                }
              }
              
              return { generations }
            })
          }
        } catch (error) {
          console.error(`Error refreshing generation ${id}:`, error)
        }
      },

      removeGeneration: (id) => set((state) => ({
        generations: state.generations.filter(g => g.id !== id)
      }))
    }),
    {
      name: 'image-storage',
      partialize: (state) => ({
        activeModel: state.activeModel,
        modelSettings: state.modelSettings,
        // Strip internal fields from generations before persisting
        generations: state.generations.map(g => {
          // eslint-disable-next-line @typescript-eslint/no-unused-vars
          const { _progressInterval, _simulatedProgress, _isFinishing, ...rest } = g
          return rest
        })
      })
    }
  )
)

// Auto-recovery on page load
if (typeof window !== 'undefined') {
  window.addEventListener('load', () => {
    const store = useImageStore.getState()
    store.checkStatus()
  })
  
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      const store = useImageStore.getState()
      store.checkStatus()
    }
  })
}
