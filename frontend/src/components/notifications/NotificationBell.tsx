import { useState } from 'react'
import { Bell } from 'lucide-react'

import { useNotificationSocket, useUnreadCount } from '@/lib/api/useNotifications'
import { cn } from '@/lib/utils'
import { NotificationPanel } from './NotificationPanel'


export function NotificationBell() {
  const [open, setOpen] = useState(false)
  const { count } = useUnreadCount()

  const { connected } = useNotificationSocket()

  const label = count > 0 ? `Notifications (${count} unread)` : 'Notifications'

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        title={
          connected
            ? label
            : `${label} — live updates unavailable, refreshes when you return to this tab`
        }
        aria-label={label}
        className={cn(
          'relative shrink-0 rounded-lg p-2 transition-colors',
          open ? 'bg-canvas-alt text-ink' : 'text-muted hover:bg-canvas-alt hover:text-ink',
        )}
      >
        <Bell size={17} />

        {/* Hidden entirely at zero — a badge reading "0" is noise that trains
            people to stop looking at the bell. */}
        {count > 0 && (
          <span
            className={cn(
              'absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center',
              'rounded-full bg-risk px-1 text-[10px] font-bold leading-none text-white',
            )}
          >
            {count > 9 ? '9+' : count}
          </span>
        )}
      </button>

      <NotificationPanel open={open} onClose={() => setOpen(false)} />
    </>
  )
}
