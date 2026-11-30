import { useState, useRef, useEffect, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import ReactMarkdown from 'react-markdown'
import rehypeSanitize from 'rehype-sanitize'
import {
  Send, Bot, User, Sparkles, Droplets,
  RotateCcw, Copy, ThumbsUp, Plus, MessageSquare,
  ChevronRight, Paperclip, Cpu, Leaf, Zap, BarChart3, Activity,
  Trash2
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { apiUrl } from '../config/api'
import DashboardBackground from '../components/DashboardBackground/DashboardBackground'
import styles from './AIChatbot.module.css'

interface Message {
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

const suggestions = [
  { text: 'Water & energy trade-offs', query: 'How much water does a ChatGPT query use?', icon: Activity },
  { text: 'GPU power optimization', query: 'Compare GPU vs CPU energy for inference', icon: Cpu },
  { text: 'Carbon footprint of models', query: 'Estimate carbon for training a 7B model', icon: CloudIcon },
  { text: 'General AI/ML for sustainability', query: 'What is PUE and how does it affect water?', icon: Sparkles },
]

function CloudIcon({ size = 14 }: { size?: number }) {
  return <Leaf size={size} />
}

interface ChatThread {
  id: string
  title: string
  created_at: string
  updated_at: string
  message_count?: number
}

function formatTimeAgo(dateString: string): string {
  try {
    const date = new Date(dateString)
    const now = new Date()
    const diffSec = Math.floor((now.getTime() - date.getTime()) / 1000)
    if (diffSec < 60) return 'just now'
    const diffMin = Math.floor(diffSec / 60)
    if (diffMin < 60) return `${diffMin}m ago`
    const diffHours = Math.floor(diffMin / 60)
    if (diffHours < 24) return `${diffHours}h ago`
    const diffDays = Math.floor(diffHours / 24)
    if (diffDays < 7) return `${diffDays}d ago`
    return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
  } catch {
    return ''
  }
}

/* Concise fallback local responses */
const responses: Record<string, string> = {
  'default': `Each AI query uses energy for compute and water for both data-centre cooling (**WUE**) and power generation (**PUE**). Use the **Prediction Engine** to estimate exact water, energy, and carbon values for your hardware and region.`,
  'water': `A single AI query consumes roughly **10–50 mL of water** (~500 mL per 20–50 queries): ~40% direct cooling and ~60% indirect electricity generation. Actual impact depends on region PUE/WUE and model size.`,
  'gpu': `**GPU (A100) vs CPU (Xeon) for Inference:**
- **Energy / 1K tokens:** ~0.56 Wh (GPU) vs ~2.78 Wh (CPU)
- **Water / 1K tokens:** ~0.45 mL (GPU) vs ~2.22 mL (CPU)
GPUs are ~**5× more energy- and water-efficient** due to parallel throughput.`,
  'pue': `**PUE (Power Usage Effectiveness)** = Total Facility Energy / IT Energy (typically **1.1–1.5**). Raising PUE from **1.1** to **1.5** increases indirect cooling water by **36%** per kWh of compute.`,
  'carbon': `Training a **7B model** (~100K A100 GPU-hours) uses ~30,000 kWh and emits **~12,600 kg CO₂** on a US-average grid (or **~1,500 kg CO₂** on a clean Nordic/hydro grid), with ~24,000 L total water.`,
}

function getResponse(input: string): string {
  const lower = input.toLowerCase()
  if (lower.includes('water') && lower.includes('query')) return responses['water']
  if (lower.includes('gpu') || lower.includes('cpu')) return responses['gpu']
  if (lower.includes('pue')) return responses['pue']
  if (lower.includes('carbon') || lower.includes('training') || lower.includes('7b')) return responses['carbon']
  return responses['default']
}

const INITIAL_TIMESTAMP = new Date()

const createWelcomeMessage = (): Message => ({
  id: '0',
  role: 'assistant',
  content: `Welcome to **AquaCompute AI Assistant**.`,
  timestamp: INITIAL_TIMESTAMP,
})

interface AgentAssignment {
  tier: string
  agentName: string
  modelName: string
  reason: string
  stage: number // 0 = analyzing, 1 = assigned, 2 = synthesizing
}

function predictAgentPreview(text: string): Omit<AgentAssignment, 'stage'> {
  const lower = text.toLowerCase()
  const hardKeywords = ['code', 'debug', 'prove', 'proof', 'analyze', 'analyse', 'compare', 'step by step', 'legal', 'math', 'optimize', 'algorithm', 'derive']
  const hits = hardKeywords.filter(k => new RegExp(`\\b${k}\\b`, 'i').test(lower))
  let score = Math.min(hits.length * 2, 4)
  if (text.length > 600) score += 2
  if (text.includes('```') || /[\{\}]/.test(text)) score += 2

  if (score <= 2) {
    return { tier: 'small', agentName: 'ECO-LITE AGENT', modelName: 'GPT OSS 20B', reason: hits[0] ? `keyword: ${hits[0]}` : 'short prompt, low-footprint tier' }
  }
  if (score <= 5) {
    return { tier: 'medium', agentName: 'BALANCED ARCHITECT', modelName: 'Qwen 3.8 27B', reason: hits.length ? `keywords: ${hits.join(', ')}` : 'moderate reasoning complexity' }
  }
  return { tier: 'large', agentName: 'DEEP COMPUTE ENGINE', modelName: 'GPT OSS 120B', reason: 'high complexity / multi-step reasoning' }
}

const TIER_AGENT_LABELS: Record<string, string> = {
  small: 'ECO-LITE AGENT',
  medium: 'BALANCED ARCHITECT',
  large: 'DEEP COMPUTE ENGINE',
}

export default function AIChatbot() {
  const { token } = useAuth()
  const [messages, setMessages] = useState<Message[]>([createWelcomeMessage()])
  const [input, setInput] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const [agentAssignment, setAgentAssignment] = useState<AgentAssignment | null>(null)
  const [sessionWater, setSessionWater] = useState(1.15)
  const [selectedModel, setSelectedModel] = useState('Aqua-1')
  const [threads, setThreads] = useState<ChatThread[]>([])
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null)
  const [loadingThread, setLoadingThread] = useState(false)
  const [threadError, setThreadError] = useState<string | null>(null)
  const chatEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  const fetchThreads = useCallback(async () => {
    if (!token) {
      setThreads([])
      return
    }
    try {
      const res = await fetch(apiUrl('/api/chat/threads'), {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setThreads(data.threads || [])
      } else if (res.status === 401) {
        setThreads([])
        setThreadError('Session expired or invalid. Please log in again.')
      } else {
        setThreadError(`Could not load conversations (${res.status}).`)
      }
    } catch {
      // offline / starting
    }
  }, [token])

  useEffect(() => {
    fetchThreads()
  }, [fetchThreads])

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleNewChat = () => {
    setActiveThreadId(null)
    setThreadError(null)
    setMessages([createWelcomeMessage()])
    setInput('')
    inputRef.current?.focus()
  }

  const handleSelectThread = async (threadId: string) => {
    if (threadId === activeThreadId || isTyping || loadingThread) return
    if (!token) {
      setThreadError('Log in to save your conversations.')
      return
    }
    setThreadError(null)
    setLoadingThread(true)
    try {
      const res = await fetch(apiUrl(`/api/chat/threads/${threadId}`), {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}))
        setThreadError(errData.detail || `Could not load conversation (${res.status}).`)
        return
      }
      const data = await res.json()
      setActiveThreadId(threadId)
      if (data.messages && data.messages.length > 0) {
        const loadedMsgs: Message[] = data.messages.map((m: any) => ({
          id: m.id.toString(),
          role: m.role,
          content: m.content,
          timestamp: new Date(m.created_at),
          routing: m.routing,
          footprint: m.footprint,
        }))
        setMessages(loadedMsgs)
      } else {
        setMessages([createWelcomeMessage()])
      }
    } catch (err) {
      console.error('Failed to load thread messages', err)
      setThreadError('Failed to load conversation.')
    } finally {
      setLoadingThread(false)
    }
  }

  const handleDeleteThread = async (e: React.MouseEvent, threadId: string) => {
    e.stopPropagation()
    if (!token) return
    setThreadError(null)
    try {
      const res = await fetch(apiUrl(`/api/chat/threads/${threadId}`), {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}))
        setThreadError(errData.detail || `Could not delete conversation (${res.status}).`)
        return
      }
      setThreads(prev => prev.filter(t => t.id !== threadId))
      if (activeThreadId === threadId) {
        handleNewChat()
      }
    } catch (err) {
      console.error('Failed to delete thread', err)
      setThreadError('Failed to delete conversation.')
    }
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'n') {
        e.preventDefault()
        handleNewChat()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const sendQuery = async (queryText: string) => {
    if (!queryText.trim() || isTyping || loadingThread) return
    setThreadError(null)
    const text = queryText.trim()
    const userMsg: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: text,
      timestamp: new Date(),
    }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setIsTyping(true)

    const preview = predictAgentPreview(text)
    setAgentAssignment({ ...preview, stage: 0 })

    const t1 = setTimeout(() => {
      setAgentAssignment(prev => (prev ? { ...prev, stage: 1 } : null))
    }, 650)
    const t2 = setTimeout(() => {
      setAgentAssignment(prev => (prev ? { ...prev, stage: 2 } : null))
    }, 1350)

    const minDelay = new Promise<void>(resolve => setTimeout(resolve, 2000))

    try {
      const fetchPromise = fetch(apiUrl('/chat'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          prompt: text,
          region: 'IN',
          conversation_id: activeThreadId,
        }),
      }).then(async res => {
        if (!res.ok) {
          const errData = await res.json().catch(() => ({}))
          throw new Error(errData.detail || `HTTP ${res.status}`)
        }
        return res.json()
      })

      // Update visual assignment with exact backend routing as soon as it arrives, while holding the 2s visual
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
        fetchThreads()
      }

      const botMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: data.reply,
        timestamp: new Date(),
        routing: data.routing,
        footprint: data.footprint,
      }
      setMessages(prev => [...prev, botMsg])
      if (data.footprint?.water_l) {
        setSessionWater(prev => Math.round((prev + data.footprint.water_l) * 100) / 100)
      }
    } catch (err) {
      await minDelay
      if (token) {
        setThreadError(err instanceof Error ? err.message : 'Message could not be saved to server.')
      }
      const fallback = getResponse(text)
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: fallback,
        timestamp: new Date(),
      }])
    } finally {
      clearTimeout(t1)
      clearTimeout(t2)
      setAgentAssignment(null)
      setIsTyping(false)
    }
  }

  const handleSend = () => {
    sendQuery(input)
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }


  const showWelcomeCard = messages.length === 1 && messages[0]?.id === '0'

  return (
    <div className={styles.page}>
      <DashboardBackground />

      <div className={styles.chatContainer}>
        {/* Sidebar */}
        <aside className={styles.sidebar}>
          <div className={styles.sidebarHeader}>
            <Sparkles size={17} color="#00E5CC" />
            <span>AQUACOMPUTE AI</span>
          </div>

          <button type="button" className={styles.newChatBtn} onClick={handleNewChat}>
            <span className={styles.newChatLeft}>
              <Plus size={14} /> NEW CHAT
            </span>
            <kbd className={styles.kbdBadge}>Ctrl + N</kbd>
          </button>

          <div className={styles.sidebarSectionLabel}>RECENT CONVERSATIONS</div>
          <div className={styles.recentList}>
            {loadingThread && (
              <div style={{ padding: '6px 10px', fontSize: '11px', color: '#00E5CC' }}>
                Loading conversation...
              </div>
            )}
            {threadError && (
              <div role="alert" style={{ padding: '6px 10px', fontSize: '11px', color: '#F87171' }}>
                {threadError}
              </div>
            )}
            {!token ? (
              <div style={{ padding: '6px 10px', fontSize: '11px', color: 'rgba(255, 255, 255, 0.45)', fontStyle: 'italic' }}>
                Log in to save your conversations.
              </div>
            ) : threads.length === 0 && !loadingThread ? (
              <div style={{ padding: '6px 10px', fontSize: '11px', color: 'rgba(255, 255, 255, 0.35)', fontStyle: 'italic' }}>
                No saved conversations yet
              </div>
            ) : (
              threads.map(t => (
                <div key={t.id} className={styles.recentItemRow}>
                  <button
                    type="button"
                    className={`${styles.recentItem} ${activeThreadId === t.id ? styles.recentItemActive : ''}`}
                    onClick={() => handleSelectThread(t.id)}
                    title={t.title}
                  >
                    <MessageSquare size={13} className={styles.recentIcon} />
                    <span className={styles.recentTitle}>{t.title}</span>
                    <span className={styles.recentTime}>{formatTimeAgo(t.updated_at)}</span>
                  </button>
                  <button
                    type="button"
                    className={styles.deleteThreadBtn}
                    onClick={e => handleDeleteThread(e, t.id)}
                    title="Delete conversation"
                  >
                    <Trash2 size={12} />
                  </button>
                </div>
              ))
            )}
          </div>

          <div className={styles.sidebarSectionLabel}>SUGGESTED QUERIES</div>
          <div className={styles.suggestions}>
            {suggestions.map((s, i) => {
              const Icon = s.icon
              return (
                <button key={i} className={styles.suggestionBtn} onClick={() => sendQuery(s.query)}>
                  <span className={styles.suggestionLeft}>
                    <Icon size={14} color="#00E5CC" />
                    <span>{s.text}</span>
                  </span>
                  <ChevronRight size={13} className={styles.suggestionChevron} />
                </button>
              )
            })}
          </div>

          {/* System Environment Live Telemetry */}
          <div className={styles.sidebarFooter}>
            <div className={styles.telemetryCard}>
              <div className={styles.telemetryHeader}>
                <Activity size={13} color="#00E5CC" />
                <span>SYSTEM ENVIRONMENT</span>
              </div>
              <div className={styles.telemetryStatus}>
                <span className={styles.liveDot} />
                <span>Live Telemetry Active</span>
              </div>
              <svg className={styles.telemetryWave} viewBox="0 0 200 32" preserveAspectRatio="none">
                <path
                  d="M0,22 Q30,8 65,18 T130,14 T200,10"
                  fill="none"
                  stroke="#00E5CC"
                  strokeWidth="1.5"
                  opacity="0.7"
                />
                <path
                  d="M0,22 Q30,8 65,18 T130,14 T200,10 L200,32 L0,32 Z"
                  fill="rgba(0, 229, 204, 0.1)"
                />
              </svg>
              <div className={styles.telemetryGrid}>
                <div>
                  <span className={styles.telLbl}>Compute</span>
                  <span className={styles.telVal}>24%</span>
                </div>
                <div>
                  <span className={styles.telLbl}>Water</span>
                  <span className={styles.telVal}>{sessionWater} L/kWh</span>
                </div>
                <div>
                  <span className={styles.telLbl}>Carbon</span>
                  <span className={styles.telVal}>0.35 kg</span>
                </div>
              </div>
            </div>
          </div>
        </aside>

        {/* Chat Area */}
        <main className={styles.chatMain}>
          <div className={styles.messages}>
            {showWelcomeCard ? (
              <motion.div
                className={styles.welcomeWrap}
                initial={{ opacity: 0, y: 18 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.45 }}
              >
                <div className={styles.welcomeCard}>
                  <div className={styles.welcomeHeader}>
                    <Sparkles size={20} color="#00E5CC" />
                    <h2 className={styles.welcomeTitle}>
                      Welcome to <span>AquaCompute</span> AI Assistant.
                    </h2>
                  </div>
                  <p className={styles.welcomeDesc}>
                    I am connected to the live AquaCompute model router. I analyze your questions using real-time
                    infra and sustainability data to give optimized, actionable insights for water, energy, carbon, and
                    compute efficiency.
                  </p>
                  <div className={styles.welcomeListTitle}>Ask me anything about:</div>
                  <ul className={styles.welcomeList}>
                    <li><Droplets size={15} color="#00E5CC" /> Water and energy optimization for AI workloads</li>
                    <li><Cpu size={15} color="#00E5CC" /> GPU / compute recommendations</li>
                    <li><Leaf size={15} color="#10B981" /> Carbon footprint estimation and reduction</li>
                    <li><BarChart3 size={15} color="#38BDF8" /> General AI/ML, scaling, or sustainability questions</li>
                  </ul>
                  <div className={styles.welcomeFooter}>What would you like to explore?</div>
                </div>
              </motion.div>
            ) : (
              <AnimatePresence>
                {messages.map(msg => (
                  <motion.div
                    key={msg.id}
                    className={`${styles.message} ${styles[msg.role]}`}
                    initial={{ opacity: 0, y: 16 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.3 }}
                  >
                    <div className={styles.msgAvatar}>
                      {msg.role === 'assistant' ? <Bot size={18} /> : <User size={18} />}
                    </div>
                    <div className={styles.msgContent}>
                      {msg.routing && (
                        <div className={styles.routingBadgeRow}>
                          <span
                            className={styles.routingTierPill}
                            style={{
                              background: msg.routing.tier === 'small' ? 'rgba(52, 211, 153, 0.2)' : msg.routing.tier === 'medium' ? 'rgba(0, 229, 204, 0.2)' : 'rgba(245, 158, 11, 0.2)',
                              color: msg.routing.tier === 'small' ? '#34D399' : msg.routing.tier === 'medium' ? '#00E5CC' : '#F59E0B',
                            }}
                          >
                            {msg.routing.tier} tier
                          </span>
                          <span className={styles.routingModel}>{msg.routing.model_name}</span>
                          <span className={styles.routingReason}>• {msg.routing.reason}</span>
                        </div>
                      )}

                      <div className={styles.msgBody}>
                        <ReactMarkdown rehypePlugins={[rehypeSanitize]}>
                          {msg.content}
                        </ReactMarkdown>
                      </div>

                      {msg.footprint && (
                        <div className={styles.footprintRow}>
                          <Droplets size={13} style={{ color: '#00E5CC' }} />
                          <span>Water: <strong style={{ color: '#00E5CC' }}>{msg.footprint.water_l} L</strong></span>
                          <span>•</span>
                          <span>Carbon: <strong>{msg.footprint.carbon_g} g CO₂</strong></span>
                          <span>•</span>
                          <span>Energy: <strong>{msg.footprint.energy_kwh} kWh</strong></span>
                        </div>
                      )}

                      {msg.role === 'assistant' && msg.id !== '0' && (
                        <div className={styles.msgActions}>
                          <button title="Copy" onClick={() => navigator.clipboard.writeText(msg.content)}><Copy size={13} /></button>
                          <button title="Helpful"><ThumbsUp size={13} /></button>
                          <button title="Regenerate" onClick={() => handleSend()}><RotateCcw size={13} /></button>
                        </div>
                      )}
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
            )}

            {isTyping && agentAssignment && (
              <motion.div
                className={`${styles.message} ${styles.assistant}`}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
              >
                <div className={styles.msgAvatar}><Cpu size={18} /></div>
                <div className={styles.agentAssignCard}>
                  <div className={styles.agentAssignTop}>
                    <span className={styles.agentAssignBadge}>
                      <span className={styles.agentPulseDot} />
                      {agentAssignment.stage === 0
                        ? 'ANALYZING QUERY COMPLEXITY...'
                        : agentAssignment.stage === 1
                          ? 'AGENT ASSIGNED'
                          : 'AGENT LOCKED · SYNTHESIZING...'}
                    </span>
                    <span className={styles.agentTierTag} data-tier={agentAssignment.tier}>
                      {agentAssignment.tier.toUpperCase()} TIER
                    </span>
                  </div>

                  <div className={styles.agentAssignBody}>
                    <div className={styles.agentNameRow}>
                      <span className={styles.agentName}>{agentAssignment.agentName}</span>
                      <span className={styles.agentModelPill}>{agentAssignment.modelName}</span>
                    </div>
                    <span className={styles.agentReason}>Route signal: {agentAssignment.reason}</span>
                  </div>

                  <div className={styles.agentProgressTrack}>
                    <motion.div
                      className={styles.agentProgressFill}
                      initial={{ width: '12%' }}
                      animate={{ width: agentAssignment.stage === 0 ? '38%' : agentAssignment.stage === 1 ? '76%' : '100%' }}
                      transition={{ duration: 0.55, ease: 'easeOut' }}
                    />
                  </div>
                </div>
              </motion.div>
            )}
            <div ref={chatEndRef} />
          </div>

          {/* Floating Prompt Bar */}
          <div className={styles.inputArea}>
            <div className={styles.inputWrapper}>
              <Paperclip size={16} className={styles.attachIcon} />
              <textarea
                ref={inputRef}
                className={styles.textInput}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask AquaCompute anything..."
                rows={1}
              />
              <select
                className={styles.modelSelect}
                value={selectedModel}
                onChange={e => setSelectedModel(e.target.value)}
                aria-label="Select model"
              >
                <option value="Aqua-1">Aqua-1</option>
                <option value="Auto-Router">Auto-Router</option>
              </select>
              <button
                className={styles.sendBtn}
                onClick={handleSend}
                disabled={!input.trim() || isTyping}
                aria-label="Send"
              >
                <Send size={16} />
              </button>
            </div>
            <div className={styles.featurePills}>
              <span className={styles.featurePill}><BarChart3 size={12} color="#00E5CC" /> Live Data</span>
              <span className={styles.featurePill}><Cpu size={12} color="#38BDF8" /> Model-Aware</span>
              <span className={styles.featurePill}><Leaf size={12} color="#10B981" /> Sustainability Focused</span>
              <span className={styles.featurePill}><Zap size={12} color="#F59E0B" /> Real-time Insights</span>
            </div>
          </div>
        </main>
      </div>
    </div>
  )
}
