import { sendHeartbeat } from '@/lib/api/auth'

export const IDLE_TIMEOUT_MS = 30 * 60 * 1000
const HEARTBEAT_THROTTLE_MS = 60 * 1000
const WATCH_INTERVAL_MS = 10 * 1000
const LISTENER_THROTTLE_MS = 1000


export function startIdleTimeoutWatcher(onIdle: () => void): () => void {
  const channel = new BroadcastChannel('irs-activity')
  let lastActivity = Date.now()
  let lastHeartbeatSent = 0

  channel.onmessage = (event) => {
    if (typeof event.data === 'number' && event.data > lastActivity) {
      lastActivity = event.data
    }
  }

  function recordActivity() {
    const now = Date.now()
    if (now - lastActivity < LISTENER_THROTTLE_MS) return

    lastActivity = now
    channel.postMessage(now)

    if (now - lastHeartbeatSent > HEARTBEAT_THROTTLE_MS) {
      lastHeartbeatSent = now
      sendHeartbeat().catch(() => {
      })
    }
  }

  const events: (keyof WindowEventMap)[] = ['mousemove', 'keydown', 'click', 'scroll', 'touchstart']
  events.forEach((event) => window.addEventListener(event, recordActivity, { passive: true }))

  const interval = window.setInterval(() => {
    if (Date.now() - lastActivity > IDLE_TIMEOUT_MS) {
      onIdle()
    }
  }, WATCH_INTERVAL_MS)

  return () => {
    events.forEach((event) => window.removeEventListener(event, recordActivity))
    window.clearInterval(interval)
    channel.close()
  }
}
