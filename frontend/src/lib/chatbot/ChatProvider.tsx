import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { useAuth } from '@/features/auth/AuthContext'
import {
  deleteConversation,
  fetchConversationById,
  fetchConversations,
  saveConversation,
} from './api'
import type { ConversationSummary } from './types'
import { useChatState } from './useChat'

type ChatValue = ReturnType<typeof useChatState> & {

  clearConversation: () => void

  conversations: ConversationSummary[]
  conversationsError: boolean
  conversationsLoading: boolean
  refreshConversations: () => Promise<void>

  openConversation: (threadId: string) => Promise<boolean>

  startNewChat: () => void
  removeConversation: (threadId: string) => Promise<void>

  sidebarCollapsed: boolean
  toggleSidebar: () => void
}

const ChatContext = createContext<ChatValue | null>(null)

export function ChatProvider({ children }: { children: ReactNode }) {
  const chat = useChatState()
  const { user } = useAuth()
  const lastUserRef = useRef<string | null | undefined>(undefined)

  const chatRef = useRef(chat)
  chatRef.current = chat

  const lastSavedRef = useRef('')

  useEffect(() => {
    const id = user?.username ?? null
    if (lastUserRef.current === undefined) {
      lastUserRef.current = id
      return
    }
    if (lastUserRef.current !== id) {
      lastUserRef.current = id
      chatRef.current.resetConversation()
    }
  }, [user?.username])

  const startedFreshRef = useRef(false)
  useEffect(() => {
    if (startedFreshRef.current) return
    startedFreshRef.current = true
    chatRef.current.resetConversation()
  }, [])

  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const toggleSidebar = useCallback(() => setSidebarCollapsed((v) => !v), [])

  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [conversationsError, setConversationsError] = useState(false)
  const [conversationsLoading, setConversationsLoading] = useState(false)

  const refreshConversations = useCallback(async () => {
    if (!user) {
      setConversations([])
      return
    }
    setConversationsLoading(true)
    try {
      const res = await fetchConversations()
      setConversations(res.conversations ?? [])
      setConversationsError(false)
    } catch {
      setConversationsError(true)
    } finally {
      setConversationsLoading(false)
    }
  }, [user?.username])

  useEffect(() => {
    if (!user) {
      setConversations([])
      setConversationsError(false)
      return
    }
    void refreshConversations()
  }, [user?.username, refreshConversations])

  const openConversation = useCallback(async (threadId: string) => {
    try {
      const found = await fetchConversationById(threadId)
      chatRef.current.restoreConversation(found.thread_id, found.messages ?? [])
      lastSavedRef.current = ''
      return true
    } catch {
      return false
    }
  }, [])

  const startNewChat = useCallback(() => {
    chatRef.current.resetConversation()
    lastSavedRef.current = ''
  }, [])

  const removeConversation = useCallback(
    async (threadId: string) => {
      setConversations((current) => current.filter((c) => c.thread_id !== threadId))
      if (chatRef.current.threadId === threadId) {
        chatRef.current.resetConversation()
        lastSavedRef.current = ''
      }
      try {
        await deleteConversation(threadId)
      } catch {
        void refreshConversations()
      }
    },
    [refreshConversations],
  )

  useEffect(() => {
    if (!user || !chat.threadId || !chat.messages.length) return
    if (chat.isSending) return  // still streaming - wait for the final text

    const ratings = chat.messages
      .map((m) => (m.meta?.feedback ? `${m.meta.feedback.rating}${m.meta.feedback.note ?? ''}` : ''))
      .join('|')
    const signature = `${chat.threadId}:${chat.messages.length}:${
      chat.messages[chat.messages.length - 1]?.content?.length ?? 0
    }:${ratings}`
    if (lastSavedRef.current === signature) return
    lastSavedRef.current = signature

    const isFirstTurnOfThread = !conversations.some((c) => c.thread_id === chat.threadId)

    saveConversation(chat.threadId, chat.messages)
      .catch(() => {
      })
      .finally(() => {
        if (isFirstTurnOfThread) void refreshConversations()
      })
  }, [user, chat.threadId, chat.messages, chat.isSending, conversations, refreshConversations])

  const clearConversation = useCallback(() => {
    const id = chatRef.current.threadId
    chatRef.current.resetConversation()
    lastSavedRef.current = ''
    if (id) deleteConversation(id).catch(() => {})
  }, [user?.username])

  const value = useMemo(
    () => ({
      ...chat,
      clearConversation,
      conversations,
      conversationsError,
      conversationsLoading,
      refreshConversations,
      openConversation,
      startNewChat,
      removeConversation,
      sidebarCollapsed,
      toggleSidebar,
    }),
    [
      chat, clearConversation, conversations, conversationsError,
      conversationsLoading, refreshConversations, openConversation,
      startNewChat, removeConversation, sidebarCollapsed, toggleSidebar,
    ],
  )

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>
}

export function useChat(): ChatValue {
  const ctx = useContext(ChatContext)
  if (!ctx) {
    throw new Error('useChat must be used inside <ChatProvider>')
  }
  return ctx
}
