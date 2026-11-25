import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Send, Bot, User, Sparkles, Droplets,
  Lightbulb, RotateCcw, Copy, ThumbsUp
} from 'lucide-react'
import styles from './AIChatbot.module.css'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  timestamp: Date
  typing?: boolean
}

const suggestions = [
  'How much water does a ChatGPT query use?',
  'Compare GPU vs CPU energy for inference',
  'What is PUE and how does it affect water?',
  'Estimate carbon for training a 7B model',
]

/* Fake AI responses */
const responses: Record<string, string> = {
  'default': `That's a great question about AI's environmental impact. Based on documented research:

**Water Consumption:**
- A single ChatGPT conversation (20–50 queries) can consume approximately 500 mL of water
- Data centres use water both directly (cooling) and indirectly (electricity generation)

**Key Factors:**
- **PUE** (Power Usage Effectiveness): Typically 1.1–1.5 for modern data centres
- **WUE** (Water Usage Effectiveness): Varies from 0.5–2.0 L/kWh depending on cooling technology
- **Grid water intensity**: Depends on the electricity generation mix in your region

Would you like me to run a specific prediction for your workload?`,
  'water': `**Water Usage per AI Query**

Research estimates that a single AI query (like ChatGPT) consumes approximately **10–50 mL of water** when accounting for both direct cooling and indirect electricity-generation water.

This breaks down into:
- **Direct water**: Used in cooling towers at the data centre (~40%)
- **Indirect water**: Water consumed to generate the electricity powering the servers (~60%)

For context, a 500 mL bottle of water ≈ 10–50 AI queries.

The actual amount varies significantly based on:
1. Data centre location and cooling technology
2. Local electricity grid mix
3. Model size and complexity
4. Query length and response tokens

Use our **Prediction Engine** to get estimates specific to your workload configuration.`,
  'gpu': `**GPU vs CPU Energy Comparison for AI Inference**

| Metric | GPU (A100) | CPU (Xeon) |
|--------|-----------|------------|
| Throughput | ~150 tokens/s | ~15 tokens/s |
| Power draw | ~300W | ~150W |
| Energy per 1K tokens | ~0.56 Wh | ~2.78 Wh |
| Water footprint | ~0.45 mL | ~2.22 mL |

**Key insight:** GPUs are approximately **5× more energy-efficient** for AI inference due to their parallel architecture, despite drawing more absolute power.

However, the environmental calculus depends on:
- Hardware utilization rate
- Batch size optimization
- Data centre PUE and cooling efficiency

GPUs are strongly recommended for inference workloads from both performance and sustainability perspectives.`,
  'pue': `**PUE (Power Usage Effectiveness)**

PUE = Total Facility Energy / IT Equipment Energy

It measures how efficiently a data centre uses energy. A PUE of 1.0 would mean 100% of energy goes to computing; real-world values range from **1.1 to 2.0+**.

**Impact on water consumption:**
\`\`\`
Facility Energy = IT Energy × PUE
Indirect Water  = Facility Energy × Grid Water Factor
\`\`\`

For example, with IT energy of 1 kWh:
- **PUE 1.1**: Facility energy = 1.1 kWh → Indirect water ≈ 1.65 L
- **PUE 1.5**: Facility energy = 1.5 kWh → Indirect water ≈ 2.25 L

That's a **36% increase** in water consumption just from less efficient infrastructure!

Google reports PUE of ~1.10, while industry average is ~1.58. Choosing a data centre with lower PUE significantly reduces your environmental footprint.`,
  'carbon': `**Carbon Emissions for Training a 7B Parameter Model**

Based on documented research and estimates:

| Factor | Estimate |
|--------|----------|
| Training compute | ~100,000 GPU-hours (A100) |
| Energy consumption | ~30,000 kWh |
| Carbon (US avg grid) | ~12,600 kg CO₂ |
| Carbon (clean grid) | ~1,500 kg CO₂ |
| Water footprint | ~24,000 L |

**For perspective:**
- Equivalent to driving ~50,000 km in an average gasoline vehicle
- Equivalent to ~3 transcontinental round-trip flights (NYC ↔ London)
- Equivalent to ~1.5 years of average household electricity consumption

**Key optimisations:**
1. Train in regions with clean electricity grids (Iceland, Norway, Quebec)
2. Use efficient architectures (MoE, distillation)
3. Maximize GPU utilization (avoid idle compute)
4. Consider smaller, fine-tuned models for specific tasks`,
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

export default function AIChatbot() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '0',
      role: 'assistant',
      content: `Welcome to **AquaCompute AI Assistant**.

I can help you analyze the environmental footprint of your AI workloads. Ask me about:

- Water consumption per inference or training query
- GPU vs. CPU energy efficiency comparisons
- Carbon footprint estimates for foundation models
- Infrastructure optimization and PUE/WUE strategies

What would you like to explore?`,
      timestamp: INITIAL_TIMESTAMP,
    }
  ])
  const [input, setInput] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const chatEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = () => {
    if (!input.trim() || isTyping) return
    const userMsg: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: input.trim(),
      timestamp: new Date(),
    }
    setMessages(prev => [...prev, userMsg])
    const q = input.trim()
    setInput('')
    setIsTyping(true)

    setTimeout(() => {
      const response = getResponse(q)
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: response,
        timestamp: new Date(),
      }])
      setIsTyping(false)
    }, 1200 + Math.random() * 800)
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const handleSuggestion = (text: string) => {
    setInput(text)
    setTimeout(() => handleSend(), 50)
    setInput('')
    // Trigger send directly
    const userMsg: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: text,
      timestamp: new Date(),
    }
    setMessages(prev => [...prev, userMsg])
    setIsTyping(true)
    setTimeout(() => {
      const response = getResponse(text)
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: response,
        timestamp: new Date(),
      }])
      setIsTyping(false)
    }, 1200 + Math.random() * 800)
  }

  /* Simple markdown rendering */
  const renderMarkdown = (text: string) => {
    return text.split('\n').map((line, i) => {
      // Bold
      let rendered = line.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      // Inline code
      rendered = rendered.replace(/`([^`]+)`/g, '<code>$1</code>')
      // Headers
      if (rendered.startsWith('### ')) rendered = `<h4>${rendered.slice(4)}</h4>`
      else if (rendered.startsWith('## ')) rendered = `<h3>${rendered.slice(3)}</h3>`
      // List items
      if (rendered.startsWith('- ')) rendered = `<li>${rendered.slice(2)}</li>`
      if (/^\d+\.\s/.test(rendered)) rendered = `<li>${rendered.replace(/^\d+\.\s/, '')}</li>`
      // Table rows
      if (rendered.startsWith('|') && !rendered.includes('---')) {
        const cells = rendered.split('|').filter(c => c.trim())
        const isHeader = i < text.split('\n').length - 1 &&
          text.split('\n')[i + 1]?.includes('---')
        const tag = isHeader ? 'th' : 'td'
        rendered = `<tr>${cells.map(c => `<${tag}>${c.trim()}</${tag}>`).join('')}</tr>`
      }
      if (rendered.includes('---') && rendered.startsWith('|')) return null

      if (rendered === '') return <br key={i} />
      return <div key={i} dangerouslySetInnerHTML={{ __html: rendered }} />
    })
  }

  return (
    <div className={styles.page}>
      <div className={styles.chatContainer}>
        {/* Sidebar */}
        <aside className={styles.sidebar}>
          <div className={styles.sidebarHeader}>
            <Bot size={20} />
            <span>AquaCompute AI</span>
          </div>
          <div className={styles.suggestionsLabel}>
            <Lightbulb size={14} /> Suggested Questions
          </div>
          <div className={styles.suggestions}>
            {suggestions.map((s, i) => (
              <button key={i} className={styles.suggestionBtn} onClick={() => handleSuggestion(s)}>
                <Sparkles size={14} />
                <span>{s}</span>
              </button>
            ))}
          </div>
          <div className={styles.sidebarFooter}>
            <div className={styles.infoCard}>
              <Droplets size={16} />
              <div>
                <p className={styles.infoTitle}>Did you know?</p>
                <p className={styles.infoText}>This chat session has used approximately 2.4 mL of water.</p>
              </div>
            </div>
          </div>
        </aside>

        {/* Chat Area */}
        <main className={styles.chatMain}>
          <div className={styles.messages}>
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
                    <div className={styles.msgBody}>{renderMarkdown(msg.content)}</div>
                    {msg.role === 'assistant' && (
                      <div className={styles.msgActions}>
                        <button title="Copy"><Copy size={13} /></button>
                        <button title="Helpful"><ThumbsUp size={13} /></button>
                        <button title="Regenerate"><RotateCcw size={13} /></button>
                      </div>
                    )}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>

            {isTyping && (
              <motion.div
                className={`${styles.message} ${styles.assistant}`}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
              >
                <div className={styles.msgAvatar}><Bot size={18} /></div>
                <div className={styles.typingIndicator}>
                  <span /><span /><span />
                </div>
              </motion.div>
            )}
            <div ref={chatEndRef} />
          </div>

          {/* Input */}
          <div className={styles.inputArea}>
            <div className={styles.inputWrapper}>
              <textarea
                ref={inputRef}
                className={styles.textInput}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask about AI's environmental impact..."
                rows={1}
              />
              <button
                className={styles.sendBtn}
                onClick={handleSend}
                disabled={!input.trim() || isTyping}
              >
                <Send size={18} />
              </button>
            </div>
            <p className={styles.disclaimer}>
              AquaCompute AI provides estimates based on documented research. All values are approximations.
            </p>
          </div>
        </main>
      </div>
    </div>
  )
}
