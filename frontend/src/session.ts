import { apiError, type ApiError } from './i18n'

// A response that races with logout must never populate the next session.
let epoch = 0
let expiredHandler: (() => void) | null = null
const pending = new Set<AbortController>()

export function onSessionExpired(handler: (() => void) | null) {
  expiredHandler = handler
}

export function resetSessionRequests() {
  epoch++
  for (const controller of pending) controller.abort()
  pending.clear()
}

export async function requestJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  const started = epoch
  const controller = new AbortController()
  pending.add(controller)
  try {
    const response = await fetch(path, { ...options, signal: controller.signal })
    const body = (await response.json()) as ApiError & T
    if (started !== epoch) throw new Error(apiError({ error_code: 'AUTH_REQUIRED' }))
    if (!response.ok) {
      if (
        (response.status === 401 && body.error_code === 'AUTH_REQUIRED') ||
        (response.status === 403 && body.error_code === 'AUTH_SESSION_INVALID')
      ) {
        expiredHandler?.()
      }
      throw new Error(apiError(body))
    }
    return body
  } finally {
    pending.delete(controller)
  }
}
