import { useState, useRef, useEffect } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { Moon, Sun, LogOut, ChevronDown } from 'lucide-react'
import { useAuth } from '@/features/auth/AuthContext'
import { useTheme } from '@/theme/ThemeContext'
import { pagesForUser } from '@/lib/roleAccess'
import { PAGE_DEFS, childVisible, type PageDef } from '@/lib/pages'
import { NotificationBell } from '@/components/notifications/NotificationBell'
import { cn } from '@/lib/utils'
import logo from '@/assets/irs.svg'


const HOVER_CLOSE_MS = 150

function GroupNavItem({ item }: { item: PageDef & { children: NonNullable<PageDef['children']> } }) {
  const { pathname } = useLocation()
  const childActive = item.children.some((c) => pathname === c.path || pathname.startsWith(c.path + '/'))
  const [open, setOpen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const menuRef = useRef<HTMLDivElement>(null)
  const closeTimer = useRef<number | null>(null)
  const openedByPointer = useRef(false)
  const Icon = item.icon

  const cancelClose = () => {
    if (closeTimer.current !== null) {
      window.clearTimeout(closeTimer.current)
      closeTimer.current = null
    }
  }
  const scheduleClose = () => {
    cancelClose()
    closeTimer.current = window.setTimeout(() => {
      openedByPointer.current = false
      setOpen(false)
    }, HOVER_CLOSE_MS)
  }
  useEffect(() => cancelClose, [])

  const focusFirstItem = () => {
    window.setTimeout(() => {
      menuRef.current?.querySelector<HTMLElement>('a')?.focus()
    }, 0)
  }

  useEffect(() => {
    if (!open) return
    function handlePointerDown(e: PointerEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    function handleKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        setOpen(false)
        if (containerRef.current?.contains(document.activeElement)) buttonRef.current?.focus()
      }
    }
    document.addEventListener('pointerdown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  return (
    <div
      className="relative"
      ref={containerRef}
      onPointerEnter={(e) => {
        if (e.pointerType === 'touch') return
        cancelClose()
        if (!open) openedByPointer.current = true
        setOpen(true)
      }}
      onPointerLeave={(e) => {
        if (e.pointerType === 'touch') return
        scheduleClose()
      }}
    >
      <button
        ref={buttonRef}
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={(e) => {
          const fromKeyboard = e.detail === 0
          if (!fromKeyboard && openedByPointer.current) {
            openedByPointer.current = false
            return
          }
          const next = !open
          setOpen(next)
          if (next && fromKeyboard) focusFirstItem()
        }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault()
            setOpen(true)
            focusFirstItem()
          }
        }}
        className={cn(
          'flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
          childActive ? 'bg-brand text-on-brand shadow-sm' : 'text-ink hover:bg-canvas-alt',
        )}
      >
        <Icon size={16} />
        {item.label}
        <ChevronDown size={13} className={cn('transition-transform duration-200', open && 'rotate-180')} />
      </button>
      {open && (
        <div
          ref={menuRef}
          role="menu"
          className="animate-scale-in absolute left-0 top-full z-20 flex w-48 flex-col gap-1 rounded-xl border border-line bg-surface p-1.5 shadow-lg"
        >
          {item.children.map((child) => (
            <NavLink
              key={child.path}
              to={child.path}
              role="menuitem"
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                cn(
                  'rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                  isActive ? 'bg-brand text-on-brand' : 'text-ink hover:bg-canvas-alt',
                )
              }
            >
              {child.label}
            </NavLink>
          ))}
        </div>
      )}
    </div>
  )
}


export function TopNav() {
  const { user, logout } = useAuth()
  const { dark, toggle } = useTheme()
  const allowed = pagesForUser(user)

  const visiblePages = PAGE_DEFS
    .filter((p) => allowed.includes(p.key))
    .map((page) => {
      if (!page.children) return page
      return {
        ...page,
        children: page.children.filter((child) => childVisible(user, child)),
      }
    })
    .filter((page) => !page.children || page.children.length > 0)

  return (
    <header
      className={cn(
        'relative z-20 flex h-16 shrink-0 items-center gap-5 border-b-2 border-line/80 bg-sidebar/25 px-5 dark:border-line/45 dark:bg-sidebar/38',
        'shadow-[inset_0_-1px_0_rgba(255,255,255,0.5)] dark:shadow-[inset_0_-1px_0_rgba(255,255,255,0.06)]',
      )}
    >
      <div className="flex shrink-0 items-center gap-2.5">
        <img src={logo} alt="IRS" className="h-8 w-8 object-contain" />
        <div className="leading-tight">
          <p className="font-display text-sm font-bold text-navy">IRS</p>
          <p className="text-[10px] font-bold text-brand">Intelligent Reporting System</p>
        </div>
      </div>

      <nav className="flex flex-1 items-center gap-1">
        {visiblePages.map((page) => {
          if (page.children) {
            return <GroupNavItem key={page.key} item={page as PageDef & { children: NonNullable<PageDef['children']> }} />
          }
          const Icon = page.icon
          return (
            <NavLink
              key={page.key}
              to={page.path}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                  isActive ? 'bg-brand text-on-brand shadow-sm' : 'text-ink hover:bg-canvas-alt',
                )
              }
            >
              <Icon size={16} />
              {page.label}
            </NavLink>
          )
        })}
      </nav>

      {/* Only for a signed-in user: the notification feed is per account, and
          the bell has nothing to count without one. Placed beside the theme
          toggle rather than in the user block so it stays reachable at the
          same spot whoever is logged in. */}
      {user && <NotificationBell />}

      <button
        type="button"
        onClick={toggle}
        title={dark ? 'Switch to light mode' : 'Switch to dark mode'}
        className="shrink-0 rounded-lg p-2 text-muted hover:bg-canvas-alt hover:text-ink"
      >
        {dark ? <Moon size={17} /> : <Sun size={17} />}
      </button>

      {user && (
        <div className="flex shrink-0 items-center gap-2 border-l border-line pl-4">
          <div className="text-right leading-tight">
            <p className="max-w-[10rem] truncate text-sm font-semibold text-ink">{user.name}</p>
            <p className="truncate text-xs text-muted">{user.isAdmin ? 'Admin' : 'Member'}</p>
          </div>
          <button
            type="button"
            onClick={() => logout()}
            title="Log out"
            className="shrink-0 rounded-lg p-2 text-muted hover:bg-canvas-alt hover:text-risk"
          >
            <LogOut size={16} />
          </button>
        </div>
      )}
    </header>
  )
}
