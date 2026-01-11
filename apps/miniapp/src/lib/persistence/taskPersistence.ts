/**
 * Task Persistence Library
 * Обеспечивает сохранность видео генерации при закрытии приложения
 */

export interface PersistedVideoTask {
  prediction_id: string
  user_id: string
  session_id: string  
  prompt: string
  model_id: string
  status: string
  progress: number
  created_at: number
  last_update: number
  estimated_completion: number
}

export class VideoTaskPersistence {
  private static readonly STORAGE_KEY = 'miniapp_persistent_video_tasks'
  private static readonly MAX_TASKS = 10
  private static readonly MAX_AGE_MS = 24 * 60 * 60 * 1000 // 24 hours

  /**
   * Сохраняет задачу для восстановления после offline
   */
  static saveTask(task: PersistedVideoTask): void {
    try {
      const tasks = this.getTasks()
      
      // Update existing or add new
      const existingIndex = tasks.findIndex(t => t.prediction_id === task.prediction_id)
      if (existingIndex >= 0) {
        tasks[existingIndex] = { ...tasks[existingIndex], ...task, last_update: Date.now() }
      } else {
        tasks.push({ ...task, last_update: Date.now() })
      }
      
      // Keep only recent tasks
      const sorted = tasks
        .filter(t => Date.now() - t.created_at < this.MAX_AGE_MS)
        .sort((a, b) => b.last_update - a.last_update)
        .slice(0, this.MAX_TASKS)
      
      localStorage.setItem(this.STORAGE_KEY, JSON.stringify(sorted))
      
      console.log(`Saved video task for recovery: ${task.prediction_id}`)
    } catch (error) {
      console.error('Failed to save task for recovery:', error)
    }
  }

  /**
   * Получает все сохранённые задачи
   */
  static getTasks(): PersistedVideoTask[] {
    try {
      const data = localStorage.getItem(this.STORAGE_KEY)
      return data ? JSON.parse(data) : []
    } catch (error) {
      console.error('Failed to get persisted tasks:', error)
      return []
    }
  }

  /**
   * Получает активные задачи (в процессе генерации)
   */
  static getActiveTasks(): PersistedVideoTask[] {
    return this.getTasks().filter(task => 
      ['queued', 'starting', 'processing'].includes(task.status)
    )
  }

  /**
   * Получает завершённые задачи для показа результатов
   */
  static getCompletedTasks(): PersistedVideoTask[] {
    return this.getTasks().filter(task => 
      ['succeeded', 'failed'].includes(task.status)
    )
  }

  /**
   * Удаляет задачу (при завершении или отмене)
   */
  static removeTask(predictionId: string): void {
    try {
      const tasks = this.getTasks().filter(t => t.prediction_id !== predictionId)
      localStorage.setItem(this.STORAGE_KEY, JSON.stringify(tasks))
      console.log(`Removed completed task: ${predictionId}`)
    } catch (error) {
      console.error('Failed to remove task:', error)
    }
  }

  /**
   * Очищает все задачи (reset)
   */
  static clearAllTasks(): void {
    try {
      localStorage.removeItem(this.STORAGE_KEY)
      console.log('Cleared all persisted tasks')
    } catch (error) {
      console.error('Failed to clear tasks:', error)
    }
  }

  /**
   * Проверка на устаревшие задачи
   */
  static cleanupStaleTasks(): number {
    try {
      const tasks = this.getTasks()
      const fresh = tasks.filter(t => Date.now() - t.last_update < this.MAX_AGE_MS)
      
      if (fresh.length !== tasks.length) {
        localStorage.setItem(this.STORAGE_KEY, JSON.stringify(fresh))
        const removedCount = tasks.length - fresh.length
        console.log(`Cleaned up ${removedCount} stale tasks`)
        return removedCount
      }
      
      return 0
    } catch (error) {
      console.error('Failed to cleanup stale tasks:', error)
      return 0
    }
  }

  /**
   * Получает статистику offline времени
   */
  static getOfflineStats(): {
    totalOfflineTime: number
    longestOfflineTask: PersistedVideoTask | null
    TasksCompletedOffline: PersistedVideoTask[]
  } {
    const tasks = this.getTasks()
    const now = Date.now()
    
    const totalOfflineTime = tasks.reduce((sum, task) => {
      return sum + (now - task.last_update)
    }, 0)

    const longestOfflineTask = tasks.reduce((longest, current) => {
      const currentOffline = now - current.last_update
      const longestOffline = longest ? now - longest.last_update : 0
      return currentOffline > longestOffline ? current : longest
    }, null as PersistedVideoTask | null)

    const TasksCompletedOffline = tasks.filter(task => 
      task.status === 'succeeded' && 
      (now - task.last_update) > 60000 // Completed more than 1 minute ago
    )

    return {
      totalOfflineTime,
      longestOfflineTask,
      TasksCompletedOffline
    }
  }
}

// Enhanced recovery with server-side validation
export class ServerVideoTaskRecovery {
  /**
   * Восстанавливает задачи с проверкой на сервере
   */
  static async recoverWithServerValidation(authToken: string): Promise<{
    localTasks: PersistedVideoTask[]
    serverTasks: Array<{
      prediction_id: string
      status: string
      progress: number
      output_video_url?: string
    }>
    conflicts: Array<{
      prediction_id: string
      local_status: string
      server_status: string
      local_progress: number
      server_progress: number
    }>
    recommendations: string[]
  }> {
    try {
      const localTasks = VideoTaskPersistence.getActiveTasks()
      
      if (localTasks.length === 0) {
        return {
          localTasks: [],
          serverTasks: [],
          conflicts: [],
          recommendations: ['No active tasks to recover']
        }
      }

      // Check server status for each local task
      const serverTasks: Array<{
        prediction_id: string
        status: string
        progress: number
        output_video_url?: string
      }> = []
      const conflicts: Array<{
        prediction_id: string
        local_status: string
        server_status: string
        local_progress: number
        server_progress: number
      }> = []
      const recommendations = []

      for (const localTask of localTasks) {
        try {
          const response = await fetch(
            `/api/miniapp/video/status/${localTask.prediction_id}`,
            {
              headers: {
                'Authorization': `Bearer ${authToken}`
              }
            }
          )

          if (response.ok) {
            const serverTask = await response.json()
            serverTasks.push(serverTask)

            // Check for conflicts
            if (localTask.status !== serverTask.status) {
              conflicts.push({
                prediction_id: localTask.prediction_id,
                local_status: localTask.status,
                server_status: serverTask.status,
                local_progress: localTask.progress,
                server_progress: serverTask.progress
              })

              if (serverTask.status === 'succeeded') {
                recommendations.push(`Video ${localTask.prediction_id.slice(-8)} completed while offline!`)
              } else if (serverTask.status === 'failed') {
                recommendations.push(`Video ${localTask.prediction_id.slice(-8)} failed while offline.`)
              }
            }
          }
        } catch (error) {
          console.error(`Failed to check server status for ${localTask.prediction_id}:`, error)
        }
      }

      return {
        localTasks,
        serverTasks, 
        conflicts,
        recommendations
      }

    } catch (error) {
      console.error('Server recovery validation failed:', error)
      return {
        localTasks: VideoTaskPersistence.getTasks(),
        serverTasks: [],
        conflicts: [],
        recommendations: ['Failed to validate with server - using local data only']
      }
    }
  }
}