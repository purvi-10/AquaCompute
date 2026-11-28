import { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { ArrowRight, X, Radio, Cpu, Droplets, Globe } from 'lucide-react'
import styles from './LandingPage.module.css'

export default function LandingPage() {
  const navigate = useNavigate()
  
  // Mission mode: "aqua" (AquaCompute) or "kestrel" (exact Orbis text from reference image)
  const [missionMode, setMissionMode] = useState<'aqua' | 'kestrel'>('aqua')
  
  // T-Minus real-time countdown timer
  const [secondsRemaining, setSecondsRemaining] = useState(4938) // 01:22:18
  
  // Telemetry modal open state (triggered by WATCH ->)
  const [showTelemetryModal, setShowTelemetryModal] = useState(false)

  // Countdown timer effect
  useEffect(() => {
    const timer = setInterval(() => {
      setSecondsRemaining(prev => (prev > 0 ? prev - 1 : 86400))
    }, 1000)
    return () => clearInterval(timer)
  }, [])

  // Format seconds to T-HH:MM:SS
  const formatTMinus = (totalSec: number) => {
    const h = Math.floor(totalSec / 3600).toString().padStart(2, '0')
    const m = Math.floor((totalSec % 3600) / 60).toString().padStart(2, '0')
    const s = (totalSec % 60).toString().padStart(2, '0')
    return `T-${h}:${m}:${s}`
  }

  const toggleMission = (e: React.MouseEvent) => {
    e.stopPropagation()
    setMissionMode(prev => (prev === 'aqua' ? 'kestrel' : 'aqua'))
  }

  return (
    <div className={styles.heroContainer}>
      {/* ── Background Video & Poster ── */}
      <div className={styles.mediaContainer}>
        <video
          className={styles.earthVideo}
          src="/earth-rotate.mp4"
          poster="/earth-poster.jpg"
          autoPlay
          loop
          muted
          playsInline
        />
      </div>

      {/* ── Darkness Shade Overlay (matches Orbis .framer-e18c4d) ── */}
      <div className={styles.shade} />

      {/* ── Orbiting Satellite Marker (■) ── */}
      <div className={styles.satelliteMarker}>
        <div className={styles.markerSquare} />
        <div className={styles.markerTooltip}>
          <span className={styles.tooltipTitle}>
            {missionMode === 'kestrel' ? 'KESTREL-2 ORBITER' : 'AQUA-1 ORBITER'}
          </span>
          <span>ALT: 524.2 KM // VEL: 7.61 KM/S</span>
          <span>TELEMETRY: NOMINAL // STREAMING</span>
        </div>
      </div>

      {/* ── Hero Copy / Content (Bottom-Left) ── */}
      <motion.div
        className={styles.heroCopy}
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 1, delay: 0.2, ease: [0.16, 1, 0.3, 1] }}
      >
        {/* Count Slot / T-Minus */}
        <div className={styles.countSlot}>
          <div className={styles.tMinus}>
            <span className={styles.liveIndicator} />
            <span>{formatTMinus(secondsRemaining)}</span>
            <button
              onClick={toggleMission}
              className={styles.modeToggle}
              title="Toggle mission identifier"
            >
              [{missionMode === 'aqua' ? 'Aqua-1' : 'Kestrel-2'}]
            </button>
          </div>
        </div>

        {/* Main Condensed Headline */}
        <div className={styles.titleContainer}>
          <h1 className={styles.heroTitle}>
            {missionMode === 'kestrel' ? (
              <>KESTREL-2 FIRST<br />LIGHT</>
            ) : (
              <>AQUA-1 FIRST<br />LIGHT</>
            )}
          </h1>
        </div>

        {/* Action Buttons */}
        <div className={styles.buttonGroup}>
          <button
            className={styles.actionButton}
            onClick={() => setShowTelemetryModal(true)}
          >
            <span>Watch</span>
            <ArrowRight size={13} />
          </button>

          <button
            className={styles.secondaryActionButton}
            onClick={() => navigate('/dashboard')}
          >
            <span>Explore</span>
            <ArrowRight size={13} />
          </button>
        </div>
      </motion.div>

      {/* ── Bottom Right Framer-Style Badge ── */}
      <Link to="/dashboard" className={styles.bottomBadge}>
        <span className={styles.bottomBadgeDot} />
        <span>AquaCompute // Orbital</span>
      </Link>

      {/* ── Mission Telemetry Modal (triggered by WATCH ->) ── */}
      <AnimatePresence>
        {showTelemetryModal && (
          <motion.div
            className={styles.telemetryOverlay}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setShowTelemetryModal(false)}
          >
            <motion.div
              className={styles.telemetryModal}
              initial={{ scale: 0.95, opacity: 0, y: 20 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.95, opacity: 0, y: 20 }}
              transition={{ type: 'spring', damping: 25, stiffness: 300 }}
              onClick={e => e.stopPropagation()}
            >
              <div className={styles.modalHeader}>
                <div>
                  <h2 className={styles.modalTitle}>
                    {missionMode === 'kestrel' ? 'Kestrel-2 Telemetry' : 'Aqua-1 Telemetry Stream'}
                  </h2>
                  <p style={{ margin: '4px 0 0', color: 'rgba(255,255,255,0.5)', fontSize: '12px', fontFamily: 'JetBrains Mono' }}>
                    LIVE ORBITAL SENSORS // SSO ALTITUDE 524 KM
                  </p>
                </div>
                <button
                  className={styles.closeButton}
                  onClick={() => setShowTelemetryModal(false)}
                >
                  <X size={20} />
                </button>
              </div>

              <div className={styles.telemetryGrid}>
                <div className={styles.telemetryCard}>
                  <div className={styles.cardLabel}>Mission Status</div>
                  <div className={styles.cardValue} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <Radio size={16} color="#10B981" />
                    <span>FIRST LIGHT ACTIVE</span>
                  </div>
                </div>

                <div className={styles.telemetryCard}>
                  <div className={styles.cardLabel}>Water Conserved</div>
                  <div className={styles.cardValue} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <Droplets size={16} color="#00E5CC" />
                    <span>4,290 L (92.4%)</span>
                  </div>
                </div>

                <div className={styles.telemetryCard}>
                  <div className={styles.cardLabel}>Compute Routing</div>
                  <div className={styles.cardValue} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <Cpu size={16} color="#3B82F6" />
                    <span>ZERO-WATER SINK</span>
                  </div>
                </div>

                <div className={styles.telemetryCard}>
                  <div className={styles.cardLabel}>Orbital Pass</div>
                  <div className={styles.cardValue} style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <Globe size={16} color="#F59E0B" />
                    <span>LAT 20.3° N · 7.61 KM/S</span>
                  </div>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '12px', justifyContent: 'flex-end' }}>
                <button
                  className={styles.secondaryActionButton}
                  onClick={() => setShowTelemetryModal(false)}
                >
                  Close
                </button>
                <button
                  className={styles.actionButton}
                  onClick={() => {
                    setShowTelemetryModal(false)
                    navigate('/dashboard')
                  }}
                >
                  <span>Open Console</span>
                  <ArrowRight size={13} />
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
