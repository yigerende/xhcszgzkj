import { api } from './api'

export interface WorkflowRequest {
  id: string
  title: string
  description: string
  applicant: string
  status: 'PENDING' | 'APPROVED' | 'REJECTED'
  created_at: string
  completed_at?: string | null
  taskId?: string
}
export interface WorkflowHistory {
  id: number
  actor: string
  actor_name?: string
  summary: string
  outcome: string
  trust: string
  created_at: string
  status: string
}
// PC and mobile call the same authorized, audited business commands.
export const listRequests = () => api<WorkflowRequest[]>('/workflow/requests')
export const listTasks = () => api<WorkflowRequest[]>('/workflow/tasks')
export const requestHistory = (id: string) => api<WorkflowHistory[]>(`/workflow/requests/${encodeURIComponent(id)}/history`)
export const startRequest = (title: string, description: string) => api<{ id: string; status: string }>('/workflow/requests', {
  method: 'POST', body: JSON.stringify({ title, description }),
})
export const completeTask = (taskId: string, approved: boolean) => api<{ status: string }>(`/workflow/tasks/${encodeURIComponent(taskId)}/complete`, {
  method: 'POST', body: JSON.stringify({ approved }),
})
