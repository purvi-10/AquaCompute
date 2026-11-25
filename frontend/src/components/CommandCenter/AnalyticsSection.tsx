import { useState, useMemo } from 'react'
import {
  AreaChart, Area, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend
} from 'recharts'
import { BarChart3, PieChart as PieIcon } from 'lucide-react'
import styles from './AnalyticsSection.module.css'

// Historical telemetry across timeframes
const DATA_1W = [
  { period: 'Mon', water: 34, carbon: 12, energy: 48 },
  { period: 'Tue', water: 48, carbon: 18, energy: 65 },
  { period: 'Wed', water: 42, carbon: 15, energy: 58 },
  { period: 'Thu', water: 62, carbon: 22, energy: 82 },
  { period: 'Fri', water: 55, carbon: 19, energy: 74 },
  { period: 'Sat', water: 28, carbon: 9, energy: 38 },
  { period: 'Sun', water: 24, carbon: 7, energy: 32 },
]

const DATA_1M = [
  { period: 'Wk 1', water: 240, carbon: 84, energy: 320 },
  { period: 'Wk 2', water: 310, carbon: 110, energy: 420 },
  { period: 'Wk 3', water: 280, carbon: 98, energy: 380 },
  { period: 'Wk 4', water: 360, carbon: 128, energy: 490 },
]

const DATA_3M = [
  { period: 'Sep', water: 165, carbon: 55, energy: 220 },
  { period: 'Oct', water: 240, carbon: 88, energy: 350 },
  { period: 'Nov', water: 198, carbon: 72, energy: 285 },
]

const DATA_1Y = [
  { period: 'Jan', water: 95, carbon: 35, energy: 140 },
  { period: 'Feb', water: 110, carbon: 42, energy: 165 },
  { period: 'Mar', water: 135, carbon: 50, energy: 195 },
  { period: 'Apr', water: 125, carbon: 46, energy: 180 },
  { period: 'May', water: 150, carbon: 56, energy: 215 },
  { period: 'Jun', water: 120, carbon: 45, energy: 180 },
  { period: 'Jul', water: 185, carbon: 62, energy: 240 },
  { period: 'Aug', water: 210, carbon: 78, energy: 310 },
  { period: 'Sep', water: 165, carbon: 55, energy: 220 },
  { period: 'Oct', water: 240, carbon: 88, energy: 350 },
  { period: 'Nov', water: 198, carbon: 72, energy: 285 },
  { period: 'Dec', water: 180, carbon: 66, energy: 260 },
]

const WORKLOAD_BREAKDOWN = [
  { name: 'LLM Inference', value: 42, color: '#00E5CC', detail: 'GPT-4 & Claude Workloads' },
  { name: 'Image Generation', value: 25, color: '#3B82F6', detail: 'Diffusion & Vision Pipeline' },
  { name: 'Model Training', value: 20, color: '#8B5CF6', detail: 'Pre-training & Checkpointing' },
  { name: 'Data Processing', value: 13, color: '#10B981', detail: 'Vector Embedding & ETL' },
]

type TimeRange = '1W' | '1M' | '3M' | '1Y'
type MetricFilter = 'all' | 'water' | 'carbon' | 'energy'

export default function AnalyticsSection() {
  const [timeRange, setTimeRange] = useState<TimeRange>('3M')
  const [metricFilter, setMetricFilter] = useState<MetricFilter>('all')
  const [activeDonutIdx, setActiveDonutIdx] = useState<number | null>(null)

  const activeData = useMemo(() => {
    switch (timeRange) {
      case '1W': return DATA_1W
      case '1M': return DATA_1M
      case '3M': return DATA_3M
      case '1Y': return DATA_1Y
    }
  }, [timeRange])

  const hoveredWorkload = activeDonutIdx !== null ? WORKLOAD_BREAKDOWN[activeDonutIdx] : null

  return (
    <div className={styles.chartsGrid}>
      {/* ── Left Chart: Historical Resource Consumption ── */}
      <div className={styles.chartCard}>
        <div className={styles.cardHeader}>
          <div>
            <div className={styles.chartTitleRow}>
              <BarChart3 size={18} color="#00E5D4" />
              <h3 className={styles.cardTitle}>Historical Environmental Consumption</h3>
            </div>
            <p className={styles.cardSub}>Dynamic multi-vector telemetry across active compute clusters</p>
          </div>

          <div className={styles.controlsRow}>
            {/* Metric Filter Tabs */}
            <div className={styles.filterPills}>
              <button
                className={`${styles.filterPill} ${metricFilter === 'all' ? styles.activeFilter : ''}`}
                onClick={() => setMetricFilter('all')}
              >
                All
              </button>
              <button
                className={`${styles.filterPill} ${metricFilter === 'water' ? styles.activeFilter : ''}`}
                onClick={() => setMetricFilter('water')}
              >
                Water
              </button>
              <button
                className={`${styles.filterPill} ${metricFilter === 'carbon' ? styles.activeFilter : ''}`}
                onClick={() => setMetricFilter('carbon')}
              >
                Carbon
              </button>
              <button
                className={`${styles.filterPill} ${metricFilter === 'energy' ? styles.activeFilter : ''}`}
                onClick={() => setMetricFilter('energy')}
              >
                Energy
              </button>
            </div>

            {/* Time-Range Switcher */}
            <div className={styles.timeRangeSelector}>
              {(['1W', '1M', '3M', '1Y'] as TimeRange[]).map(t => (
                <button
                  key={t}
                  className={`${styles.timeBtn} ${timeRange === t ? styles.activeTimeBtn : ''}`}
                  onClick={() => setTimeRange(t)}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className={styles.chartAreaWrap}>
          <ResponsiveContainer width="100%" height={290}>
            <AreaChart data={activeData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
              <defs>
                <linearGradient id="anWaterGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#00E5CC" stopOpacity={0.4} />
                  <stop offset="95%" stopColor="#00E5CC" stopOpacity={0.0} />
                </linearGradient>
                <linearGradient id="anCarbonGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#10B981" stopOpacity={0.4} />
                  <stop offset="95%" stopColor="#10B981" stopOpacity={0.0} />
                </linearGradient>
                <linearGradient id="anEnergyGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#F59E0B" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#F59E0B" stopOpacity={0.0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1B3030" opacity={0.6} />
              <XAxis dataKey="period" stroke="#64748B" fontSize={12} tickLine={false} />
              <YAxis stroke="#64748B" fontSize={12} tickLine={false} />
              <Tooltip
                contentStyle={{
                  background: '#0D1718',
                  border: '1px solid #1B3030',
                  borderRadius: '10px',
                  color: '#F1F5F9',
                  fontSize: '0.82rem',
                  boxShadow: '0 8px 24px rgba(0,0,0,0.5)'
                }}
              />
              <Legend wrapperStyle={{ paddingTop: '8px' }} />

              {(metricFilter === 'all' || metricFilter === 'water') && (
                <Area
                  type="monotone"
                  dataKey="water"
                  stroke="#00E5CC"
                  fill="url(#anWaterGrad)"
                  strokeWidth={2.4}
                  name="Water (L)"
                />
              )}

              {(metricFilter === 'all' || metricFilter === 'carbon') && (
                <Area
                  type="monotone"
                  dataKey="carbon"
                  stroke="#10B981"
                  fill="url(#anCarbonGrad)"
                  strokeWidth={2.4}
                  name="Carbon (kg)"
                />
              )}

              {(metricFilter === 'all' || metricFilter === 'energy') && (
                <Area
                  type="monotone"
                  dataKey="energy"
                  stroke="#F59E0B"
                  fill="url(#anEnergyGrad)"
                  strokeWidth={2.4}
                  name="Energy (kWh)"
                />
              )}
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* ── Right Chart: Interactive Workload Donut ── */}
      <div className={styles.chartCard}>
        <div className={styles.cardHeader}>
          <div>
            <div className={styles.chartTitleRow}>
              <PieIcon size={18} color="#8B5CF6" />
              <h3 className={styles.cardTitle}>Workload Resource Share</h3>
            </div>
            <p className={styles.cardSub}>Allocation breakdown by model architecture</p>
          </div>
        </div>

        <div className={styles.donutContainer}>
          <div className={styles.donutWrap}>
            <ResponsiveContainer width="100%" height={230}>
              <PieChart>
                <Pie
                  data={WORKLOAD_BREAKDOWN}
                  cx="50%"
                  cy="50%"
                  innerRadius={68}
                  outerRadius={96}
                  paddingAngle={5}
                  dataKey="value"
                  onMouseEnter={(_, index) => setActiveDonutIdx(index)}
                  onMouseLeave={() => setActiveDonutIdx(null)}
                >
                  {WORKLOAD_BREAKDOWN.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={entry.color}
                      stroke={activeDonutIdx === index ? '#F1F5F9' : '#0D1718'}
                      strokeWidth={activeDonutIdx === index ? 2 : 1}
                      style={{ cursor: 'pointer', transition: 'all 0.2s ease' }}
                    />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    background: '#0D1718',
                    border: '1px solid #1B3030',
                    borderRadius: '8px',
                    color: '#F1F5F9',
                    fontSize: '0.82rem'
                  }}
                  formatter={(val: unknown) => [`${val}%`, 'Resource Share']}
                />
              </PieChart>
            </ResponsiveContainer>

            {/* Interactive Center Readout */}
            <div className={styles.donutCenter}>
              <span className={styles.donutPercent}>
                {hoveredWorkload ? `${hoveredWorkload.value}%` : '100%'}
              </span>
              <span className={styles.donutLabel}>
                {hoveredWorkload ? hoveredWorkload.name.split(' ')[0] : 'Total Active'}
              </span>
            </div>
          </div>

          {/* Interactive Legend List */}
          <div className={styles.donutLegendList}>
            {WORKLOAD_BREAKDOWN.map((w, idx) => (
              <div
                key={w.name}
                className={`${styles.legendRowItem} ${activeDonutIdx === idx ? styles.activeRowItem : ''}`}
                onMouseEnter={() => setActiveDonutIdx(idx)}
                onMouseLeave={() => setActiveDonutIdx(null)}
              >
                <div className={styles.legendLeft}>
                  <span className={styles.legendColor} style={{ background: w.color }} />
                  <div>
                    <span className={styles.legendName}>{w.name}</span>
                    <span className={styles.legendDetail}>{w.detail}</span>
                  </div>
                </div>
                <span className={styles.legendVal} style={{ color: w.color }}>{w.value}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
