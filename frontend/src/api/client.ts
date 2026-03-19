import axios from 'axios'

const API_BASE = ''  // Proxied through Vite in dev, same-origin in production

export const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
})

// ── Types ──────────────────────────────────────────────────────────────────

export interface Package {
  id: number
  source_id: string
  subject: string | null
  total_units: number
  imported_at: string
}

export interface QuestionUnitList {
  id: number
  package_id: number
  primary_question_id: string
  unit_type: 'single' | 'compound'
  question_type: string | null
  subject: string | null
  order_index: number
  stem_preview: string | null
}

export interface ImageRef {
  path: string
  url: string | null
}

export interface SubQuestion {
  thisid: string
  stem_latex: string
  answer: string | null
  solution_latex: string | null
  images: ImageRef[]
}

export interface QuestionUnit {
  id: number
  package_id: number
  primary_question_id: string
  unit_type: 'single' | 'compound'
  question_type: string | null
  subject: string | null
  module: string | null
  stem_latex: string | null
  answer: string | null
  solution_latex: string | null
  options: Record<string, string> | null
  images: ImageRef[]
  sub_questions: SubQuestion[]
  order_index: number
}

export interface ProofreadTask {
  id: number
  package_id: number
  round: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  created_by: string | null
  created_at: string
  completed_at: string | null
  total_units: number
  completed_units: number
}

export interface ProofreadResult {
  id: number
  task_id: number
  unit_id: number
  ai_conclusion: string | null
  ai_markdown_output: string | null
  ai_status: 'pending' | 'processing' | 'done' | 'error'
  previous_ai_output: string | null
  retry_count: number
  human_action: 'pending' | 'reviewed'
  human_note: string | null
  updated_at: string
}

export interface AppSettings {
  ai_provider: string
  dify_api_key: string
  dify_base_url: string
  openai_api_key: string
  anthropic_api_key: string
  gemini_api_key: string
  gemini_model: string
  max_concurrent: number
  tal_api_key: string
  tal_model: string
  tal_reasoning_effort: string
  ai_prompt_round_1: string
  ai_prompt_round_2: string
  ai_prompt_round_3: string
}

// ── API ────────────────────────────────────────────────────────────────────

export const api = {
  packages: {
    list: () => apiClient.get<Package[]>('/api/packages/').then(r => r.data),
    get: (id: number) => apiClient.get<Package>(`/api/packages/${id}`).then(r => r.data),
    import: (file: File) => {
      const form = new FormData()
      form.append('file', file)
      return apiClient.post<Package>('/api/packages/import', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 120000,
      }).then(r => r.data)
    },
    delete: (id: number) => apiClient.delete(`/api/packages/${id}`),
  },
  questions: {
    list: (packageId?: number, page = 1, pageSize = 500) =>
      apiClient.get<QuestionUnitList[]>('/api/questions/', {
        params: { package_id: packageId, page, page_size: pageSize },
      }).then(r => r.data),
    get: (id: number) => apiClient.get<QuestionUnit>(`/api/questions/${id}`).then(r => r.data),
  },
  proofread: {
    listTasks: (packageId?: number) =>
      apiClient.get<ProofreadTask[]>('/api/proofread/tasks', {
        params: { package_id: packageId },
      }).then(r => r.data),
    createTask: (payload: { package_id: number; round: string; created_by?: string }) =>
      apiClient.post<ProofreadTask>('/api/proofread/tasks', payload).then(r => r.data),
    runTask: (taskId: number) =>
      apiClient.post(`/api/proofread/tasks/${taskId}/run`).then(r => r.data),
    getTask: (taskId: number) =>
      apiClient.get<ProofreadTask>(`/api/proofread/tasks/${taskId}`).then(r => r.data),
    listResults: (taskId: number) =>
      apiClient.get<ProofreadResult[]>('/api/proofread/results', {
        params: { task_id: taskId },
      }).then(r => r.data),
    updateResult: (resultId: number, payload: { human_action?: string; human_note?: string }) =>
      apiClient.patch<ProofreadResult>(`/api/proofread/results/${resultId}`, payload).then(r => r.data),
    retryResult: (resultId: number) =>
      apiClient.post(`/api/proofread/results/${resultId}/retry`).then(r => r.data),
    retryFailed: (taskId: number) =>
      apiClient.post<{ message: string; count: number }>(`/api/proofread/tasks/${taskId}/retry-failed`).then(r => r.data),
  },
  settings: {
    get: () => apiClient.get<AppSettings>('/api/settings/').then(r => r.data),
    update: (payload: Partial<AppSettings>) =>
      apiClient.patch<AppSettings>('/api/settings/', payload).then(r => r.data),
    testText: () => apiClient.post<{ success: boolean; response: string; latency_ms: number; conclusion?: string }>('/api/settings/test-text').then(r => r.data),
    testImage: () => apiClient.post<{ success: boolean; response: string; latency_ms: number }>('/api/settings/test-image').then(r => r.data),
  },
  export: {
    downloadSummary: (taskId: number) => {
      window.open(`/api/export/summary?task_id=${taskId}`, '_blank')
    },
    downloadReport: (taskId: number, filter = 'all') => {
      window.open(`/api/export/report?task_id=${taskId}&filter=${filter}`, '_blank')
    },
    openPreview: (taskId: number, filter = 'all') => {
      window.open(`/api/export/preview?task_id=${taskId}&filter=${filter}`, '_blank')
    },
  },
}
