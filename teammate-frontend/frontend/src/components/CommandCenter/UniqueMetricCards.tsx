import { motion } from 'framer-motion'
import { Zap, Droplets, Cloud, Activity, TrendingUp, TrendingDown } from 'lucide-react'
import styles from './UniqueMetricCards.module.css'

interface MetricCardProps {
  energyVal: number
  waterVal: number
  carbonVal: number
  predictionsVal: number
}

function formatDisplayVal(val: number): string {
  if (val >= 1000) return Math.round(val).toLocaleString()
  if (val >= 10) return val.toFixed(1)
  if (val > 0) return val.toFixed(2)
  return '0'
}

export default function UniqueMetricCards({
  energyVal,
  waterVal,
  carbonVal,
  predictionsVal
}: MetricCardProps) {
  return (
    <div className={styles.metricCardsGrid}>
      {/* ── 1. ENERGY CONSUMPTION CARD (Flowing Circuit Lines) ── */}
      <motion.div
        className={`${styles.metricCard} ${styles.energyCard}`}
        whileHover={{ y: -4, borderColor: 'rgba(245, 158, 11, 0.45)' }}
        transition={{ duration: 0.25 }}
      >
        {/* Animated Electricity Circuit Background */}
        <div className={styles.circuitBackground}>
          <svg className={styles.circuitSvg} viewBox="0 0 240 120" preserveAspectRatio="none">
            <path
              d="M0,30 L60,30 L90,60 L180,60 L210,90 L240,90"
              fill="none"
              stroke="rgba(245, 158, 11, 0.18)"
              strokeWidth="1.5"
            />
            <path
              d="M0,80 L50,80 L80,50 L160,50 L190,20 L240,20"
              fill="none"
              stroke="rgba(245, 158, 11, 0.14)"
              strokeWidth="1.5"
            />
            {/* Animated electric pulse */}
            <circle r="2.5" fill="#FBBF24">
              <animateMotion
                path="M0,30 L60,30 L90,60 L180,60 L210,90 L240,90"
                dur="3.2s"
                repeatCount="indefinite"
              />
            </circle>
          </svg>
        </div>

        <div className={styles.cardHeader}>
          <div className={styles.iconBadge} style={{ background: 'rgba(245, 158, 11, 0.12)', color: '#F59E0B' }}>
            <Zap size={20} />
          </div>
          <span className={`${styles.trendPill} ${styles.trendWarning}`}>
            <TrendingUp size={13} /> +5% vs baseline
          </span>
        </div>

        <div className={styles.valueRow}>
          <span className={styles.cardValue} style={{ color: '#F59E0B' }}>
            {formatDisplayVal(energyVal)}
          </span>
          <span className={styles.cardUnit}>kWh</span>
        </div>

        <p className={styles.cardTitle}>Energy Consumed</p>

        {/* Dynamic breakdown bar */}
        <div className={styles.miniBarTrack}>
          <div className={styles.miniBarFill} style={{ width: '82%', background: '#F59E0B' }} />
        </div>

        <div className={styles.contextRow}>
          <span>IT Load: 82%</span>
          <span style={{ color: '#10B981' }}>PUE 1.18</span>
        </div>
      </motion.div>

      {/* ── 2. WATER CONSUMPTION CARD (Flowing Fluid Waves) ── */}
      <motion.div
        className={`${styles.metricCard} ${styles.waterCard}`}
        whileHover={{ y: -4, borderColor: 'rgba(0, 229, 212, 0.45)' }}
        transition={{ duration: 0.25 }}
      >
        {/* Animated Fluid Wave Background */}
        <div className={styles.fluidBackground}>
          <svg className={styles.waveSvg} viewBox="0 0 200 60" preserveAspectRatio="none">
            <path
              d="M0,25 C40,45 80,5 120,25 C160,45 200,10 240,25 L240,60 L0,60 Z"
              fill="rgba(0, 229, 212, 0.08)"
            />
            <path
              d="M0,35 C30,15 70,45 110,25 C150,15 180,40 240,30 L240,60 L0,60 Z"
              fill="rgba(0, 214, 160, 0.06)"
            />
          </svg>
        </div>

        <div className={styles.cardHeader}>
          <div className={styles.iconBadge} style={{ background: 'rgba(0, 229, 212, 0.12)', color: '#00E5CC' }}>
            <Droplets size={20} />
          </div>
          <span className={`${styles.trendPill} ${styles.trendWarning}`}>
            <TrendingUp size={13} /> +12% this month
          </span>
        </div>

        <div className={styles.valueRow}>
          <span className={styles.cardValue} style={{ color: '#00E5CC' }}>
            {formatDisplayVal(waterVal)}
          </span>
          <span className={styles.cardUnit}>Liters</span>
        </div>

        <p className={styles.cardTitle}>Total Water Tracked</p>

        {/* Dynamic breakdown bar */}
        <div className={styles.miniBarTrack}>
          <div className={styles.miniBarFill} style={{ width: '68%', background: '#00E5CC' }} />
        </div>

        <div className={styles.contextRow}>
          <span>Direct Cooling: 68%</span>
          <span>Grid Indirect: 32%</span>
        </div>
      </motion.div>

      {/* ── 3. CARBON EMISSIONS CARD (Atmospheric Cloud & Sparkline) ── */}
      <motion.div
        className={`${styles.metricCard} ${styles.carbonCard}`}
        whileHover={{ y: -4, borderColor: 'rgba(16, 185, 129, 0.45)' }}
        transition={{ duration: 0.25 }}
      >
        {/* Subtle Atmospheric Gradient Sparkline */}
        <div className={styles.carbonBackground}>
          <svg className={styles.sparklineSvg} viewBox="0 0 160 50">
            <path
              d="M0,35 Q40,15 80,28 T160,10"
              fill="none"
              stroke="rgba(16, 185, 129, 0.25)"
              strokeWidth="2"
            />
            <path
              d="M0,35 Q40,15 80,28 T160,10 L160,50 L0,50 Z"
              fill="rgba(16, 185, 129, 0.04)"
            />
          </svg>
        </div>

        <div className={styles.cardHeader}>
          <div className={styles.iconBadge} style={{ background: 'rgba(16, 185, 129, 0.12)', color: '#10B981' }}>
            <Cloud size={20} />
          </div>
          <span className={`${styles.trendPill} ${styles.trendGood}`}>
            <TrendingDown size={13} /> -8% reduction
          </span>
        </div>

        <div className={styles.valueRow}>
          <span className={styles.cardValue} style={{ color: '#10B981' }}>
            {formatDisplayVal(carbonVal)}
          </span>
          <span className={styles.cardUnit}>kg CO₂</span>
        </div>

        <p className={styles.cardTitle}>Carbon Footprint</p>

        {/* Dynamic breakdown bar */}
        <div className={styles.miniBarTrack}>
          <div className={styles.miniBarFill} style={{ width: '89%', background: '#10B981' }} />
        </div>

        <div className={styles.contextRow}>
          <span>Scope 2 Power: 89%</span>
          <span>Factor: 0.38 kg/kWh</span>
        </div>
      </motion.div>

      {/* ── 4. PREDICTIONS RUN (Neural Compute Activity) ── */}
      <motion.div
        className={`${styles.metricCard} ${styles.computeCard}`}
        whileHover={{ y: -4, borderColor: 'rgba(139, 92, 246, 0.45)' }}
        transition={{ duration: 0.25 }}
      >
        <div className={styles.computeBackground}>
          <div className={styles.computeGridPulse} />
        </div>

        <div className={styles.cardHeader}>
          <div className={styles.iconBadge} style={{ background: 'rgba(139, 92, 246, 0.12)', color: '#8B5CF6' }}>
            <Activity size={20} />
          </div>
          <span className={`${styles.trendPill} ${styles.trendGood}`}>
            <TrendingUp size={13} /> +23% throughput
          </span>
        </div>

        <div className={styles.valueRow}>
          <span className={styles.cardValue} style={{ color: '#8B5CF6' }}>
            {formatDisplayVal(predictionsVal)}
          </span>
          <span className={styles.cardUnit}>Runs</span>
        </div>

        <p className={styles.cardTitle}>Predictions Completed</p>

        {/* Dynamic breakdown bar */}
        <div className={styles.miniBarTrack}>
          <div className={styles.miniBarFill} style={{ width: '94%', background: '#8B5CF6' }} />
        </div>

        <div className={styles.contextRow}>
          <span>Confidence: 96.4%</span>
          <span style={{ color: '#00E5CC' }}>Real-time</span>
        </div>
      </motion.div>
    </div>
  )
}
