import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowRight } from 'lucide-react'
import EarthCanvas from '../components/EarthCanvas/EarthCanvas'
import styles from './LandingPage.module.css'

/* ── Particle canvas ── */
function ParticleField() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current!
    const ctx = canvas.getContext('2d')!
    let raf: number
    const dpr = window.devicePixelRatio || 1

    const resize = () => {
      canvas.width = window.innerWidth * dpr
      canvas.height = window.innerHeight * dpr
      canvas.style.width = window.innerWidth + 'px'
      canvas.style.height = window.innerHeight + 'px'
      ctx.scale(dpr, dpr)
    }
    resize()
    window.addEventListener('resize', resize)

    interface Drop { x: number; y: number; vy: number; size: number; opacity: number }
    const drops: Drop[] = Array.from({ length: 55 }, () => ({
      x: Math.random() * window.innerWidth,
      y: Math.random() * window.innerHeight,
      vy: 0.3 + Math.random() * 0.9,
      size: 1 + Math.random() * 2,
      opacity: 0.08 + Math.random() * 0.3,
    }))

    const draw = () => {
      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight)
      for (const d of drops) {
        d.y += d.vy
        if (d.y > window.innerHeight + 10) {
          d.y = -10
          d.x = Math.random() * window.innerWidth
        }
        ctx.beginPath()
        ctx.arc(d.x, d.y, d.size, 0, Math.PI * 2)
        ctx.fillStyle = `rgba(0, 229, 204, ${d.opacity})`
        ctx.fill()
      }
      raf = requestAnimationFrame(draw)
    }
    draw()
    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', resize)
    }
  }, [])

  return <canvas ref={canvasRef} className={styles.particles} />
}

/* ── Typewriter with pixelated cursor ── */
function TypeWriter({ lines }: { lines: { text: string; delay: number }[] }) {
  const [displayed, setDisplayed] = useState<string[]>([])
  const [currentLine, setCurrentLine] = useState(0)
  const [charIndex, setCharIndex] = useState(0)
  const [showCursor, setShowCursor] = useState(true)

  useEffect(() => {
    const cursorInterval = setInterval(() => setShowCursor(v => !v), 500)
    return () => clearInterval(cursorInterval)
  }, [])

  useEffect(() => {
    if (currentLine >= lines.length) return
    const line = lines[currentLine]

    if (charIndex === 0) {
      const timer = setTimeout(() => setCharIndex(1), line.delay)
      return () => clearTimeout(timer)
    }

    if (charIndex <= line.text.length) {
      const timer = setTimeout(() => {
        setDisplayed(prev => {
          const copy = [...prev]
          copy[currentLine] = line.text.slice(0, charIndex)
          return copy
        })
        setCharIndex(c => c + 1)
      }, 26 + Math.random() * 32)
      return () => clearTimeout(timer)
    }

    // Line completed — proceed to next line
    const timer = setTimeout(() => {
      setCurrentLine(c => c + 1)
      setCharIndex(0)
    }, 550)
    return () => clearTimeout(timer)
  }, [currentLine, charIndex, lines])

  return (
    <div className={styles.typewriterBlock}>
      {displayed.map((line, i) => (
        <motion.p
          key={i}
          className={styles.typedLine}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
        >
          {line}
          {i === currentLine && currentLine < lines.length && (
            <span className={`${styles.cursor} ${showCursor ? styles.visible : ''}`}>▌</span>
          )}
        </motion.p>
      ))}
      {currentLine >= lines.length && (
        <span className={`${styles.cursor} ${showCursor ? styles.visible : ''}`}>▌</span>
      )}
    </div>
  )
}

/* ── Main Landing Page (Focused Warning Experience with 3D Earth) ── */
export default function LandingPage() {
  const navigate = useNavigate()

  const lines = [
    { text: 'You leave a trace on everything you touch. Including me.', delay: 400 },
    { text: 'Every AI prompt drinks water. Every model run emits carbon.', delay: 350 },
    { text: 'Tomorrow is already taking shape. I wish I could say the same for you.', delay: 350 },
  ]

  return (
    <div className={styles.page}>
      <ParticleField />

      <div className={styles.heroLayout}>
        {/* Left Column: Warning & Editorial Typewriter Message */}
        <main className={styles.heroContent}>
          <motion.div
            className={styles.headerTag}
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8 }}
          >
            <span className={styles.pulseDot} />
            <span>ENVIRONMENTAL ADVISORY // AI COMPUTE FOOTPRINT</span>
          </motion.div>

          <motion.h1
            className={styles.heroTitle}
            initial={{ opacity: 0, y: 30 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 1, delay: 0.2, ease: [0.16, 1, 0.3, 1] }}
          >
            Hello, human.
          </motion.h1>

          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.6 }}
          >
            <TypeWriter lines={lines} />
          </motion.div>

          <div className={styles.footerRow}>
            <motion.p
              className={styles.signoff}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: 3.2, duration: 1 }}
            >
              — Earth.
            </motion.p>

            <motion.button
              className={styles.ctaButton}
              onClick={() => navigate('/dashboard')}
              initial={{ opacity: 0, y: 15 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 3.8, duration: 0.6 }}
              whileHover={{ scale: 1.03, borderColor: 'var(--cyan)' }}
              whileTap={{ scale: 0.98 }}
            >
              <span>See your future</span>
              <ArrowRight size={18} />
            </motion.button>
          </div>
        </main>

        {/* Right Column: 3D Interactive Earth & Particle Mesh */}
        <motion.div
          className={styles.heroVisual}
          initial={{ opacity: 0, scale: 0.94 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 1.2, delay: 0.3, ease: [0.16, 1, 0.3, 1] }}
        >
          <EarthCanvas />
        </motion.div>
      </div>
    </div>
  )
}
