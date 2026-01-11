import { VideoTaskPersistence, ServerVideoTaskRecovery, PersistedVideoTask } from '../persistence/taskPersistence'
import { getToken } from '../auth'

export const sessionRecovery = {
  storePredictionSnapshot: (snapshot: Partial<PersistedVideoTask>) => {
    if (!snapshot.prediction_id) return
    
    const task: PersistedVideoTask = {
      prediction_id: snapshot.prediction_id,
      user_id: snapshot.user_id || 'unknown',
      session_id: snapshot.session_id || 'unknown',
      prompt: snapshot.prompt || '',
      model_id: snapshot.model_id || 'unknown',
      status: snapshot.status || 'unknown',
      progress: snapshot.progress || 0,
      created_at: snapshot.created_at || Date.now(),
      last_update: snapshot.last_update || Date.now(),
      estimated_completion: 0
    }
    VideoTaskPersistence.saveTask(task)
  },

  recoverSession: async () => {
    const token = getToken()
    if (!token) {
      return {
        activePredictions: [],
        shouldShowRecoveryDialog: false
      }
    }

    const recovery = await ServerVideoTaskRecovery.recoverWithServerValidation(token)
    
    // Map to format expected by store
    const activePredictions = recovery.localTasks.map(task => {
      // Use server status if available
      const serverTask = recovery.serverTasks.find(t => t.prediction_id === task.prediction_id)
      
      return {
        prediction_id: task.prediction_id,
        status: serverTask ? serverTask.status : task.status,
        progress: serverTask ? serverTask.progress : task.progress,
        prompt: task.prompt,
        model_id: task.model_id,
        output_video_url: serverTask?.output_video_url,
        last_update: task.last_update,
        created_at: task.created_at
      }
    })

    return {
      activePredictions,
      shouldShowRecoveryDialog: activePredictions.length > 0
    }
  },

  clearRecoveryData: () => {
    VideoTaskPersistence.clearAllTasks()
  }
}