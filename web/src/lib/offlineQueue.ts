import { apiRequest } from './api'

export interface QueuedOperation {
  operation_id: string
  entity_type: 'daily_production' | 'attendance' | 'quality_inspection' | 'job_status'
  payload: Record<string, any>
  created_at: string
  status?: 'pending' | 'failed'
  last_error?: string
}

const QUEUE_KEY = 'solarcare_offline_queue_v1'
const CACHE_PREFIX = 'solarcare_cache_'

export function getOfflineQueue(): QueuedOperation[] {
  try {
    return JSON.parse(localStorage.getItem(QUEUE_KEY) || '[]')
  } catch {
    return []
  }
}

export function saveOfflineQueue(items: QueuedOperation[]): void {
  localStorage.setItem(QUEUE_KEY, JSON.stringify(items))
  window.dispatchEvent(new Event('solarcare:queue-changed'))
}

export function enqueueOfflineOperation(
  entity_type: QueuedOperation['entity_type'],
  payload: Record<string, any>,
): QueuedOperation {
  const op: QueuedOperation = {
    operation_id: `op_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    entity_type,
    payload,
    created_at: new Date().toISOString(),
    status: 'pending',
  }
  const q = getOfflineQueue()
  q.push(op)
  saveOfflineQueue(q)
  return op
}

export async function syncOfflineQueue(): Promise<{ synced: number; failed: number }> {
  const q = getOfflineQueue()
  if (q.length === 0) return { synced: 0, failed: 0 }

  const res = await apiRequest<{ results: Array<{ operation_id: string; status: string; error?: string }> }>(
    '/api/v1/sync/batch',
    {
      method: 'POST',
      body: JSON.stringify({
        operations: q.map(({ operation_id, entity_type, payload }) => ({
          operation_id,
          entity_type,
          payload,
        })),
      }),
    },
  )

  const remaining: QueuedOperation[] = []
  let synced = 0
  let failed = 0
  const resultMap = new Map(res.results.map((r) => [r.operation_id, r]))

  for (const op of q) {
    const r = resultMap.get(op.operation_id)
    if (r && ['synced', 'duplicate_skipped', 'merged'].includes(r.status)) {
      synced++
    } else {
      failed++
      remaining.push({ ...op, status: 'failed', last_error: r?.error || 'Sync failed' })
    }
  }
  saveOfflineQueue(remaining)
  return { synced, failed }
}

export function cacheData(key: string, data: any): void {
  try {
    localStorage.setItem(`${CACHE_PREFIX}${key}`, JSON.stringify(data))
  } catch {
    // storage quota ignored
  }
}

export function readCachedData<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(`${CACHE_PREFIX}${key}`)
    return raw ? JSON.parse(raw) : fallback
  } catch {
    return fallback
  }
}
