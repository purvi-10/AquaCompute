import { useEffect, useRef } from 'react'
import styles from './DashboardBackground.module.css'

export default function DashboardBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let rafId: number
    const dpr = Math.min(window.devicePixelRatio || 1, 2)

    const resize = () => {
      canvas.width = window.innerWidth * dpr
      canvas.height = window.innerHeight * dpr
      ctx.scale(dpr, dpr)
    }
    resize()
    window.addEventListener('resize', resize)

    // Ambient floating environmental telemetry particles
    const particleCount = 42
    interface Node {
      x: number
      y: number
      vx: number
      vy: number
      size: number
      baseAlpha: number
    }

    const nodes: Node[] = Array.from({ length: particleCount }, () => ({
      x: Math.random() * window.innerWidth,
      y: Math.random() * window.innerHeight,
      vx: (Math.random() - 0.5) * 0.22,
      vy: (Math.random() - 0.5) * 0.22,
      size: 1 + Math.random() * 1.8,
      baseAlpha: 0.12 + Math.random() * 0.28
    }))

    const connectionDist = 140
    let time = 0

    const draw = () => {
      if (document.hidden) {
        rafId = requestAnimationFrame(draw)
        return
      }

      ctx.clearRect(0, 0, window.innerWidth, window.innerHeight)
      time += 0.005

      // Update and draw nodes
      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i]
        n.x += n.vx
        n.y += n.vy

        // Wrap around viewport edges
        if (n.x < 0) n.x = window.innerWidth
        if (n.x > window.innerWidth) n.x = 0
        if (n.y < 0) n.y = window.innerHeight
        if (n.y > window.innerHeight) n.y = 0

        const pulse = Math.sin(time * 2 + i) * 0.06
        const alpha = Math.max(0.04, n.baseAlpha + pulse)

        ctx.beginPath()
        ctx.arc(n.x, n.y, n.size, 0, Math.PI * 2)
        ctx.fillStyle = `rgba(0, 229, 212, ${alpha})`
        ctx.fill()

        // Connect nearby nodes
        for (let j = i + 1; j < nodes.length; j++) {
          const m = nodes[j]
          const dx = n.x - m.x
          const dy = n.y - m.y
          const dist = Math.sqrt(dx * dx + dy * dy)

          if (dist < connectionDist) {
            const lineAlpha = (1 - dist / connectionDist) * 0.09
            ctx.beginPath()
            ctx.moveTo(n.x, n.y)
            ctx.lineTo(m.x, m.y)
            ctx.strokeStyle = `rgba(0, 214, 160, ${lineAlpha})`
            ctx.lineWidth = 0.8
            ctx.stroke()
          }
        }
      }

      rafId = requestAnimationFrame(draw)
    }

    draw()

    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('resize', resize)
    }
  }, [])

  return (
    <div className={styles.bgContainer}>
      {/* Subtle atmospheric ambient gradients */}
      <div className={styles.ambientGlowTopLeft} />
      <div className={styles.ambientGlowCenter} />
      <div className={styles.ambientGlowBottomRight} />

      {/* Grid overlay */}
      <div className={styles.subtleGrid} />

      {/* Interactive WebGL/Canvas Particle Mesh */}
      <canvas ref={canvasRef} className={styles.canvas} />
    </div>
  )
}
