import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Droplets, Cloud, Zap, Cpu, Calendar,
  Award, Target, Settings, ChevronRight, BarChart3,
  Sprout, ShieldCheck, Check, Lock, LogOut
} from 'lucide-react'
import {
  AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts'
import { useAuth } from '../context/AuthContext'
import { apiUrl } from '../config/api'
import DashboardBackground from '../components/DashboardBackground/DashboardBackground'
import styles from './ProfilePage.module.css'

/* ── Animated ring ── */
function ProgressRing({ value, max, color, size = 120, stroke = 8 }: {
  value: number; max: number; color: string; label?: string; size?: number; stroke?: number
}) {
  const radius = (size - stroke) / 2
  const circumference = 2 * Math.PI * radius
  const [offset, setOffset] = useState(circumference)
  const ratio = max > 0 ? Math.min(1, Math.max(0, value / max)) : 0

  useEffect(() => {
    const timer = setTimeout(() => {
      setOffset(circumference - ratio * circumference)
    }, 400)
    return () => clearTimeout(timer)
  }, [ratio, circumference])

  return (
    <div className={styles.ring} style={{ width: size, height: size }}>
      <svg width={size} height={size}>
        <circle
          cx={size / 2} cy={size / 2} r={radius}
          fill="none" stroke="var(--border)" strokeWidth={stroke}
        />
        <circle
          cx={size / 2} cy={size / 2} r={radius}
          fill="none" stroke={color} strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          style={{ transition: 'stroke-dashoffset 1.5s cubic-bezier(0.16, 1, 0.3, 1)' }}
        />
      </svg>
      <div className={styles.ringCenter}>
        <span className={styles.ringValue} style={{ color }}>{Math.round(ratio * 100)}%</span>
      </div>
    </div>
  )
}

/* Monthly budget & quota constants */
const WATER_BUDGET_L = 500
const CARBON_BUDGET_KG = 100
const TOKEN_BUDGET = 500_000

interface HistoryRun {
  id?: number
  tier: string
  model_name: string
  input_tokens: number
  output_tokens: number
  energy_kwh: number
  water_l: number
  carbon_g: number
  created_at: string
}

export default function ProfilePage() {
  const navigate = useNavigate()
  const { user, token, logout } = useAuth()
  const [runs, setRuns] = useState<HistoryRun[]>([])
  const [loading, setLoading] = useState(true)
  const [historyError, setHistoryError] = useState<string | null>(null)

  const fetchRuns = useCallback(async () => {
    if (!token) {
      setRuns([])
      setHistoryError(null)
      setLoading(false)
      return
    }
    try {
      const res = await fetch(apiUrl('/api/history'), {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) {
        throw new Error(`HTTP ${res.status}`)
      }
      const data = await res.json()
      const allRuns: HistoryRun[] = Array.isArray(data?.runs) ? data.runs : []
      setRuns(allRuns.filter(r => r.tier !== 'benchmark_node'))
      setHistoryError(null)
    } catch {
      setHistoryError('Unable to load saved runs.')
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    fetchRuns()
    const intervalId = window.setInterval(fetchRuns, 30_000)
    const handleFocus = () => {
      fetchRuns()
    }
    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        fetchRuns()
      }
    }
    window.addEventListener('focus', handleFocus)
    document.addEventListener('visibilitychange', handleVisibility)
    return () => {
      window.clearInterval(intervalId)
      window.removeEventListener('focus', handleFocus)
      document.removeEventListener('visibilitychange', handleVisibility)
    }
  }, [fetchRuns])

  const totalWaterL = useMemo(
    () => runs.reduce((sum, r) => sum + (Number(r.water_l) || 0), 0),
    [runs]
  )
  const totalCarbonKg = useMemo(
    () => runs.reduce((sum, r) => sum + (Number(r.carbon_g) || 0), 0) / 1000,
    [runs]
  )
  const totalTokens = useMemo(
    () => runs.reduce((sum, r) => sum + (Number(r.input_tokens) || 0) + (Number(r.output_tokens) || 0), 0),
    [runs]
  )

  const weeklyUsage = useMemo(() => {
    const now = new Date()
    const buckets = new Map<string, { day: string; water: number; carbon: number }>()
    for (let i = 6; i >= 0; i -= 1) {
      const d = new Date(now)
      d.setDate(now.getDate() - i)
      const key = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`
      buckets.set(key, {
        day: d.toLocaleDateString('en-US', { weekday: 'short' }),
        water: 0,
        carbon: 0,
      })
    }
    for (const r of runs) {
      const dt = new Date(r.created_at)
      if (Number.isNaN(dt.getTime())) continue
      const key = `${dt.getFullYear()}-${dt.getMonth()}-${dt.getDate()}`
      const entry = buckets.get(key)
      if (entry) {
        entry.water += Number(r.water_l) || 0
        entry.carbon += (Number(r.carbon_g) || 0) / 1000
      }
    }
    return Array.from(buckets.values()).map(b => ({
      day: b.day,
      water: Math.round(b.water * 1000) / 1000,
      carbon: Math.round(b.carbon * 10000) / 10000,
    }))
  }, [runs])

  const monthlyTokens = useMemo(() => {
    const buckets = new Map<string, { month: string; input: number; output: number }>()
    for (const r of runs) {
      const dt = new Date(r.created_at)
      if (Number.isNaN(dt.getTime())) continue
      const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}`
      const label = dt.toLocaleDateString('en-US', { month: 'short', year: '2-digit' })
      const existing = buckets.get(key) || { month: label, input: 0, output: 0 }
      existing.input += Number(r.input_tokens) || 0
      existing.output += Number(r.output_tokens) || 0
      buckets.set(key, existing)
    }
    return Array.from(buckets.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([, val]) => val)
  }, [runs])

  const achievements = useMemo(() => [
    { name: 'First Prediction', desc: 'Ran your first workload prediction', icon: Target, color: '#00E5CC', earned: runs.length >= 1 },
    { name: 'Green Optimizer', desc: 'Reduced water usage by 20%', icon: Sprout, color: '#00D6A0', earned: false },
    { name: 'Data Explorer', desc: 'Compared 10+ configurations', icon: BarChart3, color: '#38BDF8', earned: runs.length >= 10 },
    { name: 'Carbon Neutral', desc: 'Offset your monthly carbon', icon: ShieldCheck, color: '#F59E0B', earned: false },
  ], [runs.length])

  const item = {
    hidden: { opacity: 0, y: 24 },
    show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.16, 1, 0.3, 1] as const } }
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className={styles.page}>
      <DashboardBackground />
      <div className={styles.contentWrap}>
      {/* Profile Header */}
      <motion.div
        className={styles.profileHeader}
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
      >
        <div className={styles.headerBg} />
        <div className={styles.headerContent}>
          <div className={styles.avatarSection}>
            <div className={styles.avatar}>
              {user?.avatar_url ? (
                <img
                  src={user.avatar_url}
                  alt={user.name}
                  style={{ width: '100%', height: '100%', borderRadius: '50%', objectFit: 'cover' }}
                />
              ) : (
                <span>{(user?.name || 'AQ').slice(0, 2).toUpperCase()}</span>
              )}
            </div>
            <div className={styles.userInfo}>
              <h1 className={styles.userName}>{user?.name || '—'}</h1>
              <p className={styles.userEmail}>{user?.email || '—'}</p>
              <div className={styles.badges}>
                <span className={styles.badge}>
                  <Award size={12} /> {user?.provider ? `${user.provider.toUpperCase()} AUTH` : '—'}
                </span>
                <span className={styles.badge}>
                  <Calendar size={12} /> Joined {user?.created_at ? new Date(user.created_at).toLocaleDateString('en-US', { month: 'short', year: 'numeric' }) : '—'}
                </span>
              </div>
            </div>
          </div>
          <div className={styles.headerBtns}>
            <button className={styles.settingsBtn}>
              <Settings size={16} /> Settings
            </button>
            <button
              className={styles.logoutBtn}
              onClick={handleLogout}
              title="Sign Out"
            >
              <LogOut size={16} /> Log Out
            </button>
          </div>
        </div>
      </motion.div>

      {/* Consumption Overview */}
      <div className={styles.section}>
        <div className={styles.sectionTagRow}>
          <span className={styles.sectionDot} />
          <h2 className={styles.sectionTitle}>Your Environmental Footprint</h2>
        </div>
        <p className={styles.sectionSub}>
          {loading
            ? 'Loading your saved runs...'
            : historyError
              ? historyError
              : runs.length === 0
                ? 'No runs yet. Run a prediction in the Prediction Engine'
                : `Cumulative AI infrastructure impact across ${runs.length} saved run${runs.length === 1 ? '' : 's'}.`}
        </p>

        <div className={styles.ringsRow}>
          <motion.div className={styles.ringCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
            <div className={styles.ringDetail}>
              <span className={styles.ringTopLabel} style={{ color: '#00E5CC' }}>
                <Droplets size={14} /> WATER
              </span>
              <span className={styles.ringBig}>
                {loading ? '—' : `${totalWaterL === 0 ? '0' : totalWaterL.toFixed(2).replace(/\.?0+$/, '')} L`}
              </span>
              <span className={styles.ringSmall}>of {WATER_BUDGET_L} L budget</span>
              <span className={styles.ringTrend} style={{ color: '#10B981' }}>
                <Droplets size={14} /> {loading ? 'Loading...' : `${runs.length} saved run${runs.length === 1 ? '' : 's'}`}
              </span>
            </div>
            <ProgressRing value={totalWaterL} max={WATER_BUDGET_L} color="#00E5CC" label="Water" size={116} stroke={9} />
            <svg className={styles.cardWave} viewBox="0 0 300 48" preserveAspectRatio="none">
              <path d="M0,30 Q75,8 150,28 T300,18" fill="none" stroke="rgba(0, 229, 204, 0.4)" strokeWidth="1.5" />
              <path d="M0,30 Q75,8 150,28 T300,18 L300,48 L0,48 Z" fill="rgba(0, 229, 204, 0.08)" />
            </svg>
          </motion.div>

          <motion.div className={styles.ringCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
            <div className={styles.ringDetail}>
              <span className={styles.ringTopLabel} style={{ color: '#10B981' }}>
                <Sprout size={14} /> CARBON
              </span>
              <span className={styles.ringBig}>
                {loading ? '—' : `${totalCarbonKg === 0 ? '0' : totalCarbonKg.toFixed(3).replace(/\.?0+$/, '')} kg CO₂`}
              </span>
              <span className={styles.ringSmall}>of {CARBON_BUDGET_KG} kg budget</span>
              <span className={styles.ringTrend} style={{ color: '#10B981' }}>
                <Sprout size={14} /> {loading ? 'Loading...' : `${Math.min(100, Math.round((totalCarbonKg / CARBON_BUDGET_KG) * 100))}% of budget`}
              </span>
            </div>
            <ProgressRing value={totalCarbonKg} max={CARBON_BUDGET_KG} color="#10B981" label="Carbon" size={116} stroke={9} />
            <svg className={styles.cardWave} viewBox="0 0 300 48" preserveAspectRatio="none">
              <path d="M0,34 Q85,12 165,30 T300,14" fill="none" stroke="rgba(16, 185, 129, 0.4)" strokeWidth="1.5" />
              <path d="M0,34 Q85,12 165,30 T300,14 L300,48 L0,48 Z" fill="rgba(16, 185, 129, 0.08)" />
            </svg>
          </motion.div>

          <motion.div className={styles.ringCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
            <div className={styles.ringDetail}>
              <span className={styles.ringTopLabel} style={{ color: '#8B5CF6' }}>
                <Cpu size={14} /> TOKENS
              </span>
              <span className={styles.ringBig}>
                {loading
                  ? '—'
                  : totalTokens >= 1000
                    ? `${(totalTokens / 1000).toFixed(1).replace(/\.0$/, '')}K tokens`
                    : `${totalTokens.toLocaleString()} tokens`}
              </span>
              <span className={styles.ringSmall}>of 500K monthly quota</span>
              <span className={styles.ringTrend} style={{ color: '#F59E0B' }}>
                <Cpu size={14} /> {loading ? 'Loading...' : `${Math.min(100, Math.round((totalTokens / TOKEN_BUDGET) * 100))}% utilized`}
              </span>
            </div>
            <ProgressRing value={totalTokens} max={TOKEN_BUDGET} color="#8B5CF6" label="Tokens" size={116} stroke={9} />
            <svg className={styles.cardWave} viewBox="0 0 300 48" preserveAspectRatio="none">
              <path d="M0,26 Q90,42 180,20 T300,26" fill="none" stroke="rgba(139, 92, 246, 0.4)" strokeWidth="1.5" />
              <path d="M0,26 Q90,42 180,20 T300,26 L300,48 L0,48 Z" fill="rgba(139, 92, 246, 0.08)" />
            </svg>
          </motion.div>
        </div>
      </div>

      {/* Charts */}
      <div className={styles.chartsRow}>
        <motion.div className={styles.chartCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
          <h3 className={styles.cardTitle}>
            <Droplets size={16} /> Weekly Water & Carbon Usage
          </h3>
          {loading ? (
            <div style={{ height: 260, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#94A3B8', fontSize: '0.9rem' }}>
              Loading weekly usage...
            </div>
          ) : runs.length === 0 ? (
            <div style={{ height: 260, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#94A3B8', fontSize: '0.9rem', textAlign: 'center' }}>
              No runs yet. Run a prediction in the Prediction Engine
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <AreaChart data={weeklyUsage}>
                <defs>
                  <linearGradient id="profWaterGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#00E5CC" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#00E5CC" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="profCarbonGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10B981" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#10B981" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="day" stroke="#64748B" fontSize={12} />
                <YAxis stroke="#64748B" fontSize={12} />
                <Tooltip
                  contentStyle={{ background: '#0D1530', border: '1px solid #1E293B', borderRadius: '8px', color: '#F0F4FC', fontSize: '0.85rem' }}
                />
                <Area type="monotone" dataKey="water" stroke="#00E5CC" fill="url(#profWaterGrad)" strokeWidth={2} name="Water (L)" />
                <Area type="monotone" dataKey="carbon" stroke="#10B981" fill="url(#profCarbonGrad)" strokeWidth={2} name="Carbon (kg)" />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </motion.div>

        <motion.div className={styles.chartCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
          <h3 className={styles.cardTitle}>
            <BarChart3 size={16} /> Monthly AI Token Usage
          </h3>
          {loading ? (
            <div style={{ height: 260, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#94A3B8', fontSize: '0.9rem' }}>
              Loading token usage...
            </div>
          ) : monthlyTokens.length === 0 ? (
            <div style={{ height: 260, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#94A3B8', fontSize: '0.9rem', textAlign: 'center' }}>
              No runs yet. Run a prediction in the Prediction Engine
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={monthlyTokens}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="month" stroke="#64748B" fontSize={12} />
                <YAxis stroke="#64748B" fontSize={12} tickFormatter={(v: number) => (v >= 1000 ? `${v / 1000}K` : String(v))} />
                <Tooltip
                  contentStyle={{ background: '#0D1530', border: '1px solid #1E293B', borderRadius: '8px', color: '#F0F4FC', fontSize: '0.85rem' }}
                  formatter={(value: unknown) => [Number(value || 0).toLocaleString(), '']}
                />
                <Bar dataKey="input" fill="#8B5CF6" radius={[4, 4, 0, 0]} name="Input Tokens" />
                <Bar dataKey="output" fill="#3B82F6" radius={[4, 4, 0, 0]} name="Output Tokens" />
              </BarChart>
            </ResponsiveContainer>
          )}
        </motion.div>
      </div>

      {/* Achievements + Quick Stats */}
      <div className={styles.bottomRow}>
        <motion.div className={styles.achievementCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
          <h3 className={styles.cardTitle}>
            <Award size={16} /> Achievements
          </h3>
          <div className={styles.achievementList}>
            {achievements.map((a, i) => {
              const Icon = a.icon
              return (
                <div key={i} className={`${styles.achievementItem} ${a.earned ? styles.earned : styles.locked}`}>
                  <div className={styles.achievementTop}>
                    <div
                      className={styles.achievementIcon}
                      style={{
                        color: a.color,
                        background: `${a.color}14`,
                        borderColor: `${a.color}35`,
                      }}
                    >
                      <Icon size={18} />
                    </div>
                    {a.earned ? (
                      <span className={styles.checkmark}>
                        <Check size={15} />
                      </span>
                    ) : (
                      <span className={styles.lockIcon}>
                        <Lock size={14} />
                      </span>
                    )}
                  </div>
                  <div className={styles.achievementText}>
                    <span className={styles.achievementName}>{a.name}</span>
                    <span className={styles.achievementDesc}>{a.desc}</span>
                  </div>
                </div>
              )
            })}
          </div>
        </motion.div>

        <motion.div className={styles.quickStats} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
          <h3 className={styles.cardTitle}>
            <Target size={16} /> Quick Stats
          </h3>
          {[
            { label: 'Total predictions', value: loading ? '—' : String(runs.length), icon: Cpu },
            { label: 'Water saved via optimization', value: '—', icon: Droplets },
            { label: 'Carbon offset potential', value: '—', icon: Cloud },
            { label: 'Energy efficiency score', value: '—', icon: Zap },
            { label: 'Configurations compared', value: loading ? '—' : String(new Set(runs.map(r => r.model_name).filter(Boolean)).size), icon: BarChart3 },
          ].map((s, i) => {
            const Icon = s.icon
            return (
              <div key={i} className={styles.quickStatItem}>
                <Icon size={16} className={styles.quickStatIcon} />
                <span className={styles.quickStatLabel}>{s.label}</span>
                <span className={styles.quickStatValue}>{s.value}</span>
                <ChevronRight size={14} className={styles.quickStatArrow} />
              </div>
            )
          })}
        </motion.div>
      </div>
      </div>
    </div>
  )
}
