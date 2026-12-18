import { useEffect, useState } from 'react'
import { fetchChatHealth } from './api'

const POLL_OK_MS = 20000
const RETRY_MIN_MS = 1000
const RETRY_MAX_MS = 10000

export function useChatHealth() {
  const [status, setStatus] = useState<'unknown' | 'online' | 'offline'>('unknown')
  const [database, setDatabase] = useState('unknown')

  useEffect(() => {
    let active = true
    let timer: ReturnType<typeof setTimeout>
    let retryMs = RETRY_MIN_MS

    const probe = async () => {
      let nextMs: number
      try {
        const data = await fetchChatHealth()
        if (!active) return
        setStatus('online')
        setDatabase(data.database || 'unknown')
        retryMs = RETRY_MIN_MS
        nextMs = POLL_OK_MS
      } catch {
        if (!active) return
        setStatus('offline')
        setDatabase('unknown')
        nextMs = retryMs
        retryMs = Math.min(retryMs * 2, RETRY_MAX_MS)
      }
      timer = setTimeout(probe, nextMs)
    }

    probe()
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [])

  return { status, database }
}
