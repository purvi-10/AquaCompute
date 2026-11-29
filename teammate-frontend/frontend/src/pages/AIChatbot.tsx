import { useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Send, Bot, User, Sparkles, Activity,
  Cpu, Droplets, Leaf, BarChart3, Zap,
  RotateCcw, Copy, ThumbsUp, ChevronRight,
  Plus, MessageSquare, Trash2, Paperclip, AlertCircle
} from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import rehypeSanitize from 'rehype-sanitize'
import { useChat } from '../context/ChatContext'
import DashboardBackground from '../components/DashboardBackground/DashboardBackground'
import styles from './AIChatbot.module.css'

const suggestions = [
  { text: 'Water & energy trade-offs', query: 'How much water does a ChatGPT query use?', icon: Activity },
  { text: 'GPU power optimization', query: 'Compare GPU vs CPU energy for inference', icon: Cpu },
  { text: 'Carbon footprint of models', query: 'Estimate carbon for training a 7B model', icon: Leaf },
  { text: 'General AI/ML for sustainability', query: 'What is PUE and how does it affect water?', icon: Sparkles },
]

function formatTimeAgo(dateString: string): string {
  try {
    const date = new Date(dateString)
    const now = new Date()
    const diffSec = Math.floor((now.getTime() - date.getTime()) / 1000)
    if (diffSec < 60) return 'just now'
    if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`
    if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`
    return `${Math.floor(diffSec / 86400)}d ago`
  } catch {
    return ''
  }
}

export default function AIChatbot() {
  const {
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
    selectThread,
    newChat,
    deleteThread,
    sendMessage,
  } = useChat()

  const chatEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  // Scroll smoothly when messages are updated or thread changes
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isTyping, loadingThread])

  // Ctrl + N shortcut for starting a new chat
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'n') {
        e.preventDefault()
        newChat()
        inputRef.current?.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [newChat])

  const handleSend = () => {
    if (!inputDraft.trim() || isTyping) return
    sendMessage(inputDraft)
    inputRef.current?.focus()
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleSelectThread = async (threadId: string) => {
    if (isTyping) return
    await selectThread(threadId)
    inputRef.current?.focus()
  }

  const handleDeleteThread = async (e: React.MouseEvent, threadId: string) => {
    e.stopPropagation()
    await deleteThread(threadId)
  }

  const showWelcomeCard = messages.length === 1 && messages[0].id === '0'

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

          <button
            type="button"
            className={styles.newChatBtn}
            onClick={() => {
              newChat()
              inputRef.current?.focus()
            }}
          >
            <span className={styles.newChatLeft}>
              <Plus size={14} /> NEW CHAT
            </span>
            <kbd className={styles.kbdBadge}>Ctrl + N</kbd>
          </button>

          <div className={styles.sidebarSectionLabel}>RECENT CONVERSATIONS</div>
          <div className={styles.recentList}>
            {loadingThread && (
              <div className={styles.loadingThreadNotice} style={{ margin: '4px 0', padding: '6px 10px', fontSize: '11px' }}>
                <RotateCcw size={12} className={styles.spinning} />
                <span>Opening conversation...</span>
              </div>
            )}
            {threads.length === 0 && !loadingThread ? (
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
                    disabled={loadingThread}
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
                <button
                  key={i}
                  className={styles.suggestionBtn}
                  onClick={() => sendMessage(s.query)}
                  disabled={isTyping}
                >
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
            {threadError && (
              <div className={styles.threadErrorBanner} role="alert">
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <AlertCircle size={15} color="#EF4444" />
                  <span>{threadError}</span>
                </div>
                {activeThreadId && (
                  <button
                    onClick={() => selectThread(activeThreadId)}
                    style={{ background: 'none', border: 'none', color: '#00E5CC', cursor: 'pointer', fontSize: '11px', textDecoration: 'underline' }}
                  >
                    Retry
                  </button>
                )}
              </div>
            )}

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
                          <button title="Regenerate" onClick={() => sendMessage(msg.content)}><RotateCcw size={13} /></button>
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
                value={inputDraft}
                onChange={e => setInputDraft(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask AquaCompute anything..."
                rows={1}
                disabled={isTyping}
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
                disabled={!inputDraft.trim() || isTyping}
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
