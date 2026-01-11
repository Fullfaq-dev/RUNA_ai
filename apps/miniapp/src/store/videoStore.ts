import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { hapticFeedbackNotificationOccurred } from '@telegram-apps/sdk'
import { getToken } from '@/lib/auth'
import { getDefaultParameters } from '@/config/videoModels'

export interface VideoGeneration {
  id: string
  status: 'queued' | 'starting' | 'processing' | 'succeeded' | 'failed' | 'canceled'
  progress: number
  prompt: string
  modelId: string
  resultUrl?: string
  s3Url?: string
  lastFrameUrl?: string
  lastFrameS3Key?: string  // S3 key for sora-2-enhanced reuse
  error?: string
  createdAt: number
  thumbnailUrl?: string // For img2video
  settings?: Record<string, unknown>
  estimatedCostCents?: number
  actualCostCents?: number
  _simulatedProgress?: number // Internal: smooth animation between real progress updates
  _progressInterval?: ReturnType<typeof setInterval> // Internal: interval for progress animation
  _isFinishing?: boolean // Internal: flag to indicate we are animating to 100%
}

interface VideoState {
  // Generation state
  generations: VideoGeneration[]
  activeModel: string
  modelSettings: Record<string, Record<string, unknown>>
  
  // SSE connection state
  isConnected: boolean
  connectionId: string | null
  connectionRetries: number
  lastHeartbeat: number | null
  eventSource: EventSource | null
  sessionId: string
  
  // Fallback polling state
  fallbackPollingActive: boolean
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
  startGeneration: (prompt: string, options: Record<string, unknown>) => Promise<void>
  fetchHistory: (offset?: number, limit?: number) => Promise<void>
  reset: () => void
  checkStatus: () => Promise<void>
  refreshGeneration: (id: string) => Promise<void>
  removeGeneration: (id: string) => void
  
  // SSE management
  connectSSE: (userId: string, sessionId?: string) => void
  disconnectSSE: () => void
  handleSSEMessage: (event: MessageEvent) => void
  
  // Fallback polling
  startFallbackPolling: () => void
  stopFallbackPolling: () => void
}

export const useVideoStore = create<VideoState>()(
  persist(
    (set, get) => ({
      // Generation state
      generations: [],
      activeModel: 'veo-3',
      modelSettings: {
        'veo-3': { ...getDefaultParameters('veo-3'), duration: '8s' },
        'openai/sora-2': { ...getDefaultParameters('openai/sora-2'), aspectRatio: 'portrait' },
        'sora-2-enhanced': getDefaultParameters('sora-2-enhanced'),
        'veo-3.1-fast-fl': getDefaultParameters('veo-3.1-fast-fl'),
        'kwaivgi/kling-v2.1': getDefaultParameters('kwaivgi/kling-v2.1'),
        'bytedance/seedance-1-pro-fast': { ...getDefaultParameters('bytedance/seedance-1-pro-fast'), duration: 4 }
      },

      // SSE connection state
      isConnected: false,
      connectionId: null,
      connectionRetries: 0,
      lastHeartbeat: null,
      eventSource: null,
      sessionId: '',
      
      // Fallback polling state
      fallbackPollingActive: false,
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
          
          // Only simulate if in processing and progress is low
          if (gen.status !== 'processing' || gen.progress >= 95) return state
          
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
              
              // Stop if no longer processing or reached 95% (and not finishing)
              if (g.status !== 'processing' || currentSimulated >= 95) {
                if (g._progressInterval) {
                  clearInterval(g._progressInterval)
                }
                gens[idx] = {
                  ...g,
                  _progressInterval: undefined
                }
                return { generations: gens }
              }
              
              // Sync with actual progress if it jumped ahead (e.g. via SSE)
              if (g.progress > currentSimulated) {
                currentSimulated = g.progress
              }

              // Increment by small random amount
              // For LaoZhang models (slower API), use 0.125-0.5% increment (2x slower)
              // For other models, use 0.25-1.0% increment
              // Only simulate up to 95%. If server sent > 95%, keep it.
              if (currentSimulated < 95) {
                const isLaoZhangModel = ['sora-2-enhanced', 'veo-3.1-fast-fl', 'veo-3.1-fast-enhanced'].includes(g.modelId)
                const increment = isLaoZhangModel
                  ? Math.random() * 0.375 + 0.125  // 0.125-0.5% for LaoZhang (2x slower)
                  : Math.random() * 0.75 + 0.25    // 0.25-1.0% for others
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

      connectSSE: (userId: string, sessionId = 'default') => {
        const { eventSource: existingEventSource } = get()
        
        if (existingEventSource) {
          console.log('Closing existing SSE connection')
          existingEventSource.close()
        }
        
        set({ sessionId })
        
        console.log(`🔌 Attempting to connect SSE: userId=${userId}, sessionId=${sessionId}`)
        
        const eventSource = new EventSource(
          `/api/miniapp/video/events?userId=${userId}&sessionId=${sessionId}`
        )
        
        eventSource.onopen = () => {
          console.log('✅ SSE connection opened for video generation')
          set({
            isConnected: true,
            connectionRetries: 0,
            eventSource
          })
          
          // Stop fallback polling when SSE connects
          get().stopFallbackPolling()
        }
        
        eventSource.onmessage = (event) => {
          console.log('📨 SSE message received:', event.data)
          get().handleSSEMessage(event)
        }
        
        eventSource.onerror = (error) => {
          console.error('❌ SSE connection error:', error)
          set((state) => ({
            isConnected: false,
            connectionRetries: state.connectionRetries + 1
          }))
          
          // Start fallback polling if SSE fails
          console.log('🔄 Starting fallback polling due to SSE error')
          get().startFallbackPolling()
          
          const retries = get().connectionRetries
          if (retries < 5) {
            const delay = Math.min(1000 * Math.pow(2, retries), 30000)
            console.log(`⏰ Will retry SSE connection in ${delay}ms (attempt ${retries + 1}/5)`)
            setTimeout(() => {
              if (get().connectionRetries === retries) {
                get().connectSSE(userId, sessionId)
              }
            }, delay)
          } else {
            console.warn('⚠️ Max SSE retry attempts reached, relying on fallback polling')
          }
        }
        
        set({ eventSource })
      },
      
      disconnectSSE: () => {
        const { eventSource } = get()
        if (eventSource) {
          eventSource.close()
          set({
            eventSource: null,
            isConnected: false,
            connectionId: null
          })
        }
        get().stopFallbackPolling()
      },
      
      handleSSEMessage: (event: MessageEvent) => {
        try {
          const data = JSON.parse(event.data)
          
          switch (data.type) {
            case 'connected':
              set({
                connectionId: data.connectionId,
                isConnected: true
              })
              console.log('Video SSE connected:', data.connectionId)
              break
              
            case 'heartbeat':
              set({ lastHeartbeat: Date.now() })
              break
              
            case 'video_update':
              const update = data.data
              const predictionId = update.prediction_id || update.replicate_prediction_id
              
              set((state) => {
                const generations = [...state.generations]
                const index = generations.findIndex(g => g.id === predictionId)
                
                if (index !== -1) {
                  const gen = generations[index]
                  
                  // Handle completion with animation
                  if (update.status === 'succeeded' && gen.status !== 'succeeded' && gen._progressInterval) {
                    generations[index] = {
                      ...gen,
                      _isFinishing: true,
                      // Store final data but keep status as processing for now
                      resultUrl: update.s3_presigned_url || update.output_video_url || gen.resultUrl,
                      s3Url: update.s3_presigned_url || gen.s3Url,
                      lastFrameUrl: update.last_frame_url || gen.lastFrameUrl,
                    }
                    
                    // Trigger haptic feedback
                    if (hapticFeedbackNotificationOccurred.isAvailable()) {
                      hapticFeedbackNotificationOccurred('success')
                    }
                    
                    return { generations }
                  }

                  // Handle completion with animation
                  if (update.status === 'succeeded' && gen.status !== 'succeeded' && gen._progressInterval) {
                    generations[index] = {
                      ...gen,
                      _isFinishing: true,
                      // Store final data but keep status as processing for now
                      resultUrl: update.s3_presigned_url || update.output_video_url || gen.resultUrl,
                      s3Url: update.s3_presigned_url || gen.s3Url,
                      lastFrameUrl: update.last_frame_url || gen.lastFrameUrl,
                    }
                    
                    // Trigger haptic feedback
                    if (hapticFeedbackNotificationOccurred.isAvailable()) {
                      hapticFeedbackNotificationOccurred('success')
                    }
                    
                    return { generations }
                  }

                  // Stop progress simulation if status is final
                  if (['succeeded', 'failed', 'canceled'].includes(update.status)) {
                    console.log(`[Progress Final] ${predictionId}: Status ${update.status}. Stopping simulation. Current progress: ${gen.progress}%, Update progress: ${update.progress}%`)
                    get().stopProgressSimulation(predictionId)
                  } else if (update.status === 'processing' && !gen._progressInterval) {
                    // Start smooth progress animation when first entering processing
                    setTimeout(() => get().simulateProgress(predictionId), 100)
                  }
                  
                  // Trigger haptic feedback on success
                  if (update.status === 'succeeded' && gen.status !== 'succeeded') {
                    if (hapticFeedbackNotificationOccurred.isAvailable()) {
                      hapticFeedbackNotificationOccurred('success')
                    }
                    // Refresh to get final URLs (last_frame_url, etc)
                    get().refreshGeneration(predictionId)
                  }

                  // Calculate monotonic progress
                  const newProgress = update.progress || gen.progress
                  const isProcessing = update.status === 'processing' && gen.status === 'processing'
                  const safeProgress = isProcessing
                    ? Math.max(newProgress, gen.progress)
                    : newProgress

                  // Update generation state
                  generations[index] = {
                    ...gen,
                    status: update.status,
                    progress: safeProgress,
                    // Sync simulation tracker if we jumped ahead
                    _simulatedProgress: isProcessing
                      ? Math.max(gen._simulatedProgress || 0, safeProgress)
                      : gen._simulatedProgress,
                    resultUrl: update.s3_presigned_url || update.output_video_url || gen.resultUrl,
                    s3Url: update.s3_presigned_url || gen.s3Url,
                    lastFrameUrl: update.last_frame_url || gen.lastFrameUrl,
                    error: update.error_message || gen.error
                  }
                  
                  // If finished, stop polling if this was the only active one
                  if (['succeeded', 'failed', 'canceled'].includes(update.status)) {
                    // Check if any other generations are active
                    const hasActive = generations.some(g =>
                      g.id !== predictionId && ['queued', 'starting', 'processing'].includes(g.status)
                    )
                    if (!hasActive) {
                      get().stopFallbackPolling()
                    }
                  }
                  
                  return { generations }
                }
                return state
              })
              break
          }
        } catch (error) {
          console.error('Error parsing SSE message:', error)
        }
      },

      startGeneration: async (prompt, options) => {
        const { activeModel, modelSettings, connectSSE } = get();
        
        try {
          // Ensure SSE connection
          const userData = localStorage.getItem('mitai_user_data')
          const user = userData ? JSON.parse(userData) : null
          // ВАЖНО: Используем UUID (user.id), НЕ tg_id, для совпадения с broadcast
          const userId = user?.id ? String(user.id) : (user?.tg_id ? String(user.tg_id) : 'temp-user-id')
          
          console.log('Starting generation for user:', userId, user?.id ? '(UUID)' : '(TG_ID - WARNING: might fail broadcast)')
          
          const sessionId = get().sessionId || `session-${Date.now()}`
          
          if (!get().isConnected) {
            connectSSE(userId, sessionId)
          }
          
          const token = getToken()
          // Prepare settings with type conversions
          const currentSettings = { ...modelSettings[activeModel] }
          
          // Ensure duration is an integer if it's a string (e.g. "5s" -> 5)
          if (currentSettings['duration']) {
            const val = currentSettings['duration']
            if (typeof val === 'string') {
              const parsed = parseInt(val)
              if (!isNaN(parsed)) {
                currentSettings['duration'] = parsed
              }
            }
          }

          const response = await fetch('/api/replicate/generate', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              ...(token ? { 'Authorization': `Bearer ${token}` } : {})
            },
            body: JSON.stringify({
              prompt,
              model: activeModel,
              settings: currentSettings,
              ...options
            }),
          });

          if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Failed to start generation');
          }

          const prediction = await response.json();
          
          // Add new generation to list
          set((state) => ({
            generations: [
              {
                id: prediction.id,
                status: 'queued',
                progress: 0,
                prompt,
                modelId: activeModel,
                createdAt: Date.now(),
                thumbnailUrl: options.image as string | undefined,
                settings: { ...modelSettings[activeModel], ...options }
              },
              ...state.generations
            ]
          }))
          
          console.log(`Video generation started via RabbitMQ: ${prediction.id}`)
          
          console.log('📊 Generation created, checking SSE connection status:', get().isConnected)
          
          // Always start fallback polling to ensure we get updates
          // This will poll regardless of SSE status for more reliability
          get().startFallbackPolling()
          
        } catch (error: unknown) {
          console.error("Generation error:", error)
          // We could add a failed generation entry here if we wanted to show it in history
        }
      },
      
      // Fallback polling when SSE is unavailable
      startFallbackPolling: () => {
        const { pollingInterval } = get()
        
        if (pollingInterval) {
          return
        }
        
        console.log('Starting fallback polling')
        
        const interval = setInterval(async () => {
          const state = get()
          
          // Find active generations
          const activeGenerations = state.generations.filter(g =>
            ['queued', 'starting', 'processing'].includes(g.status)
          )
          
          if (activeGenerations.length === 0) {
            state.stopFallbackPolling()
            return
          }
          
          // Poll for each active generation
          for (const gen of activeGenerations) {
            // Check for timeout (10 minutes) - ONLY for queued status
            // Let Replicate handle timeouts for starting/processing tasks
            const timeSinceCreation = Date.now() - gen.createdAt
            if (timeSinceCreation > 10 * 60 * 1000 && gen.status === 'queued') {
               // If stuck in queued for > 10 mins, mark as failed/timeout locally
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
              const response = await fetch(`/api/replicate/status?id=${gen.id}`, {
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
                    // Fallback logic: use s3_presigned_url if available, otherwise output_video_url
                    const outputUrl = Array.isArray(data.output) ? data.output[0] : data.output
                    const resultUrl = data.s3_presigned_url || outputUrl || generations[index].resultUrl

                    const existing = generations[index]

                    // Handle completion with animation
                    if (data.status === 'succeeded' && existing.status !== 'succeeded' && existing._progressInterval) {
                      generations[index] = {
                        ...existing,
                        _isFinishing: true,
                        resultUrl: resultUrl,
                        s3Url: data.s3_presigned_url || existing.s3Url,
                        lastFrameUrl: data.last_frame_url || existing.lastFrameUrl,
                      }
                      
                      if (hapticFeedbackNotificationOccurred.isAvailable()) {
                        hapticFeedbackNotificationOccurred('success')
                      }
                      
                      return { generations }
                    }

                    // Trigger haptic feedback on success
                    if (data.status === 'succeeded' && existing.status !== 'succeeded') {
                      if (hapticFeedbackNotificationOccurred.isAvailable()) {
                        hapticFeedbackNotificationOccurred('success')
                      }
                    }

                    const newProgress = data.progress || existing.progress
                    const isProcessing = data.status === 'processing' && existing.status === 'processing'
                    const safeProgress = isProcessing
                      ? Math.max(newProgress, existing.progress)
                      : newProgress

                    generations[index] = {
                      ...existing,
                      status: data.status,
                      progress: safeProgress,
                      // Sync simulation if needed
                      _simulatedProgress: isProcessing
                        ? Math.max(existing._simulatedProgress || 0, safeProgress)
                        : existing._simulatedProgress,
                      resultUrl: resultUrl,
                      s3Url: data.s3_presigned_url || existing.s3Url,
                      lastFrameUrl: data.last_frame_url || existing.lastFrameUrl,
                      error: data.error
                    }
                  }
                  
                  return { generations }
                })
              }
            } catch (error) {
              console.error(`Fallback polling error for ${gen.id}:`, error)
            }
          }
        }, 5000) // Poll every 5 seconds
        
        set({
          fallbackPollingActive: true,
          pollingInterval: interval as ReturnType<typeof setInterval>
        })
      },
      
      stopFallbackPolling: () => {
        const { pollingInterval } = get()
        if (pollingInterval) {
          clearInterval(pollingInterval)
          set({
            fallbackPollingActive: false,
            pollingInterval: null
          })
          console.log('Stopped fallback polling')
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

          const res = await fetch(`/api/miniapp/video/history?${params}`, {
            headers: {
              'Authorization': `Bearer ${token}`
            }
          })

          if (!res.ok) {
            throw new Error(`Failed to fetch history: ${res.status}`)
          }

          const data = await res.json()
          const predictions = data.predictions || []
          
          // DEBUG: Log what we got from backend
          console.log(`[DEBUG] fetchHistory - offset=${offset}, received ${predictions.length} predictions from backend`)
          console.log(`[DEBUG] Current localStorage generations count:`, get().generations.length)
          
          // eslint-disable-next-line @typescript-eslint/no-explicit-any
          const mappedGenerations: VideoGeneration[] = predictions.map((p: any) => ({
            id: p.prediction_id,
            status: p.status,
            progress: p.progress || 0,
            prompt: p.prompt,
            modelId: p.model_id,
            resultUrl: p.s3_presigned_url || p.output_video_url,
            s3Url: p.s3_presigned_url,
            lastFrameUrl: p.last_frame_url,
            lastFrameS3Key: p.last_frame_s3_key,
            error: p.error_message,
            createdAt: new Date(p.created_at).getTime(),
            thumbnailUrl: p.input_image_url,
            estimatedCostCents: p.estimated_cost_cents,
            actualCostCents: p.actual_cost_cents
          }))

          set((state) => {
            // Helper to merge new data with existing state, preserving simulation
            const mergeGeneration = (newGen: VideoGeneration) => {
              const existing = state.generations.find(g => g.id === newGen.id)
              if (existing && existing.status === 'processing' && newGen.status === 'processing') {
                const safeProgress = Math.max(newGen.progress, existing.progress)
                return {
                  ...newGen,
                  // Preserve simulation state, but sync if progress jumped ahead
                  _simulatedProgress: Math.max(existing._simulatedProgress || 0, safeProgress),
                  _progressInterval: existing._progressInterval,
                  // Keep the higher progress to avoid visual jumps backward
                  progress: safeProgress
                }
              }
              return newGen
            }

            const mergedMappedGenerations = mappedGenerations.map(mergeGeneration)
            const fetchedIds = new Set(mergedMappedGenerations.map(g => g.id))
            
            let newGenerations: VideoGeneration[] = []
            
            if (offset === 0) {
               // If refreshing (offset 0), preserve ONLY ACTIVE generations from local state
               // that are missing from the backend response (to handle eventual consistency)
               const activeMissing = state.generations.filter(g =>
                 ['queued', 'starting', 'processing'].includes(g.status) &&
                 !fetchedIds.has(g.id)
               )
               
               // DEBUG: Log filtering logic
               console.log(`[DEBUG] Active missing from backend:`, activeMissing.length)
               
               // Only use fresh data from backend + preserve active tasks
               newGenerations = [...activeMissing, ...mergedMappedGenerations]
               
               console.log(`[DEBUG] Final generations count after merge:`, newGenerations.length)
               
               // Sort by createdAt desc to be safe
               newGenerations.sort((a, b) => b.createdAt - a.createdAt)
            } else {
               // Append mode: add only new unique items
               // For existing items, we prefer the NEW data (fresh URLs) if available
               const existingMap = new Map(state.generations.map(g => [g.id, g]))
               
               // Update existing items with new data (fresh URLs)
               mergedMappedGenerations.forEach(g => {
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
        } catch (error) {
          console.error('Error fetching history:', error)
          set({ isLoadingHistory: false })
        }
      },

      reset: () => {
        get().stopFallbackPolling()
        set({
          generations: [],
          isConnected: false,
          connectionId: null
        })
      },

      checkStatus: async () => {
        // Check for any unfinished generations and start polling if needed
        const { generations, startFallbackPolling } = get()
        const hasActive = generations.some(g =>
          ['queued', 'starting', 'processing'].includes(g.status)
        )
        
        if (hasActive) {
          startFallbackPolling()
        }
      },

      refreshGeneration: async (id: string) => {
        try {
          const token = getToken()
          const response = await fetch(`/api/replicate/status?id=${id}`, {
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
                const outputUrl = Array.isArray(data.output) ? data.output[0] : data.output
                const resultUrl = data.s3_presigned_url || outputUrl || generations[index].resultUrl

                const existing = generations[index]
                const isProcessing = existing.status === 'processing' && data.status === 'processing'
                
                const newProgress = data.progress || existing.progress
                const safeProgress = isProcessing
                    ? Math.max(newProgress, existing.progress)
                    : newProgress

                generations[index] = {
                  ...existing,
                  status: data.status,
                  progress: safeProgress,
                  // Sync simulation if needed
                  _simulatedProgress: isProcessing
                    ? Math.max(existing._simulatedProgress || 0, safeProgress)
                    : existing._simulatedProgress,
                  resultUrl: resultUrl,
                  s3Url: data.s3_presigned_url || existing.s3Url,
                  lastFrameUrl: data.last_frame_url || existing.lastFrameUrl,
                  error: data.error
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
      name: 'video-storage',
      // Only persist user preferences and history
      partialize: (state) => ({
        activeModel: state.activeModel,
        modelSettings: state.modelSettings,
        // Strip internal fields from generations before persisting
        generations: state.generations.map(g => {
          // eslint-disable-next-line @typescript-eslint/no-unused-vars
          const { _progressInterval, _simulatedProgress, ...rest } = g
          return rest
        })
      })
    }
  )
)

// Auto-recovery on page load
if (typeof window !== 'undefined') {
  window.addEventListener('load', () => {
    const store = useVideoStore.getState()
    store.checkStatus()
  })
  
  // Handle page visibility changes (mobile app switching)
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      const store = useVideoStore.getState()
      store.checkStatus()
    }
  })
}

// Fetch history on mount is now handled by the component
