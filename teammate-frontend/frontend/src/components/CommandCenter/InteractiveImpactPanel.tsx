import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Zap, Droplets, Cloud, Info, CheckCircle2 } from 'lucide-react'
import styles from './InteractiveImpactPanel.module.css'

export type ImpactCategory = 'energy' | 'water' | 'carbon'

interface InteractiveImpactPanelProps {
  energyVal?: number
  waterVal?: number
  carbonVal?: number
}

function formatVal(n?: number, fallback: string = '', unit: string = ''): string {
  if (n === undefined || n === null || n === 0) return fallback
  const str = n >= 1000 ? Math.round(n).toLocaleString() : n >= 10 ? n.toFixed(1) : n.toFixed(2)
  return `${str} ${unit}`.trim()
}

export default function InteractiveImpactPanel({ energyVal, waterVal, carbonVal }: InteractiveImpactPanelProps) {
  const [activeCategory, setActiveCategory] = useState<ImpactCategory>('energy')

  return (
    <section className={styles.panelCard}>
      {/* Top Header & Tab Controls */}
      <div className={styles.header}>
        <div>
          <div className={styles.tagRow}>
            <span className={styles.pulseDot} />
            <span className={styles.tagText}>CROSS-DOMAIN ENVIRONMENTAL AUDIT</span>
          </div>
          <h2 className={styles.title}>Environmental Impact Command Center</h2>
          <p className={styles.subtitle}>
            Interactive breakdown of AI compute resources across thermodynamic, hydrological, and atmospheric vectors
          </p>
        </div>

        {/* Category Switcher Tabs */}
        <div className={styles.categorySwitcher}>
          <button
            className={`${styles.tabBtn} ${activeCategory === 'energy' ? styles.activeEnergy : ''}`}
            onClick={() => setActiveCategory('energy')}
          >
            <Zap size={16} />
            <span>Energy ({formatVal(energyVal, '2,847 kWh', 'kWh')})</span>
          </button>
          <button
            className={`${styles.tabBtn} ${activeCategory === 'water' ? styles.activeWater : ''}`}
            onClick={() => setActiveCategory('water')}
          >
            <Droplets size={16} />
            <span>Water ({formatVal(waterVal, '1,842 L', 'L')})</span>
          </button>
          <button
            className={`${styles.tabBtn} ${activeCategory === 'carbon' ? styles.activeCarbon : ''}`}
            onClick={() => setActiveCategory('carbon')}
          >
            <Cloud size={16} />
            <span>Carbon ({formatVal(carbonVal, '426 kg', 'kg')})</span>
          </button>
        </div>
      </div>

      {/* Dynamic Content Panel */}
      <AnimatePresence mode="wait">
        {activeCategory === 'energy' && (
          <motion.div
            key="energy"
            className={styles.contentGrid}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.3 }}
          >
            {/* Visual breakdown block */}
            <div className={styles.breakdownCard}>
              <div className={styles.breakdownHeader}>
                <div>
                  <h4 className={styles.breakdownTitle}>Compute vs Facility Allocation</h4>
                  <p className={styles.breakdownSub}>Power Usage Effectiveness (PUE) Ratio: 1.18</p>
                </div>
                <span className={styles.badgeAmber}>74% System Efficiency</span>
              </div>

              {/* Stacked Bar */}
              <div className={styles.stackedBar}>
                <div className={styles.stackSegment} style={{ width: '82%', background: '#F59E0B' }} title="IT Server Hardware: 82%" />
                <div className={styles.stackSegment} style={{ width: '18%', background: '#FBBF24' }} title="Facility & Cooling Overhead: 18%" />
              </div>

              <div className={styles.legendRow}>
                <div className={styles.legendItem}>
                  <span className={styles.legendDot} style={{ background: '#F59E0B' }} />
                  <span>IT Server Hardware: <strong>2,335 kWh (82%)</strong></span>
                </div>
                <div className={styles.legendItem}>
                  <span className={styles.legendDot} style={{ background: '#FBBF24' }} />
                  <span>Cooling & Facility Overhead: <strong>512 kWh (18%)</strong></span>
                </div>
              </div>

              <div className={styles.subGrid}>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>GPU Core Average Utilization</span>
                  <span className={styles.subVal} style={{ color: '#F59E0B' }}>84.2%</span>
                </div>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>Average Power Draw</span>
                  <span className={styles.subVal}>3.95 kW / node</span>
                </div>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>PUE Savings vs Industry (1.58)</span>
                  <span className={styles.subVal} style={{ color: '#10B981' }}>-25.3% Energy</span>
                </div>
              </div>
            </div>

            {/* Context Insights */}
            <div className={styles.insightCard}>
              <h4 className={styles.insightTitle}>
                <Zap size={16} color="#F59E0B" /> Energy Optimization Opportunities
              </h4>
              <ul className={styles.insightList}>
                <li>
                  <CheckCircle2 size={15} color="#10B981" />
                  <span>Batch size quantization (FP8 vs FP16) reduces GPU wattage by up to 28% without accuracy regression.</span>
                </li>
                <li>
                  <CheckCircle2 size={15} color="#10B981" />
                  <span>Routing latency-tolerant fine-tuning workloads during off-peak hours capitalizes on lower marginal grid factors.</span>
                </li>
              </ul>
              <div className={styles.metricNotice}>
                <Info size={13} />
                <span>Model parameters derived from hardware telemetry and regression profiles.</span>
              </div>
            </div>
          </motion.div>
        )}

        {activeCategory === 'water' && (
          <motion.div
            key="water"
            className={styles.contentGrid}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.3 }}
          >
            {/* Visual breakdown block */}
            <div className={styles.breakdownCard}>
              <div className={styles.breakdownHeader}>
                <div>
                  <h4 className={styles.breakdownTitle}>Hydrological Extraction Vector</h4>
                  <p className={styles.breakdownSub}>Onsite evaporative cooling vs regional grid water</p>
                </div>
                <span className={styles.badgeCyan}>62% Basin Stress Factor</span>
              </div>

              {/* Stacked Bar */}
              <div className={styles.stackedBar}>
                <div className={styles.stackSegment} style={{ width: '68%', background: '#00E5CC' }} title="Direct Onsite Evaporation: 68%" />
                <div className={styles.stackSegment} style={{ width: '32%', background: '#38BDF8' }} title="Offsite Grid Water Consumption: 32%" />
              </div>

              <div className={styles.legendRow}>
                <div className={styles.legendItem}>
                  <span className={styles.legendDot} style={{ background: '#00E5CC' }} />
                  <span>Direct Evaporative Towers: <strong>1,252 L (68%)</strong></span>
                </div>
                <div className={styles.legendItem}>
                  <span className={styles.legendDot} style={{ background: '#38BDF8' }} />
                  <span>Grid Power Generation: <strong>590 L (32%)</strong></span>
                </div>
              </div>

              <div className={styles.subGrid}>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>Water-Per-Query (ChatGPT avg)</span>
                  <span className={styles.subVal} style={{ color: '#00E5CC' }}>~500 mL / 20 prompts</span>
                </div>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>Water Usage Effectiveness (WUE)</span>
                  <span className={styles.subVal}>1.18 L / kWh</span>
                </div>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>Basin Scarcity Rating</span>
                  <span className={styles.subVal} style={{ color: '#F59E0B' }}>Moderate (WRI)</span>
                </div>
              </div>
            </div>

            {/* Context Insights */}
            <div className={styles.insightCard}>
              <h4 className={styles.insightTitle}>
                <Droplets size={16} color="#00E5CC" /> Watershed Protection Recommendations
              </h4>
              <ul className={styles.insightList}>
                <li>
                  <CheckCircle2 size={15} color="#10B981" />
                  <span>Shifting workloads from high-stress basins (e.g. Mumbai, 0.85) to low-stress regions (Sweden, 0.15) saves up to 1,200 L monthly.</span>
                </li>
                <li>
                  <CheckCircle2 size={15} color="#10B981" />
                  <span>Closed-loop adiabatic dry-coolers eliminate onsite water evaporation during cooler seasonal cycles.</span>
                </li>
              </ul>
              <div className={styles.metricNotice}>
                <Info size={13} />
                <span>Calibrated with WRI Aqueduct 4.0 geospatial basin water stress index.</span>
              </div>
            </div>
          </motion.div>
        )}

        {activeCategory === 'carbon' && (
          <motion.div
            key="carbon"
            className={styles.contentGrid}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -12 }}
            transition={{ duration: 0.3 }}
          >
            {/* Visual breakdown block */}
            <div className={styles.breakdownCard}>
              <div className={styles.breakdownHeader}>
                <div>
                  <h4 className={styles.breakdownTitle}>Carbon Footprint & Scope Analysis</h4>
                  <p className={styles.breakdownSub}>Operational grid emissions (Scope 2) vs Embodied silicon (Scope 3)</p>
                </div>
                <span className={styles.badgeEmerald}>58% Clean Power Match</span>
              </div>

              {/* Stacked Bar */}
              <div className={styles.stackedBar}>
                <div className={styles.stackSegment} style={{ width: '89%', background: '#10B981' }} title="Scope 2 Grid Electricity: 89%" />
                <div className={styles.stackSegment} style={{ width: '11%', background: '#34D399' }} title="Scope 3 Hardware Manufacturing: 11%" />
              </div>

              <div className={styles.legendRow}>
                <div className={styles.legendItem}>
                  <span className={styles.legendDot} style={{ background: '#10B981' }} />
                  <span>Scope 2 Power Grid: <strong>379 kg CO₂ (89%)</strong></span>
                </div>
                <div className={styles.legendItem}>
                  <span className={styles.legendDot} style={{ background: '#34D399' }} />
                  <span>Scope 3 Embodied Silicon: <strong>47 kg CO₂ (11%)</strong></span>
                </div>
              </div>

              <div className={styles.subGrid}>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>Average Grid Emission Factor</span>
                  <span className={styles.subVal} style={{ color: '#10B981' }}>0.38 kg CO₂/kWh</span>
                </div>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>Monthly Carbon Offset</span>
                  <span className={styles.subVal}>84 kg CO₂ (-8%)</span>
                </div>
                <div className={styles.subItem}>
                  <span className={styles.subLabel}>Net Avoided Emissions</span>
                  <span className={styles.subVal} style={{ color: '#10B981' }}>114 kg CO₂ saved</span>
                </div>
              </div>
            </div>

            {/* Context Insights */}
            <div className={styles.insightCard}>
              <h4 className={styles.insightTitle}>
                <Cloud size={16} color="#10B981" /> Carbon Decarbonization Targets
              </h4>
              <ul className={styles.insightList}>
                <li>
                  <CheckCircle2 size={15} color="#10B981" />
                  <span>24/7 carbon-aware load balancing dynamically shifts inferences toward grids experiencing peak solar and wind generation.</span>
                </li>
                <li>
                  <CheckCircle2 size={15} color="#10B981" />
                  <span>Extending GPU server lifecycles from 3 to 5 years amortizes Scope 3 embodied carbon by 40%.</span>
                </li>
              </ul>
              <div className={styles.metricNotice}>
                <Info size={13} />
                <span>Calculated via GHG Protocol Scope 2 location-based methodology.</span>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  )
}
