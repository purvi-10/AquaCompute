import { useState, useEffect, useRef, useMemo } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Cpu, ArrowRight, Activity, Globe,
  LogIn, CheckCircle2, Sliders, LogOut, Droplets, Cloud, Zap
} from 'lucide-react'
import { gsap } from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useAuth } from '../context/AuthContext'
import { apiUrl } from '../config/api'
import DashboardBackground from '../components/DashboardBackground/DashboardBackground'
import CommandCenterGlobe from '../components/CommandCenter/CommandCenterGlobe'
import UniqueMetricCards from '../components/CommandCenter/UniqueMetricCards'
import InteractiveImpactPanel from '../components/CommandCenter/InteractiveImpactPanel'
import AnalyticsSection from '../components/CommandCenter/AnalyticsSection'
import styles from './Dashboard.module.css'

interface RecentInferenceItem {
  id: number
  workload: string
  water: string
  carbon: string
  energy: string
  time: string
}

// Register GSAP ScrollTrigger
gsap.registerPlugin(ScrollTrigger)

/* ── Animated value hook ── */
function useAnimatedNumber(target: number, duration = 1200) {
  const [val, setVal] = useState(target)
  useEffect(() => {
    if (target <= 0) {
      setVal(0)
      return
    }
    const t0 = performance.now()
    const start = 0
    let frameId: number
    const tick = (now: number) => {
      const p = Math.min((now - t0) / duration, 1)
      const ease = 1 - Math.pow(1 - p, 3)
      setVal(start + (target - start) * ease)
      if (p < 1) frameId = requestAnimationFrame(tick)
    }
    frameId = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frameId)
  }, [target, duration])
  return val
}

function formatTimeAgo(dateString: string): string {
  try {
    const date = new Date(dateString)
    const now = new Date()
    const diffSec = Math.floor((now.getTime() - date.getTime()) / 1000)
    if (diffSec < 60) return 'just now'
    const diffMin = Math.floor(diffSec / 60)
    if (diffMin < 60) return `${diffMin}m ago`
    const diffHr = Math.floor(diffMin / 60)
    if (diffHr < 24) return `${diffHr}h ago`
    return `${Math.floor(diffHr / 24)}d ago`
  } catch {
    return 'recent'
  }
}

const regionRisk = [
  { region: 'US-West', stress: 78, risk: 'High' },
  { region: 'EU-North', stress: 25, risk: 'Low' },
  { region: 'India', stress: 85, risk: 'Very High' },
  { region: 'Singapore', stress: 45, risk: 'Medium' },
]

const recentPredictions = [
  { id: 1, workload: 'GPT-4 Inference (1K tokens)', water: '0.52L', carbon: '12g', energy: '0.38 kWh', time: '2 min ago' },
  { id: 2, workload: 'SDXL Image Gen (512x512)', water: '1.8L', carbon: '42g', energy: '1.2 kWh', time: '15 min ago' },
  { id: 3, workload: 'BERT Fine-tuning (10 epochs)', water: '24.5L', carbon: '580g', energy: '18.2 kWh', time: '1 hr ago' },
]

const shiftedStats = [
  { value: '700 ML', label: 'Water per ChatGPT query', icon: Droplets, color: '#00E5CC' },
  { value: '502 T', label: 'CO₂ from AI training yearly', icon: Cloud, color: '#10B981' },
  { value: '10x', label: 'Energy vs. standard search', icon: Zap, color: '#F59E0B' },
]

const shiftedCapabilities = [
  {
    title: 'Measure Energy',
    desc: 'Machine-learning regression estimates IT energy directly from hardware power profiles and utilization.',
    icon: Zap,
    color: '#F59E0B',
  },
  {
    title: 'Calculate Water',
    desc: 'Differentiates direct cooling water consumption and indirect electricity grid water factors.',
    icon: Droplets,
    color: '#00E5CC',
  },
  {
    title: 'Optimize Configurations',
    desc: 'Compares hardware and batch configurations to identify lower-impact alternatives under latency constraints.',
    icon: Sliders,
    color: '#10B981',
  },
  {
    title: 'Visualize Impact',
    desc: 'Interactive breakdowns, WRI Aqueduct water-risk context, and transparent methodology.',
    icon: Activity,
    color: '#8B5CF6',
  },
]

export default function Dashboard() {
  const navigate = useNavigate()
  const { isAuthenticated, user, logout } = useAuth()
  const dashboardRef = useRef<HTMLDivElement>(null)

  const [telemetry, setTelemetry] = useState<{
    requests: number
    energy_kwh: number
    water_l: number
    carbon_kg: number
    runs: Array<{
      id: number
      prompt: string
      tier: string
      model_name: string
      energy_kwh: number
      water_l: number
      carbon_g: number
      created_at: string
    }>
  }>({
    requests: 0,
    energy_kwh: 0,
    water_l: 0,
    carbon_kg: 0,
    runs: [],
  })

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const res = await fetch(apiUrl('/history'))
        if (res.ok) {
          const data = await res.json()
          if (data && data.totals) {
            const kg = (data.totals.carbon_g || 0) / 1000.0
            setTelemetry({
              requests: data.totals.requests || 0,
              energy_kwh: data.totals.energy_kwh || 0,
              water_l: data.totals.water_l || 0,
              carbon_kg: Math.round(kg * 100) / 100,
              runs: data.runs || [],
            })
          }
        }
      } catch (err) {
        console.warn('Telemetry fetch error', err)
      }
    }
    fetchHistory()
    const interval = setInterval(fetchHistory, 4000)
    return () => clearInterval(interval)
  }, [])

  const energyVal = useAnimatedNumber(telemetry.energy_kwh)
  const waterVal = useAnimatedNumber(telemetry.water_l)
  const carbonVal = useAnimatedNumber(telemetry.carbon_kg)
  const predictionsVal = useAnimatedNumber(telemetry.requests)

  const recentList = useMemo<RecentInferenceItem[]>(() => {
    if (telemetry.runs && telemetry.runs.length > 0) {
      return telemetry.runs.slice(-5).reverse().map(r => ({
        id: r.id,
        workload: r.prompt.length > 42 ? r.prompt.slice(0, 42) + '...' : r.prompt,
        water: `${r.water_l >= 1 ? r.water_l.toFixed(2) : r.water_l.toFixed(3)} L`,
        carbon: `${r.carbon_g >= 1000 ? (r.carbon_g / 1000).toFixed(2) + ' kg' : r.carbon_g.toFixed(1) + ' g'}`,
        energy: `${r.energy_kwh >= 1 ? r.energy_kwh.toFixed(2) : r.energy_kwh.toFixed(4)} kWh`,
        time: formatTimeAgo(r.created_at),
      }))
    }
    return recentPredictions
  }, [telemetry.runs])

  // GSAP ScrollTrigger orchestration
  useEffect(() => {
    const ctx = gsap.context(() => {
      // Header entrance
      gsap.fromTo('.gsap-header',
        { opacity: 0, y: -20 },
        { opacity: 1, y: 0, duration: 0.6, ease: 'power3.out' }
      )

      // Main 3D Earth Globe
      gsap.fromTo('.gsap-globe-section',
        { opacity: 0, y: 25 },
        { opacity: 1, y: 0, duration: 0.7, delay: 0.1, ease: 'power3.out' }
      )

      // Metrics Cards
      gsap.fromTo('.gsap-metric-cards',
        { opacity: 0, y: 25 },
        { opacity: 1, y: 0, duration: 0.65, delay: 0.2, ease: 'power2.out' }
      )

      // Impact Panel
      gsap.fromTo('.gsap-impact-panel',
        { opacity: 0, y: 25 },
        {
          opacity: 1, y: 0, duration: 0.7, ease: 'power2.out',
          scrollTrigger: {
            trigger: '.gsap-impact-panel',
            start: 'top 85%',
          }
        }
      )

      // Analytics Charts
      gsap.fromTo('.gsap-analytics',
        { opacity: 0, y: 30 },
        {
          opacity: 1, y: 0, duration: 0.75, ease: 'power3.out',
          scrollTrigger: {
            trigger: '.gsap-analytics',
            start: 'top 85%',
          }
        }
      )

      // Tables Row
      gsap.fromTo('.gsap-tables-row',
        { opacity: 0, y: 30 },
        {
          opacity: 1, y: 0, duration: 0.7, ease: 'power3.out',
          scrollTrigger: {
            trigger: '.gsap-tables-row',
            start: 'top 85%',
          }
        }
      )

      // Shifted Section
      gsap.fromTo('.gsap-shifted',
        { opacity: 0, y: 30 },
        {
          opacity: 1, y: 0, duration: 0.7, ease: 'power3.out',
          scrollTrigger: {
            trigger: '.gsap-shifted',
            start: 'top 85%',
          }
        }
      )
    }, dashboardRef)

    return () => ctx.revert()
  }, [])

  const [activeSubTab, setActiveSubTab] = useState<'Overview' | 'Compute' | 'Data' | 'Models' | 'Infra'>('Overview')

  const scrollToSection = (tab: 'Overview' | 'Compute' | 'Data' | 'Models' | 'Infra') => {
    setActiveSubTab(tab)
    const map: Record<string, string> = {
      Overview: '.gsap-globe-section',
      Compute: '.gsap-metric-cards',
      Data: '.gsap-analytics',
      Models: '.gsap-tables-row',
      Infra: '.gsap-impact-panel',
    }
    const el = document.querySelector(map[tab])
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <div className={styles.page} ref={dashboardRef}>
      {/* 1. WebGL Pixel Space & Atmospheric Earth Horizon */}
      <DashboardBackground />

      <div className={styles.contentWrap}>
        {/* 2. Command Center Header */}
        <header className={`${styles.header} gsap-header`}>
          <div>
            <div className={styles.liveTagRow}>
              <span className={styles.pulseDot} />
              <span className={styles.liveTagText}>ENVIRONMENTAL INTELLIGENCE COMMAND CENTER</span>
            </div>
            <h1 className={styles.title}>System Overview</h1>
            <p className={styles.subtitle}>
              GLOBAL AI COMPUTE FOR PLANETARY &amp; WATER RESOURCE INTELLIGENCE
            </p>
          </div>
          <div className={styles.headerActions}>
            <button className={styles.predictBtn} onClick={() => navigate('/predict')}>
              NEW PREDICTION <ArrowRight size={14} />
            </button>
          </div>
        </header>

        {/* Sub-navigation telemetry pills */}
        <div className={styles.subNavRow}>
          <div className={styles.subNavPills}>
            {(['Overview', 'Compute', 'Data', 'Models', 'Infra'] as const).map(tab => (
              <button
                key={tab}
                type="button"
                onClick={() => scrollToSection(tab)}
                className={`${styles.subNavPill} ${activeSubTab === tab ? styles.subNavPillActive : ''}`}
              >
                {tab}
              </button>
            ))}
          </div>
        </div>

        {/* 3. Main Visual Section: Interactive 3D Earth & Regional Node Inspector */}
        <div className="gsap-globe-section">
          <CommandCenterGlobe />
        </div>

        {/* 4. Specialized Environmental Metric Cards */}
        <div className="gsap-metric-cards">
          <UniqueMetricCards
            energyVal={energyVal}
            waterVal={waterVal}
            carbonVal={carbonVal}
            predictionsVal={predictionsVal}
          />
        </div>

        {/* 5. Interactive Environmental Impact Panel (Energy / Water / Carbon Switcher) */}
        <div className="gsap-impact-panel">
          <InteractiveImpactPanel
            energyVal={telemetry.energy_kwh}
            waterVal={telemetry.water_l}
            carbonVal={telemetry.carbon_kg}
          />
        </div>

        {/* 6. Upgraded Analytics Section with Time-Range Filters & Interactive Donut */}
        <div className="gsap-analytics">
          <AnalyticsSection />
        </div>

        {/* 7. Bottom Tables Row (Regional Water-Stress Risk & Recent Predictions) */}
        <div className={`${styles.bottomRow} gsap-tables-row`}>
          {/* Regional Risk Matrix */}
          <div className={styles.tableCard}>
            <div className={styles.tableCardHeader}>
              <div className={styles.tableTitleLeft}>
                <Globe size={18} color="#00E5D4" />
                <h3 className={styles.cardTitle}>Regional Basin Water-Stress Risk</h3>
              </div>
              <span className={styles.tableSourceBadge}>WRI Aqueduct 4.0</span>
            </div>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Region</th>
                  <th>Basin Stress Level</th>
                  <th>Risk Tier</th>
                </tr>
              </thead>
              <tbody>
                {regionRisk.map((r, i) => (
                  <tr key={i}>
                    <td className={styles.regionName}>{r.region}</td>
                    <td>
                      <div className={styles.barContainer}>
                        <div
                          className={styles.barFill}
                          style={{
                            width: `${r.stress}%`,
                            background: r.stress > 70 ? '#EF4444' : r.stress > 40 ? '#F59E0B' : '#10B981'
                          }}
                        />
                        <span className={styles.barText}>{r.stress}%</span>
                      </div>
                    </td>
                    <td>
                      <span
                        className={`${styles.riskBadge} ${
                          r.risk === 'Very High' ? styles.riskVeryHigh :
                          r.risk === 'High' ? styles.riskHigh :
                          r.risk === 'Medium' ? styles.riskMed : styles.riskLow
                        }`}
                      >
                        {r.risk}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Recent Workload Predictions */}
          <div className={styles.tableCard}>
            <div className={styles.tableCardHeader}>
              <div className={styles.tableTitleLeft}>
                <Activity size={18} color="#A78BFA" />
                <h3 className={styles.cardTitle}>Recent Workload Inferences</h3>
              </div>
              <span className={styles.tableSourceBadge}>Telemetry Feed</span>
            </div>
            <div className={styles.predList}>
              {recentList.map((p: RecentInferenceItem) => (
                <div key={p.id} className={styles.predItem}>
                  <div className={styles.predLeft}>
                    <p className={styles.predWorkload}>{p.workload}</p>
                    <span className={styles.predTime}>{p.time}</span>
                  </div>
                  <div className={styles.predMetrics}>
                    <span><Droplets size={12} color="#00E5CC" /> {p.water}</span>
                    <span><Cloud size={12} color="#10B981" /> {p.carbon}</span>
                    <span><Zap size={12} color="#F59E0B" /> {p.energy}</span>
                  </div>
                </div>
              ))}
            </div>
            <button className={styles.viewAllBtn} onClick={() => navigate('/predict')}>
              Launch full prediction model <ArrowRight size={14} />
            </button>
          </div>
        </div>

        {/* 8. Transferred Sections from Original Landing Page */}
        <section className={`${styles.shiftedContainer} gsap-shifted`}>
          <div className={styles.shiftedHeader}>
            <div>
              <h2 className={styles.shiftedTitle}>The Invisible Cost of Intelligence</h2>
              <p className={styles.shiftedSub}>
                Every AI interaction has an environmental footprint you can't see — but can measure.
              </p>
            </div>
          </div>

          <div className={styles.shiftedStatsGrid}>
            {shiftedStats.map((stat, i) => {
              const Icon = stat.icon
              return (
                <div key={i} className={styles.shiftedStatCard}>
                  <div className={styles.shiftedStatIcon} style={{ color: stat.color, background: stat.color + '14' }}>
                    <Icon size={22} />
                  </div>
                  <div className={styles.shiftedStatValue} style={{ color: stat.color }}>
                    {stat.value}
                  </div>
                  <p className={styles.shiftedStatLabel}>{stat.label}</p>
                </div>
              )
            })}
          </div>

          <div className={styles.capabilitiesHeader}>
            <h3 className={styles.capabilitiesTitle}>What AquaCompute Does</h3>
            <p className={styles.capabilitiesSub}>
              Comprehensive intelligence pipeline: from hardware telemetry to regional water factors.
            </p>
          </div>

          <div className={styles.capabilitiesGrid}>
            {shiftedCapabilities.map((cap, i) => {
              const Icon = cap.icon
              return (
                <div key={i} className={styles.capCard}>
                  <div
                    className={styles.capIcon}
                    style={{
                      color: cap.color,
                      background: `${cap.color}14`,
                      borderColor: `${cap.color}35`,
                    }}
                  >
                    <Icon size={20} />
                  </div>
                  <h4 className={styles.capTitle}>{cap.title}</h4>
                  <p className={styles.capDesc}>{cap.desc}</p>
                </div>
              )
            })}
          </div>

          <div className={styles.shiftedActionRow}>
            <button className={styles.primaryActionBtn} onClick={() => navigate('/predict')}>
              <Cpu size={18} />
              <span>Start Predicting</span>
              <ArrowRight size={16} />
            </button>

            {!isAuthenticated ? (
              <button className={styles.secondaryActionBtn} onClick={() => navigate('/login')}>
                <LogIn size={18} />
                <span>Sign In to Account</span>
              </button>
            ) : (
              <div className={styles.signedInGroup}>
                <div className={styles.signedInBadge}>
                  <CheckCircle2 size={16} />
                  <span>Signed in as <strong>{user?.name || 'Aqua User'}</strong></span>
                </div>
                <button
                  className={styles.dashboardLogoutBtn}
                  onClick={() => {
                    logout()
                    navigate('/login')
                  }}
                  title="Sign Out"
                >
                  <LogOut size={15} />
                  <span>Log Out</span>
                </button>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
