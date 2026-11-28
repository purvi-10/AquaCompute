import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { Globe, Droplets, Zap, Cloud, Activity, CheckCircle2, ShieldCheck, ChevronRight } from 'lucide-react'
import EarthCanvas from '../EarthCanvas/EarthCanvas'
import styles from './CommandCenterGlobe.module.css'

// Actual regional environmental profiles matching application constants
export interface RegionProfile {
  id: string
  name: string
  city: string
  lat: number
  lon: number
  gridFactor: number // kg CO2/kWh
  waterStress: number // 0-1
  riskLevel: 'Low' | 'Medium' | 'High' | 'Very High'
  pue: number
  wue: number
  activeNodes: number
  coolingType: string
}

const REGION_DATA: RegionProfile[] = [
  {
    id: 'us-west',
    name: 'US-West (Oregon)',
    city: 'Boardman, OR',
    lat: 44.1,
    lon: -121.2,
    gridFactor: 0.35,
    waterStress: 0.45,
    riskLevel: 'Medium',
    pue: 1.18,
    wue: 1.15,
    activeNodes: 48,
    coolingType: 'Direct Evaporative + Ambient Free-Air'
  },
  {
    id: 'us-east',
    name: 'US-East (Virginia)',
    city: 'Ashburn, VA',
    lat: 39.0,
    lon: -77.4,
    gridFactor: 0.52,
    waterStress: 0.38,
    riskLevel: 'Medium',
    pue: 1.22,
    wue: 1.42,
    activeNodes: 64,
    coolingType: 'Chilled Water Closed-Loop'
  },
  {
    id: 'eu-north',
    name: 'EU-North (Sweden)',
    city: 'Luleå, SE',
    lat: 59.3,
    lon: 18.1,
    gridFactor: 0.12,
    waterStress: 0.15,
    riskLevel: 'Low',
    pue: 1.12,
    wue: 0.45,
    activeNodes: 32,
    coolingType: 'Hydro-Powered Arctic Free-Cooling'
  },
  {
    id: 'eu-central',
    name: 'EU-Central (Frankfurt)',
    city: 'Frankfurt, DE',
    lat: 50.1,
    lon: 8.7,
    gridFactor: 0.38,
    waterStress: 0.32,
    riskLevel: 'Low',
    pue: 1.21,
    wue: 1.28,
    activeNodes: 52,
    coolingType: 'Hybrid Dry-Cooler Loop'
  },
  {
    id: 'india',
    name: 'India (Mumbai)',
    city: 'Mumbai, IN',
    lat: 19.1,
    lon: 72.9,
    gridFactor: 0.82,
    waterStress: 0.85,
    riskLevel: 'Very High',
    pue: 1.34,
    wue: 2.10,
    activeNodes: 28,
    coolingType: 'High-Temperature Cooling Towers'
  },
  {
    id: 'singapore',
    name: 'Singapore',
    city: 'Jurong, SG',
    lat: 1.35,
    lon: 103.8,
    gridFactor: 0.41,
    waterStress: 0.45,
    riskLevel: 'Medium',
    pue: 1.26,
    wue: 1.65,
    activeNodes: 36,
    coolingType: 'Recycled NEWater Evaporative'
  }
]

export default function CommandCenterGlobe() {
  const navigate = useNavigate()
  const [selectedRegion, setSelectedRegion] = useState<RegionProfile>(REGION_DATA[0])

  const handleSelectCluster = (clusterName: string) => {
    const found = REGION_DATA.find(r =>
      clusterName.toLowerCase().includes(r.name.toLowerCase().split(' ')[0]) ||
      r.name.toLowerCase().includes(clusterName.toLowerCase())
    )
    if (found) {
      setSelectedRegion(found)
    }
  }

  return (
    <section className={styles.commandGlobeCard}>
      {/* Top Header Tag */}
      <div className={styles.topBar}>
        <div className={styles.badgeRow}>
          <span className={styles.statusDot} />
          <span className={styles.badgeText}>PLANETARY TELEMETRY // REAL-TIME MESH</span>
        </div>
        <div className={styles.liveCoordTag}>
          <Activity size={13} color="#00E5D4" />
          <span>LAT {selectedRegion.lat.toFixed(1)}° · LON {selectedRegion.lon.toFixed(1)}°</span>
        </div>
      </div>

      <div className={styles.mainGrid}>
        {/* Left Side: 3D Interactive Earth Canvas with Targeting Reticle */}
        <div className={styles.globeViewport}>
          <span className={`${styles.reticle} ${styles.reticleTL}`} />
          <span className={`${styles.reticle} ${styles.reticleTR}`} />
          <span className={`${styles.reticle} ${styles.reticleBL}`} />
          <span className={`${styles.reticle} ${styles.reticleBR}`} />
          <EarthCanvas
            selectedCluster={selectedRegion.name}
            onSelectCluster={handleSelectCluster}
            compact={true}
            showControls={false}
          />
          <div className={styles.globeFootnote}>
            <span>DRAG GLOBE TO ROTATE · CLICK BEACONS TO INSPECT INFRASTRUCTURE</span>
          </div>
        </div>

        {/* Right Side: Environmental Telemetry Inspector */}
        <div className={styles.inspectorPanel}>
          <div className={styles.inspectorHeader}>
            <div>
              <h3 className={styles.inspectorTitle}>Infrastructure & Watershed Node</h3>
              <p className={styles.inspectorSub}>Regional computational load and environmental vulnerability</p>
            </div>
            <div className={styles.regionSelectorPills}>
              {REGION_DATA.map(r => (
                <button
                  key={r.id}
                  className={`${styles.regionPill} ${selectedRegion.id === r.id ? styles.activePill : ''}`}
                  onClick={() => setSelectedRegion(r)}
                >
                  {r.name.split(' ')[0]}
                </button>
              ))}
            </div>
          </div>

          <AnimatePresence mode="wait">
            <motion.div
              key={selectedRegion.id}
              className={styles.profileDetails}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.3 }}
            >
              <div className={styles.identityRow}>
                <div>
                  <h4 className={styles.regionMainName}>{selectedRegion.name}</h4>
                  <p className={styles.regionCity}>{selectedRegion.city}</p>
                </div>
                <div
                  className={`${styles.riskBadge} ${
                    selectedRegion.riskLevel === 'Low' ? styles.riskLow :
                    selectedRegion.riskLevel === 'Medium' ? styles.riskMed :
                    selectedRegion.riskLevel === 'High' ? styles.riskHigh : styles.riskVeryHigh
                  }`}
                >
                  <ShieldCheck size={14} />
                  <span>{selectedRegion.riskLevel} Basin Risk</span>
                </div>
              </div>

              {/* 4 Critical Regional Factors Grid */}
              <div className={styles.metricsGrid}>
                <div className={styles.metricItem}>
                  <div className={styles.metricItemIcon} style={{ color: '#00E5CC', background: '#00E5CC16' }}>
                    <Droplets size={16} />
                  </div>
                  <div>
                    <span className={styles.metricVal}>{(selectedRegion.waterStress * 100).toFixed(0)}%</span>
                    <span className={styles.metricKey}>Basin Stress</span>
                  </div>
                </div>

                <div className={styles.metricItem}>
                  <div className={styles.metricItemIcon} style={{ color: '#10B981', background: '#10B98116' }}>
                    <Cloud size={16} />
                  </div>
                  <div>
                    <span className={styles.metricVal}>{selectedRegion.gridFactor.toFixed(2)}</span>
                    <span className={styles.metricKey}>kg CO₂/kWh</span>
                  </div>
                </div>

                <div className={styles.metricItem}>
                  <div className={styles.metricItemIcon} style={{ color: '#F59E0B', background: '#F59E0B16' }}>
                    <Zap size={16} />
                  </div>
                  <div>
                    <span className={styles.metricVal}>{selectedRegion.pue.toFixed(2)}</span>
                    <span className={styles.metricKey}>Facility PUE</span>
                  </div>
                </div>

                <div className={styles.metricItem}>
                  <div className={styles.metricItemIcon} style={{ color: '#8B5CF6', background: '#8B5CF616' }}>
                    <Globe size={16} />
                  </div>
                  <div>
                    <span className={styles.metricVal}>{selectedRegion.activeNodes}</span>
                    <span className={styles.metricKey}>Compute Nodes</span>
                  </div>
                </div>
              </div>

              {/* Cooling & Telemetry Specs + Live Sparkline */}
              <div className={styles.specBox}>
                <div className={styles.specRows}>
                  <div className={styles.specRow}>
                    <span className={styles.specLabel}>Cooling Technology:</span>
                    <span className={styles.specValue}>{selectedRegion.coolingType}</span>
                  </div>
                  <div className={styles.specRow}>
                    <span className={styles.specLabel}>Water Usage Effectiveness (WUE):</span>
                    <span className={styles.specValue}>{selectedRegion.wue.toFixed(2)} L / kWh</span>
                  </div>
                  <div className={styles.specRow}>
                    <span className={styles.specLabel}>Grid Clean Energy Share:</span>
                    <span className={styles.specValue} style={{ color: '#10B981' }}>
                      {Math.round((1 - selectedRegion.gridFactor / 0.9) * 100)}% Renewable / Nuclear
                    </span>
                  </div>
                </div>
                <svg className={styles.specSparkline} viewBox="0 0 140 44" preserveAspectRatio="none">
                  <defs>
                    <linearGradient id="specSparkGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#00E5CC" stopOpacity="0.35" />
                      <stop offset="100%" stopColor="#00E5CC" stopOpacity="0" />
                    </linearGradient>
                  </defs>
                  <path
                    d="M0,34 L22,28 L44,32 L68,18 L92,22 L116,10 L140,14 L140,44 L0,44 Z"
                    fill="url(#specSparkGrad)"
                  />
                  <path
                    d="M0,34 L22,28 L44,32 L68,18 L92,22 L116,10 L140,14"
                    fill="none"
                    stroke="#00E5CC"
                    strokeWidth="1.75"
                  />
                </svg>
              </div>

              {/* Action Banner */}
              <div className={styles.predictRoutingRow}>
                <div className={styles.routingInfo}>
                  <CheckCircle2 size={15} color="#00D6A0" />
                  <span>Green routing score available for this cluster</span>
                </div>
                <button
                  type="button"
                  onClick={() => navigate('/predict')}
                  className={styles.routingLink}
                >
                  <span>Simulate on {selectedRegion.name.split(' ')[0]}</span>
                  <ChevronRight size={14} />
                </button>
              </div>
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </section>
  )
}
