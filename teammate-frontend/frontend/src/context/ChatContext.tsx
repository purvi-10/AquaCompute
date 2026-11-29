import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react'
import { useAuth } from './AuthContext'
import { apiUrl } from '../config/api'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
  typing?: boolean
  routing?: {
    tier: string
    model_name: string
    model_id?: string
    reason: string
    estimated_tokens?: number
  }
  footprint?: {
    water_l: number
    carbon_g: number
    energy_kwh: number
    direct_water_l?: number
    indirect_water_l?: number
  }
}

export interface ChatThread {
  id: string
  title: string
  created_at: string
  updated_at: string
  message_count?: number
}

export interface AgentAssignment {
  tier: string
  agentName: string
  modelName: string
  reason: string
  stage: number
}

export const TIER_AGENT_LABELS: Record<string, string> = {
  small: 'Hydro-Speed Agent (Groq OSS 20B)',
  medium: 'Green-Balanced Agent (Qwen 27B)',
  large: 'Deep-Sustain Agent (Groq OSS 120B)',
}

export const createWelcomeMessage = (): Message => ({
  id: '0',
  role: 'assistant',
  content: `Welcome to **AquaCompute AI Assistant**.`,
  timestamp: new Date(),
})

interface ChatContextType {
  messages: Message[]
  activeThreadId: string | null
  threads: ChatThread[]
  inputDraft: string
  selectedModel: string
  agentAssignment: AgentAssignment | null
  sessionWater: number
  isTyping: boolean
  loadingThread: boolean
  threadError: string | null
  setInputDraft: (text: string) => void
  setSelectedModel: (model: string) => void
  fetchThreads: () => Promise<void>
  selectThread: (threadId: string) => Promise<boolean>
  newChat: () => void
  deleteThread: (threadId: string) => Promise<boolean>
  sendMessage: (prompt: string, region?: string) => Promise<void>
}

const ChatContext = createContext<ChatContextType | undefined>(undefined)

export const ChatProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, token } = useAuth()
  const [messages, setMessages] = useState<Message[]>([createWelcomeMessage()])
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null)
  const [threads, setThreads] = useState<ChatThread[]>([])
  const [inputDraft, setInputDraft] = useState<string>('')
  const [selectedModel, setSelectedModel] = useState<string>('Aqua-1')
  const [agentAssignment, setAgentAssignment] = useState<AgentAssignment | null>(null)
  const [sessionWater, setSessionWater] = useState<number>(1.15)
  const [isTyping, setIsTyping] = useState<boolean>(false)
  const [loadingThread, setLoadingThread] = useState<boolean>(false)
  const [threadError, setThreadError] = useState<string | null>(null)

  const activeRequestSeq = useRef<number>(0)
  const previousUserIdRef = useRef<number | null>(null)

  const getStorageKey = useCallback((uid: number) => `aquacompute_chat_thread_${uid}`, [])

  /* ── Fetch Sidebar Threads ── */
  const fetchThreads = useCallback(async () => {
    if (!token) {
      setThreads([])
      return
    }
    try {
      const res = await fetch(apiUrl('/api/chat/threads'), {
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
      })
      if (res.ok) {
        const data = await res.json()
        setThreads(data.threads || [])
      }
    } catch {
      // Network or offline
    }
  }, [token])

  /* ── Select & Load Conversation ── */
  const selectThread = useCallback(async (threadId: string): Promise<boolean> => {
    if (!threadId) return false
    if (threadId === activeThreadId && messages.length > 1) {
      return true
    }

    const currentSeq = ++activeRequestSeq.current
    setActiveThreadId(threadId)
    setLoadingThread(true)
    setThreadError(null)

    if (user?.id) {
      try {
        sessionStorage.setItem(getStorageKey(user.id), threadId)
      } catch {
        // storage disabled
      }
    }

    try {
      const res = await fetch(apiUrl(`/api/chat/threads/${threadId}`), {
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
      })

      if (activeRequestSeq.current !== currentSeq) {
        // A newer request was initiated while this one was in flight; discard stale result
        return false
      }

      if (!res.ok) {
        throw new Error(`Failed to load thread (HTTP ${res.status})`)
      }

      const data = await res.json()
      if (activeRequestSeq.current !== currentSeq) return false

      if (data.messages && Array.isArray(data.messages) && data.messages.length > 0) {
        const loaded: Message[] = data.messages.map((m: any) => ({
          id: m.id.toString(),
          role: m.role as 'user' | 'assistant',
          content: m.content,
          timestamp: new Date(m.created_at),
          routing: m.routing,
          footprint: m.footprint,
        }))
        setMessages(loaded)
      } else {
        setMessages([createWelcomeMessage()])
      }
      return true
    } catch (err) {
      if (activeRequestSeq.current === currentSeq) {
        console.error('Error fetching thread details:', err)
        setThreadError('Could not load conversation history. Please try again.')
      }
      return false
    } finally {
      if (activeRequestSeq.current === currentSeq) {
        setLoadingThread(false)
      }
    }
  }, [activeThreadId, messages.length, token, user?.id, getStorageKey])

  /* ── Start New Chat ── */
  const newChat = useCallback(() => {
    setActiveThreadId(null)
    setMessages([createWelcomeMessage()])
    setInputDraft('')
    setAgentAssignment(null)
    setThreadError(null)
    if (user?.id) {
      try {
        sessionStorage.removeItem(getStorageKey(user.id))
      } catch {
        // storage disabled
      }
    }
  }, [user?.id, getStorageKey])

  /* ── Delete Conversation ── */
  const deleteThread = useCallback(async (threadId: string): Promise<boolean> => {
    try {
      const res = await fetch(apiUrl(`/api/chat/threads/${threadId}`), {
        method: 'DELETE',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
      })
      if (res.ok) {
        setThreads(prev => prev.filter(t => t.id !== threadId))
        if (activeThreadId === threadId) {
          newChat()
        }
        return true
      }
    } catch (err) {
      console.error('Failed to delete thread:', err)
    }
    return false
  }, [token, activeThreadId, newChat])

  /* ── Send Message ── */
  const sendMessage = useCallback(async (promptText: string, region: string = 'IN') => {
    const text = promptText.trim()
    if (!text || isTyping) return

    const userMsg: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: text,
      timestamp: new Date(),
    }

    setMessages(prev => (prev.length === 1 && prev[0].id === '0' ? [userMsg] : [...prev, userMsg]))
    setInputDraft('')
    setIsTyping(true)
    setThreadError(null)

    // Agent animation stages
    setAgentAssignment({
      tier: 'medium',
      agentName: 'Analyzing Infra Constraints...',
      modelName: 'Routing query...',
      stage: 0,
      reason: 'Evaluating model efficiency & grid intensity',
    })

    const t1 = setTimeout(() => {
      setAgentAssignment(prev => (prev ? { ...prev, stage: 1 } : null))
    }, 650)
    const t2 = setTimeout(() => {
      setAgentAssignment(prev => (prev ? { ...prev, stage: 2 } : null))
    }, 1350)
    const minDelay = new Promise<void>(resolve => setTimeout(resolve, 1800))

    try {
      const fetchPromise = fetch(apiUrl('/chat'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          prompt: text,
          region,
          conversation_id: activeThreadId,
        }),
      }).then(async res => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json()
      })

      fetchPromise
        .then(data => {
          if (data?.routing) {
            setAgentAssignment(prev =>
              prev
                ? {
                    ...prev,
                    tier: data.routing.tier,
                    agentName: TIER_AGENT_LABELS[data.routing.tier] || prev.agentName,
                    modelName: data.routing.model_name || prev.modelName,
                    reason: data.routing.reason || prev.reason,
                  }
                : null
            )
          }
        })
        .catch(() => {})

      const [data] = await Promise.all([fetchPromise, minDelay])

      if (data?.conversation_id) {
        setActiveThreadId(data.conversation_id)
        if (user?.id) {
          try {
            sessionStorage.setItem(getStorageKey(user.id), data.conversation_id)
          } catch {
            // storage disabled
          }
        }
        fetchThreads()
      }

      window.dispatchEvent(new CustomEvent('aquacompute:usage_updated'))

      const botMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: data.reply || 'No response returned from model router.',
        timestamp: new Date(),
        routing: data.routing,
        footprint: data.footprint,
      }

      setMessages(prev => [...prev, botMsg])

      if (data?.footprint?.direct_water_l) {
        setSessionWater(prev => +(prev + data.footprint.direct_water_l).toFixed(3))
      }
    } catch (err) {
      console.error('Chat generation failed:', err)
      const errorMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: '⚠️ Failed to connect to AquaCompute model router. Please verify backend service and retry.',
        timestamp: new Date(),
      }
      setMessages(prev => [...prev, errorMsg])
    } finally {
      clearTimeout(t1)
      clearTimeout(t2)
      setIsTyping(false)
      setTimeout(() => setAgentAssignment(null), 1200)
    }
  }, [isTyping, token, activeThreadId, user?.id, getStorageKey, fetchThreads])

  /* ── User Authentication Lifecycle & Session Recovery ── */
  useEffect(() => {
    const currentUserId = user?.id || null
    if (previousUserIdRef.current !== currentUserId) {
      previousUserIdRef.current = currentUserId

      if (!currentUserId) {
        // User logged out: clear state
        setMessages([createWelcomeMessage()])
        setActiveThreadId(null)
        setThreads([])
        setInputDraft('')
        setAgentAssignment(null)
        setThreadError(null)
      } else {
        // User logged in: load threads and check for persisted active thread
        fetchThreads()
        try {
          const storedThreadId = sessionStorage.getItem(getStorageKey(currentUserId))
          if (storedThreadId) {
            selectThread(storedThreadId)
          }
        } catch {
          // ignore
        }
      }
    }
  }, [user?.id, fetchThreads, selectThread, getStorageKey])

  return (
    <ChatContext.Provider
      value={{
        messages,
        activeThreadId,
        threads,
        inputDraft,
        selectedModel,
        agentAssignment,
        sessionWater,
        isTyping,
        loadingThread,
        threadError,
        setInputDraft,
        setSelectedModel,
        fetchThreads,
        selectThread,
        newChat,
        deleteThread,
        sendMessage,
      }}
    >
      {children}
    </ChatContext.Provider>
  )
}

export const useChat = () => {
  const context = useContext(ChatContext)
  if (!context) {
    throw new Error('useChat must be used within a ChatProvider')
  }
  return context
}
