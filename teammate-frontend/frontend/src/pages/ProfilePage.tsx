import { useEffect, useState, useCallback, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Droplets, Cloud, Zap, Cpu, TrendingDown, TrendingUp, Calendar,
  Award, Target, Settings, ChevronRight, BarChart3,
  Sprout, ShieldCheck, Check, Lock, LogOut, RotateCcw, Info
} from 'lucide-react'
import {
  AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts'
import { useAuth } from '../context/AuthContext'
import { apiUrl } from '../config/api'
import DashboardBackground from '../components/DashboardBackground/DashboardBackground'
import styles from './ProfilePage.module.css'

/* ── Types ── */
interface FootprintMetrics {
  current_month_l: number
  total_l: number
  budget_l: number
  budget_consumed_percent: number
  remaining_l: number
  previous_month_l: number
  trend_text: string
  is_reduced: boolean
}

interface CarbonMetrics {
  current_month_kg: number
  total_kg: number
  budget_kg: number
  budget_consumed_percent: number
  remaining_kg: number
  previous_month_kg: number
  trend_text: string
  is_reduced: boolean
}

interface TokenMetrics {
  current_month_tokens: number
  input_tokens: number
  output_tokens: number
  total_tokens: number
  monthly_quota: number
  quota_consumed_percent: number
  remaining_quota: number
  previous_month_tokens: number
  trend_text: string
}

interface WeeklyUsageItem {
  day: string
  date: string
  water: number
  carbon: number
  tokens: number
}

interface MonthlyTokenItem {
  month: string
  month_key: string
  input: number
  output: number
  total: number
}

interface QuickStats {
  total_predictions: number
  total_chats: number
  total_computations: number
  water_saved_l: string
  carbon_offset_kg: string
  energy_efficiency_score: string
  configurations_compared: number
}

interface AnalyticsSummaryResponse {
  footprint: {
    water: FootprintMetrics
    carbon: CarbonMetrics
    tokens: TokenMetrics
    totals: {
      total_computations: number
      total_predictions: number
      total_chats: number
    }
  }
  weekly_usage: WeeklyUsageItem[]
  monthly_tokens: MonthlyTokenItem[]
  token_summary: {
    total_tokens: number
    input_tokens: number
    output_tokens: number
    quota: number
    remaining: number
    percent_used: number
  }
  stats: QuickStats
  meta: {
    has_data: boolean
    timestamp: string
  }
}

/* ── Token Formatter ── */
function formatTokens(num: number): string {
  if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(1)}M`
  if (num >= 1_000) return `${Math.round(num / 1_000)}K`
  return num.toString()
}

/* ── Animated Circular Progress Ring ── */
function ProgressRing({ value, max, color, size = 116, stroke = 9 }: {
  value: number; max: number; color: string; label?: string; size?: number; stroke?: number
}) {
  const safeMax = max > 0 ? max : 1
  const safeVal = Math.max(0, value)
  const pct = Math.min(100, Math.round((safeVal / safeMax) * 100))
  const radius = (size - stroke) / 2
  const circumference = 2 * Math.PI * radius
  const [offset, setOffset] = useState(circumference)

  useEffect(() => {
    const timer = setTimeout(() => {
      setOffset(circumference - (Math.min(1, safeVal / safeMax)) * circumference)
    }, 350)
    return () => clearTimeout(timer)
  }, [safeVal, safeMax, circumference])

  return (
    <div className={styles.ring} style={{ width: size, height: size }}>
      <svg width={size} height={size}>
        <circle
          cx={size / 2} cy={size / 2} r={radius}
          fill="none" stroke="rgba(255, 255, 255, 0.08)" strokeWidth={stroke}
        />
        <circle
          cx={size / 2} cy={size / 2} r={radius}
          fill="none" stroke={color} strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          style={{ transition: 'stroke-dashoffset 1.4s cubic-bezier(0.16, 1, 0.3, 1)' }}
        />
      </svg>
      <div className={styles.ringCenter}>
        <span className={styles.ringValue} style={{ color }}>{pct}%</span>
      </div>
    </div>
  )
}

export default function ProfilePage() {
  const navigate = useNavigate()
  const { user, token, logout } = useAuth()

  const [summary, setSummary] = useState<AnalyticsSummaryResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)
  const isMountedRef = useRef<boolean>(true)

  const item = {
    hidden: { opacity: 0, y: 24 },
    show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: [0.16, 1, 0.3, 1] as const } }
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  /* ── Fetch Real Database Analytics ── */
  const fetchAnalytics = useCallback(async (isManualRefresh = false) => {
    if (!token) return
    if (isManualRefresh) setIsRefreshing(true)
    setError(null)

    try {
      const res = await fetch(apiUrl('/api/analytics/summary'), {
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
      })

      if (!res.ok) {
        if (res.status === 401) {
          logout()
          navigate('/login')
          return
        }
        throw new Error(`Analytics service returned HTTP ${res.status}`)
      }

      const data: AnalyticsSummaryResponse = await res.json()
      if (isMountedRef.current) {
        setSummary(data)
      }
    } catch (err) {
      if (isMountedRef.current) {
        console.error('Failed to load authentic environmental analytics:', err)
        setError('Could not refresh footprint metrics. Please check your network or try again.')
      }
    } finally {
      if (isMountedRef.current) {
        setLoading(false)
        if (isManualRefresh) setIsRefreshing(false)
      }
    }
  }, [token, logout, navigate])

  /* ── Mount, Event Listeners, and Polling ── */
  useEffect(() => {
    isMountedRef.current = true
    fetchAnalytics()

    // Automatic real-time refresh whenever any AI computation finishes
    const handleUsageUpdated = () => {
      fetchAnalytics()
    }
    window.addEventListener('aquacompute:usage_updated', handleUsageUpdated)
    window.addEventListener('focus', handleUsageUpdated)

    // Polling interval every 30 seconds while the Profile dashboard is active
    const intervalId = setInterval(() => {
      fetchAnalytics()
    }, 30000)

    return () => {
      isMountedRef.current = false
      window.removeEventListener('aquacompute:usage_updated', handleUsageUpdated)
      window.removeEventListener('focus', handleUsageUpdated)
      clearInterval(intervalId)
    }
  }, [fetchAnalytics])

  /* ── Dynamic Achievements Based on Recorded Events ── */
  const dynamicAchievements = [
    {
      name: 'First Prediction',
      desc: 'Ran your first workload prediction',
      icon: Target,
      color: '#00E5CC',
      earned: (summary?.stats?.total_predictions ?? 0) > 0,
    },
    {
      name: 'Green Optimizer',
      desc: 'Reduced environmental footprint vs last month',
      icon: Sprout,
      color: '#00D6A0',
      earned: (summary?.footprint?.water?.is_reduced ?? false) && (summary?.stats?.total_computations ?? 0) > 0,
    },
    {
      name: 'Data Explorer',
      desc: 'Compared 3+ configurations or simulations',
      icon: BarChart3,
      color: '#38BDF8',
      earned: (summary?.stats?.configurations_compared ?? 0) >= 3,
    },
    {
      name: 'Carbon Steward',
      desc: 'Maintained carbon emissions within budget',
      icon: ShieldCheck,
      color: '#F59E0B',
      earned: (summary?.footprint?.carbon?.budget_consumed_percent ?? 0) <= 100 && (summary?.stats?.total_computations ?? 0) > 0,
    },
  ]

  const waterMetrics = summary?.footprint?.water
  const carbonMetrics = summary?.footprint?.carbon
  const tokenMetrics = summary?.footprint?.tokens
  const weeklyUsage = summary?.weekly_usage ?? []
  const monthlyTokens = summary?.monthly_tokens ?? []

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
                <h1 className={styles.userName}>{user?.name || 'Aqua User'}</h1>
                <p className={styles.userEmail}>{user?.email || 'user@aquacompute.dev'}</p>
                <div className={styles.badges}>
                  <span className={styles.badge}>
                    <Award size={12} /> {user?.provider ? `${user.provider.toUpperCase()} AUTH` : 'MEMBER'}
                  </span>
                  <span className={styles.badge}>
                    <Calendar size={12} /> Joined {user?.created_at ? new Date(user.created_at).toLocaleDateString('en-US', { month: 'short', year: 'numeric' }) : 'Nov 2026'}
                  </span>
                </div>
              </div>
            </div>
            <div className={styles.headerBtns}>
              <button
                className={styles.refreshBtn}
                onClick={() => fetchAnalytics(true)}
                disabled={isRefreshing}
                title="Synchronize live usage metrics"
              >
                <RotateCcw size={14} className={isRefreshing ? styles.spinning : ''} />
                <span>{isRefreshing ? 'Syncing...' : 'Live Sync'}</span>
              </button>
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

        {/* Optional Error Alert */}
        {error && (
          <div className={styles.errorBanner} role="alert">
            <span>{error}</span>
            <button className={styles.retryBtn} onClick={() => fetchAnalytics(true)}>Retry</button>
          </div>
        )}

        {/* Empty State Banner if New User with 0 Computations */}
        {!loading && summary && !summary.meta.has_data && (
          <div className={styles.emptyBanner}>
            <Info size={18} className={styles.emptyBannerIcon} />
            <div>
              <strong>No AI computations recorded yet this month.</strong> Run a simulation in <strong>Predict</strong> or ask a question in <strong>AI Console</strong> to start measuring your real-time environmental footprint.
            </div>
          </div>
        )}

        {/* Consumption Overview */}
        <div className={styles.section}>
          <div className={styles.sectionTagRow}>
            <span className={styles.sectionDot} />
            <h2 className={styles.sectionTitle}>Your Environmental Footprint</h2>
          </div>
          <p className={styles.sectionSub}>Cumulative AI infrastructure impact and resource consumption this month.</p>

          <div className={styles.ringsRow}>
            {/* WATER CARD */}
            <motion.div className={styles.ringCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
              {loading && !summary ? (
                <div style={{ width: '100%', height: 116 }} className={styles.skeletonPulse} />
              ) : (
                <>
                  <div className={styles.ringDetail}>
                    <span className={styles.ringTopLabel} style={{ color: '#00E5CC' }}>
                      <Droplets size={14} /> WATER
                    </span>
                    <span className={styles.ringBig}>
                      {waterMetrics ? `${waterMetrics.current_month_l.toLocaleString()} L` : '0 L'}
                    </span>
                    <span className={styles.ringSmall}>
                      of {waterMetrics ? waterMetrics.budget_l.toLocaleString() : '500'} L budget
                    </span>
                    <span
                      className={styles.ringTrend}
                      style={{ color: waterMetrics?.is_reduced ? '#10B981' : '#F59E0B' }}
                    >
                      {waterMetrics?.is_reduced ? <TrendingDown size={14} /> : <TrendingUp size={14} />}
                      {waterMetrics?.trend_text || 'First month of tracking'}
                    </span>
                  </div>
                  <ProgressRing
                    value={waterMetrics?.current_month_l || 0}
                    max={waterMetrics?.budget_l || 500}
                    color="#00E5CC"
                    label="Water"
                    size={116}
                    stroke={9}
                  />
                  <svg className={styles.cardWave} viewBox="0 0 300 48" preserveAspectRatio="none">
                    <path d="M0,30 Q75,8 150,28 T300,18" fill="none" stroke="rgba(0, 229, 204, 0.4)" strokeWidth="1.5" />
                    <path d="M0,30 Q75,8 150,28 T300,18 L300,48 L0,48 Z" fill="rgba(0, 229, 204, 0.08)" />
                  </svg>
                </>
              )}
            </motion.div>

            {/* CARBON CARD */}
            <motion.div className={styles.ringCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
              {loading && !summary ? (
                <div style={{ width: '100%', height: 116 }} className={styles.skeletonPulse} />
              ) : (
                <>
                  <div className={styles.ringDetail}>
                    <span className={styles.ringTopLabel} style={{ color: '#10B981' }}>
                      <Sprout size={14} /> CARBON
                    </span>
                    <span className={styles.ringBig}>
                      {carbonMetrics ? `${carbonMetrics.current_month_kg.toLocaleString()} kg CO₂` : '0 kg CO₂'}
                    </span>
                    <span className={styles.ringSmall}>
                      of {carbonMetrics ? carbonMetrics.budget_kg.toLocaleString() : '100'} kg budget
                    </span>
                    <span
                      className={styles.ringTrend}
                      style={{ color: carbonMetrics?.is_reduced ? '#10B981' : '#F59E0B' }}
                    >
                      {carbonMetrics?.is_reduced ? <TrendingDown size={14} /> : <TrendingUp size={14} />}
                      {carbonMetrics?.trend_text || 'First month of tracking'}
                    </span>
                  </div>
                  <ProgressRing
                    value={carbonMetrics?.current_month_kg || 0}
                    max={carbonMetrics?.budget_kg || 100}
                    color="#10B981"
                    label="Carbon"
                    size={116}
                    stroke={9}
                  />
                  <svg className={styles.cardWave} viewBox="0 0 300 48" preserveAspectRatio="none">
                    <path d="M0,34 Q85,12 165,30 T300,14" fill="none" stroke="rgba(16, 185, 129, 0.4)" strokeWidth="1.5" />
                    <path d="M0,34 Q85,12 165,30 T300,14 L300,48 L0,48 Z" fill="rgba(16, 185, 129, 0.08)" />
                  </svg>
                </>
              )}
            </motion.div>

            {/* TOKENS CARD */}
            <motion.div className={styles.ringCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
              {loading && !summary ? (
                <div style={{ width: '100%', height: 116 }} className={styles.skeletonPulse} />
              ) : (
                <>
                  <div className={styles.ringDetail}>
                    <span className={styles.ringTopLabel} style={{ color: '#8B5CF6' }}>
                      <Cpu size={14} /> TOKENS
                    </span>
                    <span className={styles.ringBig}>
                      {tokenMetrics ? `${formatTokens(tokenMetrics.current_month_tokens)} tokens` : '0 tokens'}
                    </span>
                    <span className={styles.ringSmall}>
                      of {tokenMetrics ? formatTokens(tokenMetrics.monthly_quota) : '500K'} monthly quota
                    </span>
                    <span className={styles.ringTrend} style={{ color: '#8B5CF6' }}>
                      <Cpu size={14} /> {tokenMetrics?.trend_text || '0% utilized'}
                    </span>
                  </div>
                  <ProgressRing
                    value={tokenMetrics?.current_month_tokens || 0}
                    max={tokenMetrics?.monthly_quota || 500000}
                    color="#8B5CF6"
                    label="Tokens"
                    size={116}
                    stroke={9}
                  />
                  <svg className={styles.cardWave} viewBox="0 0 300 48" preserveAspectRatio="none">
                    <path d="M0,26 Q90,42 180,20 T300,26" fill="none" stroke="rgba(139, 92, 246, 0.4)" strokeWidth="1.5" />
                    <path d="M0,26 Q90,42 180,20 T300,26 L300,48 L0,48 Z" fill="rgba(139, 92, 246, 0.08)" />
                  </svg>
                </>
              )}
            </motion.div>
          </div>
        </div>

        {/* Charts */}
        <div className={styles.chartsRow}>
          {/* WEEKLY WATER & CARBON USAGE CHART */}
          <motion.div className={styles.chartCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
            <h3 className={styles.cardTitle}>
              <Droplets size={16} /> Weekly Water & Carbon Usage
            </h3>
            {loading && !summary ? (
              <div style={{ width: '100%', height: 260 }} className={styles.skeletonPulse} />
            ) : (
              <ResponsiveContainer width="100%" height={260}>
                <AreaChart data={weeklyUsage}>
                  <defs>
                    <linearGradient id="profWaterGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#00E5CC" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#00E5CC" stopOpacity={0.0} />
                    </linearGradient>
                    <linearGradient id="profCarbonGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10B981" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#10B981" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                  <XAxis dataKey="day" stroke="#64748B" fontSize={12} />
                  <YAxis stroke="#64748B" fontSize={12} />
                  <Tooltip
                    contentStyle={{ background: '#0D1530', border: '1px solid #1E293B', borderRadius: '8px', color: '#F0F4FC', fontSize: '0.85rem' }}
                  />
                  <Area type="monotone" dataKey="water" stroke="#00E5CC" fill="url(#profWaterGrad)" strokeWidth={2} name="Water (L)" />
                  <Area type="monotone" dataKey="carbon" stroke="#10B981" fill="url(#profCarbonGrad)" strokeWidth={2} name="Carbon (kg CO₂)" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </motion.div>

          {/* MONTHLY AI TOKEN USAGE CHART */}
          <motion.div className={styles.chartCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
            <h3 className={styles.cardTitle}>
              <BarChart3 size={16} /> Monthly AI Token Usage
            </h3>
            {loading && !summary ? (
              <div style={{ width: '100%', height: 260 }} className={styles.skeletonPulse} />
            ) : (
              <ResponsiveContainer width="100%" height={260}>
                <BarChart data={monthlyTokens}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                  <XAxis dataKey="month" stroke="#64748B" fontSize={12} />
                  <YAxis stroke="#64748B" fontSize={12} tickFormatter={(v: number) => (v >= 1000 ? `${Math.round(v / 1000)}K` : `${v}`)} />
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
          {/* DYNAMIC ACHIEVEMENTS */}
          <motion.div className={styles.achievementCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
            <h3 className={styles.cardTitle}>
              <Award size={16} /> Achievements
            </h3>
            <div className={styles.achievementList}>
              {dynamicAchievements.map((a, i) => {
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

          {/* DYNAMIC QUICK STATS */}
          <motion.div className={styles.quickStats} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
            <h3 className={styles.cardTitle}>
              <Target size={16} /> Quick Stats
            </h3>
            {[
              {
                label: 'Total predictions',
                value: summary?.stats?.total_predictions?.toString() ?? '0',
                icon: Cpu,
              },
              {
                label: 'Water saved via optimization',
                value: summary?.stats?.water_saved_l ?? '0.0 L',
                icon: Droplets,
              },
              {
                label: 'Carbon footprint recorded',
                value: summary?.stats?.carbon_offset_kg ?? '0.00 kg',
                icon: Cloud,
              },
              {
                label: 'Energy efficiency score',
                value: summary?.stats?.energy_efficiency_score ?? '100/100',
                icon: Zap,
              },
              {
                label: 'Configurations compared',
                value: summary?.stats?.configurations_compared?.toString() ?? '0',
                icon: BarChart3,
              },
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
