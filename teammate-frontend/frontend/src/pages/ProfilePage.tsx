import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Droplets, Cloud, Zap, Cpu, TrendingDown, Calendar,
  Award, Target, Settings, ChevronRight, BarChart3,
  Sprout, ShieldCheck, Check, Lock, LogOut
} from 'lucide-react'
import {
  AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from 'recharts'
import { useAuth } from '../context/AuthContext'
import DashboardBackground from '../components/DashboardBackground/DashboardBackground'
import styles from './ProfilePage.module.css'

/* ── Animated ring ── */
function ProgressRing({ value, max, color, size = 120, stroke = 8 }: {
  value: number; max: number; color: string; label?: string; size?: number; stroke?: number
}) {
  const radius = (size - stroke) / 2
  const circumference = 2 * Math.PI * radius
  const [offset, setOffset] = useState(circumference)

  useEffect(() => {
    const timer = setTimeout(() => {
      setOffset(circumference - (value / max) * circumference)
    }, 400)
    return () => clearTimeout(timer)
  }, [value, max, circumference])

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
        <span className={styles.ringValue} style={{ color }}>{Math.round((value / max) * 100)}%</span>
      </div>
    </div>
  )
}

/* Mock data */
const weeklyUsage = [
  { day: 'Mon', water: 28, carbon: 8, tokens: 1200 },
  { day: 'Tue', water: 42, carbon: 14, tokens: 2800 },
  { day: 'Wed', water: 35, carbon: 11, tokens: 1900 },
  { day: 'Thu', water: 55, carbon: 18, tokens: 3400 },
  { day: 'Fri', water: 48, carbon: 15, tokens: 2600 },
  { day: 'Sat', water: 22, carbon: 7, tokens: 950 },
  { day: 'Sun', water: 18, carbon: 5, tokens: 680 },
]

const monthlyTokens = [
  { month: 'Jun', input: 45000, output: 32000 },
  { month: 'Jul', input: 62000, output: 48000 },
  { month: 'Aug', input: 78000, output: 55000 },
  { month: 'Sep', input: 55000, output: 40000 },
  { month: 'Oct', input: 85000, output: 62000 },
  { month: 'Nov', input: 72000, output: 51000 },
]

const achievements = [
  { name: 'First Prediction', desc: 'Ran your first workload prediction', icon: Target, color: '#00E5CC', earned: true },
  { name: 'Green Optimizer', desc: 'Reduced water usage by 20%', icon: Sprout, color: '#00D6A0', earned: true },
  { name: 'Data Explorer', desc: 'Compared 10+ configurations', icon: BarChart3, color: '#38BDF8', earned: true },
  { name: 'Carbon Neutral', desc: 'Offset your monthly carbon', icon: ShieldCheck, color: '#F59E0B', earned: false },
]

export default function ProfilePage() {
  const navigate = useNavigate()
  const { user, logout } = useAuth()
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
              <h1 className={styles.userName}>{user?.name || 'Aqua User'}</h1>
              <p className={styles.userEmail}>{user?.email || 'user@aquacompute.dev'}</p>
              <div className={styles.badges}>
                <span className={styles.badge}>
                  <Award size={12} /> {user?.provider ? `${user.provider.toUpperCase()} AUTH` : 'PRO MEMBER'}
                </span>
                <span className={styles.badge}>
                  <Calendar size={12} /> Joined {user?.created_at ? new Date(user.created_at).toLocaleDateString('en-US', { month: 'short', year: 'numeric' }) : 'Nov 2026'}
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
        <p className={styles.sectionSub}>Cumulative AI infrastructure impact and resource consumption this month.</p>

        <div className={styles.ringsRow}>
          <motion.div className={styles.ringCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
            <div className={styles.ringDetail}>
              <span className={styles.ringTopLabel} style={{ color: '#00E5CC' }}>
                <Droplets size={14} /> WATER
              </span>
              <span className={styles.ringBig}>248 L</span>
              <span className={styles.ringSmall}>of 500 L budget</span>
              <span className={styles.ringTrend} style={{ color: '#10B981' }}>
                <TrendingDown size={14} /> 12% less than last month
              </span>
            </div>
            <ProgressRing value={248} max={500} color="#00E5CC" label="Water" size={116} stroke={9} />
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
              <span className={styles.ringBig}>42 kg CO₂</span>
              <span className={styles.ringSmall}>of 100 kg budget</span>
              <span className={styles.ringTrend} style={{ color: '#10B981' }}>
                <TrendingDown size={14} /> 8% reduction
              </span>
            </div>
            <ProgressRing value={42} max={100} color="#10B981" label="Carbon" size={116} stroke={9} />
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
              <span className={styles.ringBig}>397K tokens</span>
              <span className={styles.ringSmall}>of 500K monthly quota</span>
              <span className={styles.ringTrend} style={{ color: '#F59E0B' }}>
                <Cpu size={14} /> 79% utilized
              </span>
            </div>
            <ProgressRing value={397000} max={500000} color="#8B5CF6" label="Tokens" size={116} stroke={9} />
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
        </motion.div>

        <motion.div className={styles.chartCard} variants={item} initial="hidden" whileInView="show" viewport={{ once: true }}>
          <h3 className={styles.cardTitle}>
            <BarChart3 size={16} /> Monthly AI Token Usage
          </h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={monthlyTokens}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis dataKey="month" stroke="#64748B" fontSize={12} />
              <YAxis stroke="#64748B" fontSize={12} tickFormatter={(v: number) => (v / 1000) + 'K'} />
              <Tooltip
                contentStyle={{ background: '#0D1530', border: '1px solid #1E293B', borderRadius: '8px', color: '#F0F4FC', fontSize: '0.85rem' }}
                formatter={(value: unknown) => [Number(value || 0).toLocaleString(), '']}
              />
              <Bar dataKey="input" fill="#8B5CF6" radius={[4, 4, 0, 0]} name="Input Tokens" />
              <Bar dataKey="output" fill="#3B82F6" radius={[4, 4, 0, 0]} name="Output Tokens" />
            </BarChart>
          </ResponsiveContainer>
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
            { label: 'Total predictions', value: '156', icon: Cpu },
            { label: 'Water saved via optimization', value: '340 L', icon: Droplets },
            { label: 'Carbon offset potential', value: '28 kg', icon: Cloud },
            { label: 'Energy efficiency score', value: '87/100', icon: Zap },
            { label: 'Configurations compared', value: '42', icon: BarChart3 },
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
