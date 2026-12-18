import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUp, PanelLeft, SlidersHorizontal, Sparkles, Trash2 } from 'lucide-react'
import {
  ConversationDrawer,
  ConversationSidebar,
} from '@/components/assistant/ConversationSidebar'
import { useChat } from '@/lib/chatbot/ChatProvider'
import { useChatHealth } from '@/lib/chatbot/useHealth'
import { AssistantResult } from '@/components/assistant/AssistantResult'
import logo from '@/assets/irs.svg'
import logoDark from '@/assets/irs.svg'
import { cn } from '@/lib/utils'
import { useTheme } from '@/theme/ThemeContext'

const BOT_NAME = 'IRS'

const SUGGESTED_QUERIES = [
  'Which purchase orders are delayed?',
  'Which supplier has the most delays?',
  'Which items are below reorder level?',
  'Show imports pending clearance',
]

function BotAvatar({ size = 44 }: { size?: number }) {
  const { dark } = useTheme()
  return (
    <img
      src={dark ? logoDark : logo}
      alt={BOT_NAME}
      width={size}
      height={size}
      className="shrink-0 object-contain"
      style={{ width: size, height: size }}
    />
  )
}

function TypingDots() {
  return (
    <div className="flex items-center gap-1 py-1">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="h-2 w-2 animate-bounce rounded-full bg-muted"
          style={{ animationDelay: `${i * 150}ms`, animationDuration: '900ms' }}
        />
      ))}
    </div>
  )
}

function AssistantChat({ onOpenDrawer }: { onOpenDrawer: () => void }) {
  const { messages, isSending, status, error, send, clearConversation } = useChat()
  const { status: connection } = useChatHealth()
  const [input, setInput] = useState('')
  const empty = messages.length === 0
  const bottomRef = useRef<HTMLDivElement>(null)

  const inputBarRef = useRef<HTMLDivElement>(null)
  const [inputBarHeight, setInputBarHeight] = useState(0)

  useEffect(() => {
    const el = inputBarRef.current
    if (!el) return
    const observer = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (entry) setInputBarHeight(entry.contentRect.height)
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [empty])

  const prevMessagesLengthRef = useRef(messages.length)
  const prevIsSendingRef = useRef(isSending)

  useEffect(() => {
    const messageAdded = messages.length !== prevMessagesLengthRef.current
    const sendingStarted = isSending !== prevIsSendingRef.current

    if (messageAdded || sendingStarted) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
    }

    prevMessagesLengthRef.current = messages.length
    prevIsSendingRef.current = isSending
  }, [messages, isSending, status])

  function handleSend(question: string) {
    setInput('')
    void send(question)
  }

  const inputBar = (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        if (input.trim()) handleSend(input)
      }}
      className="flex w-full items-center gap-2 rounded-2xl border border-line bg-surface p-2 shadow-sm focus-within:border-brand focus-within:ring-2 focus-within:ring-brand/20"
    >
      <Sparkles size={18} className="ml-2 shrink-0 text-brand-light" />
      <input
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={(e) => {
          if (e.key !== 'Enter' || e.nativeEvent.isComposing) return
          e.preventDefault()
          if (input.trim() && !isSending) handleSend(input)
        }}
        placeholder={`Message ${BOT_NAME}…`}
        autoFocus
        className="flex-1 bg-transparent px-1 text-sm text-ink outline-none placeholder:text-muted"
      />
      <button
        type="submit"
        disabled={!input.trim() || isSending}
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand text-on-brand transition-transform hover:scale-105 disabled:cursor-not-allowed disabled:opacity-40"
      >
        <ArrowUp size={18} />
      </button>
    </form>
  )

  if (empty) {
    return (
      <div className="relative flex min-h-full flex-col items-center justify-center px-4">
        {/* Below lg the rail is hidden, so this is the only way to reach past
            conversations from the landing screen. */}
        <button
          type="button"
          onClick={onOpenDrawer}
          aria-label="Your chats"
          className="absolute left-0 top-0 rounded-lg border border-line p-2 text-muted transition-colors hover:bg-canvas-alt hover:text-ink lg:hidden"
        >
          <PanelLeft size={16} />
        </button>

        <div className="animate-fade-in-up w-full max-w-xl text-center">
          {/* No drop shadow on the wrapper: with a transparent mark it renders
              as a rectangular glow behind empty space. */}
          <div className="mx-auto mb-3 w-fit">
            <BotAvatar size={210} />
          </div>
          <h1 className="font-display text-3xl font-extrabold tracking-tight text-navy">{BOT_NAME}</h1>
          <p className="mt-2 text-sm text-muted">Purchases, inventory, imports, or logistics — in plain language.</p>
          <Link
            to="/assistant/preferences"
            className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-muted hover:text-ink"
          >
            <SlidersHorizontal size={12} /> My assistant preferences
          </Link>

          <div className="mt-6">{inputBar}</div>

          <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {SUGGESTED_QUERIES.map((s) => (
              <button
                key={s}
                onClick={() => handleSend(s)}
                className="rounded-xl border border-line bg-surface px-4 py-3 text-left text-sm text-ink shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-brand-light hover:shadow-md"
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex min-h-full flex-col">
      {/* Header — only shown once a conversation is underway. */}
      <div className="flex items-center justify-between pb-4">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onOpenDrawer}
            aria-label="Your chats"
            className="rounded-lg border border-line p-2 text-muted transition-colors hover:bg-canvas-alt hover:text-ink lg:hidden"
          >
            <PanelLeft size={16} />
          </button>
          <BotAvatar size={92} />
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-display text-xl font-bold text-navy">{BOT_NAME}</h1>
              {connection === 'online' ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-healthy-bg px-2 py-0.5 text-xs font-semibold text-healthy">
                  <span className="h-1.5 w-1.5 rounded-full bg-healthy" /> Online
                </span>
              ) : connection === 'offline' ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-risk-bg px-2 py-0.5 text-xs font-semibold text-risk">
                  <span className="h-1.5 w-1.5 rounded-full bg-risk" /> Offline
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full bg-watch-bg px-2 py-0.5 text-xs font-semibold text-watch">
                  <span className="h-1.5 w-1.5 rounded-full bg-watch" /> Connecting…
                </span>
              )}
            </div>
            <p className="text-xs text-muted">Purchases, inventory, imports and logistics — live from the database</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/assistant/preferences"
            className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-xs font-medium text-muted transition-colors hover:bg-canvas-alt hover:text-ink"
          >
            <SlidersHorizontal size={13} /> My assistant preferences
          </Link>
          <button
            onClick={clearConversation}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-xs font-medium text-muted transition-colors hover:bg-canvas-alt hover:text-risk"
          >
            <Trash2 size={13} /> Clear
          </button>
        </div>
      </div>

      {/* Conversation — flex-1 so it (not the input bar) absorbs the space
          between header and input when there are few messages, pushing the
          input to the bottom of the screen. No overflow/scroll of its own:
          this page scrolls in the app's one shared scroll region, same as
          every other page. */}
      <div className="flex flex-1 flex-col gap-5 pb-4">
        {messages.map((m) => {
          const isUser = m.role === 'user'
          if (!isUser && m.streaming && !m.content) return null
          return (
            <div key={m.id} className={cn('animate-fade-in-up flex gap-3', isUser ? 'justify-end' : 'justify-start')}>
              {!isUser && <BotAvatar />}
              <div
                className={cn(
                  'max-w-[85%] rounded-2xl px-4 py-3',
                  isUser ? 'bg-brand text-on-brand' : m.failed ? 'border border-risk/40 bg-risk-bg' : 'border border-line bg-surface',
                )}
              >
                {isUser ? (
                  <p className="text-sm leading-relaxed">{m.content}</p>
                ) : m.failed ? (
                  <span className="text-sm text-risk">That message could not be answered. Please try again.</span>
                ) : (
                  <AssistantResult message={m} onOptionClick={handleSend} disabled={isSending} />
                )}
              </div>
            </div>
          )
        })}
        {isSending && !messages[messages.length - 1]?.content && (
          <div className="animate-fade-in flex gap-3">
            <BotAvatar />
            <div className="rounded-2xl border border-line bg-surface px-4 py-3">
              {status ? <p className="text-xs text-muted">{status}</p> : <TypingDots />}
            </div>
          </div>
        )}
        {/* Scrolled into view on every new message. scroll-margin-bottom
            (inputBarHeight, measured above) stops this short of the sticky
            bar below instead of flush against it — see the ResizeObserver
            effect for why that height can't be a guessed constant. */}
        <div ref={bottomRef} style={{ scrollMarginBottom: inputBarHeight }} />
      </div>

      {/* Sticky, not fixed: pins to the bottom of the app's one shared scroll
          region as it scrolls (see AppLayout's min-h-full), rather than to
          the browser viewport — a `fixed` bar would sit on top of that
          region regardless of scroll position and ignore its own padding.
          The error message lives INSIDE this same div (not a sibling wrapped
          around it) deliberately: giving the sticky element its own new
          parent div, just to measure the two together, leaves that parent
          barely taller than the sticky child itself — sticky positioning
          needs room to move within its containing block, and a parent that
          short gives it none, so the bar stops sticking and just scrolls
          away with the rest of the page. Keeping this div as the sticky
          element AND the thing inputBarRef measures avoids that
          entirely: no new containing block is introduced. */}
      <div ref={inputBarRef} className="sticky bottom-0 z-50  px-8 pb-4 pt-3">
        {error && <p className="mb-2 text-xs text-risk">{error}</p>}
        {inputBar}
      </div>
    </div>
  )
}

export function Assistant() {
  const [drawerOpen, setDrawerOpen] = useState(false)

  return (
    <div className="flex min-h-full gap-3">
      <ConversationSidebar />

      {/* min-w-0 so a wide table inside a message cannot push the rail off
          screen - a flex child defaults to min-width:auto and refuses to
          shrink below its content. */}
      <div className="min-w-0 flex-1">
        <AssistantChat onOpenDrawer={() => setDrawerOpen(true)} />
      </div>

      <ConversationDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} />
    </div>
  )
}
