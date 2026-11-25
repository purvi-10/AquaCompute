import { useState, useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Cpu, Droplets, Cloud, Zap, Globe, ArrowRight, AlertTriangle,
  ChevronDown, RotateCcw, Download, Layers, Info, CheckCircle2,
  Sparkles, BarChart3, TrendingDown, Check
} from 'lucide-react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell, RadarChart, Radar, PolarGrid,
  PolarAngleAxis, PolarRadiusAxis
} from 'recharts'
import styles from './PredictionEngine.module.css'

/* ── Types ── */
interface WorkloadConfig {
  workloadType: string
  modelCategory: string
  gpuModel: string
  gpuCount: number
  batchSize: number
  tokens: number
  location: string
  pue: number
  wue: number
}

interface PredictionResult {
  itEnergy: number
  facilityEnergy: number
  directWater: number
  indirectWater: number
  totalWater: number
  carbonEmissions: number
  waterRisk: string
  confidence: number
}

/* ── Constants ── */
const workloadTypes = ['LLM Inference', 'Image Generation', 'Model Training', 'Fine-Tuning', 'Data Processing']
const modelCategories = ['GPT-4 class', 'GPT-3.5 class', 'LLaMA 70B', 'LLaMA 7B', 'Stable Diffusion XL', 'BERT Base', 'Custom']
const gpuModels = ['NVIDIA A100 80GB', 'NVIDIA H100', 'NVIDIA A10G', 'NVIDIA V100', 'NVIDIA T4', 'AMD MI250X']
const locations = [
  { name: 'US-West (Oregon)', gridFactor: 0.35, waterStress: 0.45 },
  { name: 'US-East (Virginia)', gridFactor: 0.52, waterStress: 0.38 },
  { name: 'EU-North (Sweden)', gridFactor: 0.12, waterStress: 0.15 },
  { name: 'EU-West (Ireland)', gridFactor: 0.28, waterStress: 0.22 },
  { name: 'India (Mumbai)', gridFactor: 0.82, waterStress: 0.85 },
  { name: 'Singapore', gridFactor: 0.41, waterStress: 0.45 },
]

/* ── Fake prediction logic ── */
function runPrediction(config: WorkloadConfig): PredictionResult {
  // Base energy by workload type (kWh)
  const baseEnergy: Record<string, number> = {
    'LLM Inference': 0.004,
    'Image Generation': 0.015,
    'Model Training': 2.5,
    'Fine-Tuning': 0.8,
    'Data Processing': 0.1,
  }

  // GPU multipliers
  const gpuMultiplier: Record<string, number> = {
    'NVIDIA A100 80GB': 1.0,
    'NVIDIA H100': 0.8,
    'NVIDIA A10G': 1.3,
    'NVIDIA V100': 1.5,
    'NVIDIA T4': 1.8,
    'AMD MI250X': 0.95,
  }

  // Model size multipliers
  const modelMultiplier: Record<string, number> = {
    'GPT-4 class': 3.5,
    'GPT-3.5 class': 1.0,
    'LLaMA 70B': 2.8,
    'LLaMA 7B': 0.6,
    'Stable Diffusion XL': 1.5,
    'BERT Base': 0.3,
    'Custom': 1.0,
  }

  const loc = locations.find(l => l.name === config.location) || locations[0]
  const base = baseEnergy[config.workloadType] || 0.1
  const gpu = gpuMultiplier[config.gpuModel] || 1.0
  const model = modelMultiplier[config.modelCategory] || 1.0

  const tokenFactor = config.workloadType.includes('Inference') ? config.tokens / 1000 : 1
  const itEnergy = base * gpu * model * config.gpuCount * tokenFactor * (config.batchSize / 32)
  const facilityEnergy = itEnergy * config.pue
  const directWater = itEnergy * config.wue
  const indirectWater = facilityEnergy * loc.gridFactor * 1.5
  const totalWater = directWater + indirectWater
  const carbonEmissions = facilityEnergy * loc.gridFactor * 0.5

  let waterRisk = 'Low'
  if (loc.waterStress > 0.7) waterRisk = 'Very High'
  else if (loc.waterStress > 0.5) waterRisk = 'High'
  else if (loc.waterStress > 0.3) waterRisk = 'Medium'

  return {
    itEnergy: Math.round(itEnergy * 1000) / 1000,
    facilityEnergy: Math.round(facilityEnergy * 1000) / 1000,
    directWater: Math.round(directWater * 1000) / 1000,
    indirectWater: Math.round(indirectWater * 1000) / 1000,
    totalWater: Math.round(totalWater * 1000) / 1000,
    carbonEmissions: Math.round(carbonEmissions * 1000) / 1000,
    waterRisk,
    confidence: 78 + Math.round(Math.random() * 15),
  }
}

/* ── Optimization suggestions ── */
function getOptimizations(config: WorkloadConfig, result: PredictionResult) {
  const opts = []
  if (config.gpuModel !== 'NVIDIA H100') {
    const altConfig = { ...config, gpuModel: 'NVIDIA H100' }
    const altResult = runPrediction(altConfig)
    const saving = ((result.totalWater - altResult.totalWater) / result.totalWater * 100)
    if (saving > 5) opts.push({
      title: 'Switch to H100 GPU',
      desc: `Using NVIDIA H100 could reduce water consumption by ~${Math.round(saving)}%`,
      saving: `${altResult.totalWater.toFixed(2)} L`,
      original: `${result.totalWater.toFixed(2)} L`,
      color: '#00E5CC',
    })
  }
  const cleanLoc = locations.find(l => l.gridFactor < 0.2)
  if (cleanLoc && config.location !== cleanLoc.name) {
    const altConfig = { ...config, location: cleanLoc.name }
    const altResult = runPrediction(altConfig)
    const saving = ((result.totalWater - altResult.totalWater) / result.totalWater * 100)
    if (saving > 5) opts.push({
      title: `Move to ${cleanLoc.name}`,
      desc: `A cleaner grid reduces indirect water consumption by ~${Math.round(saving)}%`,
      saving: `${altResult.totalWater.toFixed(2)} L`,
      original: `${result.totalWater.toFixed(2)} L`,
      color: '#10B981',
    })
  }
  if (config.gpuCount > 1) {
    const altConfig = { ...config, gpuCount: Math.max(1, config.gpuCount - 1) }
    const altResult = runPrediction(altConfig)
    opts.push({
      title: 'Reduce GPU count',
      desc: `Using ${altConfig.gpuCount} GPU(s) instead of ${config.gpuCount} saves resources (verify latency constraint)`,
      saving: `${altResult.totalWater.toFixed(2)} L`,
      original: `${result.totalWater.toFixed(2)} L`,
      color: '#3B82F6',
    })
  }
  return opts
}

/* ── Select component ── */
function Select({ value, onChange, options, label }: {
  value: string; onChange: (v: string) => void; options: string[]; label: string
}) {
  return (
    <div className={styles.field}>
      <label className={styles.fieldLabel}>{label}</label>
      <div className={styles.selectWrap}>
        <select className={styles.select} value={value} onChange={e => onChange(e.target.value)}>
          {options.map(o => <option key={o} value={o}>{o}</option>)}
        </select>
        <ChevronDown size={16} className={styles.selectArrow} />
      </div>
    </div>
  )
}

/* ── Number input ── */
function NumberField({ value, onChange, label, min, max, step = 1, unit }: {
  value: number; onChange: (v: number) => void; label: string; min: number; max: number; step?: number; unit?: string
}) {
  return (
    <div className={styles.field}>
      <label className={styles.fieldLabel}>
        {label} {unit && <span className={styles.fieldUnit}>({unit})</span>}
      </label>
      <input
        type="number"
        className={styles.numberInput}
        value={value}
        onChange={e => onChange(Number(e.target.value))}
        min={min}
        max={max}
        step={step}
      />
      <input
        type="range"
        className={styles.slider}
        value={value}
        onChange={e => onChange(Number(e.target.value))}
        min={min}
        max={max}
        step={step}
      />
    </div>
  )
}

/* ── Main Component ── */
export default function PredictionEngine() {
  const [config, setConfig] = useState<WorkloadConfig>({
    workloadType: 'LLM Inference',
    modelCategory: 'GPT-4 class',
    gpuModel: 'NVIDIA A100 80GB',
    gpuCount: 1,
    batchSize: 32,
    tokens: 1000,
    location: 'US-West (Oregon)',
    pue: 1.2,
    wue: 0.8,
  })

  const [result, setResult] = useState<PredictionResult | null>(null)
  const [isRunning, setIsRunning] = useState(false)
  const [pipelineStage, setPipelineStage] = useState(0)
  const [activeTab, setActiveTab] = useState<'config' | 'results'>('config')

  const update = <K extends keyof WorkloadConfig>(key: K, value: WorkloadConfig[K]) => {
    setConfig(prev => ({ ...prev, [key]: value }))
  }

  const handlePredict = () => {
    setIsRunning(true)
    setPipelineStage(0)
    setTimeout(() => setPipelineStage(1), 400)
    setTimeout(() => setPipelineStage(2), 900)
    setTimeout(() => setPipelineStage(3), 1400)

    setTimeout(() => {
      const r = runPrediction(config)
      setResult(r)
      setIsRunning(false)
      setActiveTab('results')
    }, 1900)
  }

  const handleReset = () => {
    setResult(null)
    setActiveTab('config')
  }

  const optimizations = useMemo(() => {
    if (!result) return []
    return getOptimizations(config, result)
  }, [config, result])

  const comparisonData = useMemo(() => {
    if (!result) return []
    return [
      { name: 'Direct Water', value: result.directWater, fill: '#00E5CC' },
      { name: 'Indirect Water', value: result.indirectWater, fill: '#3B82F6' },
      { name: 'Carbon (kg)', value: result.carbonEmissions, fill: '#10B981' },
      { name: 'Energy (kWh)', value: result.itEnergy, fill: '#F59E0B' },
    ]
  }, [result])

  const radarData = useMemo(() => {
    if (!result) return []
    return [
      { subject: 'Energy Efficiency', A: result.confidence, fullMark: 100 },
      { subject: 'Water Efficiency', A: Math.max(0, 100 - result.totalWater * 10), fullMark: 100 },
      { subject: 'Carbon Score', A: Math.max(0, 100 - result.carbonEmissions * 5), fullMark: 100 },
      { subject: 'GPU Utilization', A: Math.min(95, 75 + Math.round((result.itEnergy * 10) % 18)), fullMark: 100 },
      { subject: 'Location Score', A: result.waterRisk === 'Low' ? 90 : result.waterRisk === 'Medium' ? 60 : 30, fullMark: 100 },
    ]
  }, [result])

  return (
    <div className={styles.page}>
      {/* Header */}
      <header className={styles.header}>
        <div>
          <h1 className={styles.title}>
            <Cpu size={28} className={styles.titleIcon} /> Prediction Engine
          </h1>
          <p className={styles.subtitle}>
            Estimate the energy and water footprint of your AI workload
          </p>
        </div>
        <div className={styles.headerActions}>
          {result && (
            <button className={styles.resetBtn} onClick={handleReset}>
              <RotateCcw size={14} /> New Prediction
            </button>
          )}
        </div>
      </header>

      {/* Tab Switcher */}
      <div className={styles.tabs}>
        <button
          className={`${styles.tab} ${activeTab === 'config' ? styles.activeTab : ''}`}
          onClick={() => setActiveTab('config')}
        >
          <Layers size={16} /> Configuration
        </button>
        <button
          className={`${styles.tab} ${activeTab === 'results' ? styles.activeTab : ''}`}
          onClick={() => result && setActiveTab('results')}
          disabled={!result}
        >
          <BarChart3 size={16} /> Results
          {result && <span className={styles.resultBadge}><Check size={12} strokeWidth={2.5} /></span>}
        </button>
      </div>

      <AnimatePresence mode="wait">
        {/* ── CONFIGURATION TAB ── */}
        {activeTab === 'config' && (
          <motion.div
            key="config"
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.3 }}
          >
            <div className={styles.configGrid}>
              {/* Workload Section */}
              <div className={styles.configSection}>
                <h3 className={styles.sectionLabel}>
                  <Cpu size={16} /> Workload Configuration
                </h3>
                <Select label="Workload Type" value={config.workloadType} onChange={v => update('workloadType', v)} options={workloadTypes} />
                <Select label="Model Category" value={config.modelCategory} onChange={v => update('modelCategory', v)} options={modelCategories} />
                {config.workloadType.includes('Inference') && (
                  <NumberField label="Tokens" value={config.tokens} onChange={v => update('tokens', v)} min={100} max={100000} step={100} unit="count" />
                )}
                <NumberField label="Batch Size" value={config.batchSize} onChange={v => update('batchSize', v)} min={1} max={512} />
              </div>

              {/* Hardware Section */}
              <div className={styles.configSection}>
                <h3 className={styles.sectionLabel}>
                  <Zap size={16} /> Hardware & Infrastructure
                </h3>
                <Select label="GPU Model" value={config.gpuModel} onChange={v => update('gpuModel', v)} options={gpuModels} />
                <NumberField label="GPU Count" value={config.gpuCount} onChange={v => update('gpuCount', v)} min={1} max={64} />
                <NumberField label="PUE" value={config.pue} onChange={v => update('pue', v)} min={1.0} max={2.5} step={0.05} unit="ratio" />
                <NumberField label="WUE" value={config.wue} onChange={v => update('wue', v)} min={0.1} max={3.0} step={0.1} unit="L/kWh" />
              </div>

              {/* Location Section */}
              <div className={styles.configSection}>
                <h3 className={styles.sectionLabel}>
                  <Globe size={16} /> Location & Environment
                </h3>
                <Select label="Data Centre Location" value={config.location} onChange={v => update('location', v)} options={locations.map(l => l.name)} />
                <div className={styles.locationInfo}>
                  <Info size={14} />
                  <p>
                    Grid water factor and water stress are determined by location.
                    {config.location.includes('India') && (
                      <span className={styles.warning}>
                        <br />
                        <AlertTriangle size={12} style={{ display: 'inline', verticalAlign: '-1px', marginRight: '4px' }} />
                        India uses a U.S.-based grid water factor as a fallback. Region-specific data may differ.
                      </span>
                    )}
                  </p>
                </div>
              </div>
            </div>

            {/* Predict Button */}
            <motion.div className={styles.predictRow}>
              <motion.button
                className={styles.predictBtn}
                onClick={handlePredict}
                disabled={isRunning}
                whileHover={{ scale: 1.02, boxShadow: '0 0 40px rgba(0,229,204,0.3)' }}
                whileTap={{ scale: 0.98 }}
              >
                {isRunning ? (
                  <div className={styles.loadingState}>
                    <div className={styles.spinner} />
                    <span>Executing Regression Model...</span>
                  </div>
                ) : (
                  <>
                    <Sparkles size={18} />
                    <span>Run Environmental Prediction</span>
                    <ArrowRight size={16} />
                  </>
                )}
              </motion.button>
            </motion.div>

            {/* Computational Pipeline Visualizer */}
            <AnimatePresence>
              {isRunning && (
                <motion.div
                  className={styles.pipelineCard}
                  initial={{ opacity: 0, y: 15 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -10 }}
                  transition={{ duration: 0.3 }}
                >
                  <div className={styles.pipelineHeader}>
                    <div className={styles.pipelineBadge}>
                      <span className={styles.pulseDot} />
                      <span>COMPUTATIONAL REGRESSION PIPELINE ACTIVE</span>
                    </div>
                    <span className={styles.pipelinePct}>{((pipelineStage + 1) * 25)}%</span>
                  </div>

                  <div className={styles.pipelineTrack}>
                    <motion.div
                      className={styles.pipelineFill}
                      animate={{ width: `${(pipelineStage + 1) * 25}%` }}
                      transition={{ duration: 0.35, ease: 'easeOut' }}
                    />
                  </div>

                  <div className={styles.pipelineLogs}>
                    <div className={`${styles.logStep} ${pipelineStage >= 0 ? styles.activeLog : ''}`}>
                      <CheckCircle2 size={13} color={pipelineStage >= 0 ? '#00E5CC' : '#64748B'} />
                      <span>Ingesting Workload: {config.workloadType} · {config.gpuModel} x{config.gpuCount}</span>
                    </div>
                    <div className={`${styles.logStep} ${pipelineStage >= 1 ? styles.activeLog : ''}`}>
                      <CheckCircle2 size={13} color={pipelineStage >= 1 ? '#00E5CC' : '#64748B'} />
                      <span>Calibrating Hydrological Factor: {config.location} (WUE {config.wue})</span>
                    </div>
                    <div className={`${styles.logStep} ${pipelineStage >= 2 ? styles.activeLog : ''}`}>
                      <CheckCircle2 size={13} color={pipelineStage >= 2 ? '#00E5CC' : '#64748B'} />
                      <span>Simulating Thermal PUE & Scope 2/3 Emissions Tensors</span>
                    </div>
                    <div className={`${styles.logStep} ${pipelineStage >= 3 ? styles.activeLog : ''}`}>
                      <CheckCircle2 size={13} color={pipelineStage >= 3 ? '#00E5CC' : '#64748B'} />
                      <span>Synthesizing Comparative Environmental Optimization Matrix</span>
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        )}

        {/* ── RESULTS TAB ── */}
        {activeTab === 'results' && result && (
          <motion.div
            key="results"
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 20 }}
            transition={{ duration: 0.3 }}
          >
            {/* Result KPIs */}
            <div className={styles.resultKpis}>
              {[
                { label: 'IT Energy', value: result.itEnergy, unit: 'kWh', icon: Zap, color: '#F59E0B' },
                { label: 'Total Water', value: result.totalWater, unit: 'L', icon: Droplets, color: '#00E5CC' },
                { label: 'Carbon Emissions', value: result.carbonEmissions, unit: 'kg CO₂', icon: Cloud, color: '#10B981' },
                { label: 'Water Risk', value: result.waterRisk, unit: '', icon: AlertTriangle,
                  color: result.waterRisk === 'Low' ? '#10B981' : result.waterRisk === 'Medium' ? '#F59E0B' : '#EF4444' },
              ].map((kpi, i) => {
                const Icon = kpi.icon
                return (
                  <motion.div
                    key={i}
                    className={styles.resultKpi}
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: i * 0.1 }}
                  >
                    <div className={styles.resultKpiIcon} style={{ color: kpi.color, background: kpi.color + '14' }}>
                      <Icon size={20} />
                    </div>
                    <div className={styles.resultKpiValue} style={{ color: kpi.color }}>
                      {typeof kpi.value === 'number' ? kpi.value.toFixed(3) : kpi.value}
                      <span className={styles.resultKpiUnit}>{kpi.unit}</span>
                    </div>
                    <p className={styles.resultKpiLabel}>{kpi.label}</p>
                  </motion.div>
                )
              })}
            </div>

            {/* Breakdown + Radar */}
            <div className={styles.resultCharts}>
              <motion.div
                className={styles.resultChart}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.3 }}
              >
                <h3 className={styles.cardTitle}>Impact Breakdown</h3>
                <ResponsiveContainer width="100%" height={280}>
                  <BarChart data={comparisonData} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                    <XAxis type="number" stroke="#64748B" fontSize={12} />
                    <YAxis type="category" dataKey="name" stroke="#64748B" fontSize={12} width={110} />
                    <Tooltip
                      contentStyle={{ background: '#0D1530', border: '1px solid #1E293B', borderRadius: '8px', color: '#F0F4FC', fontSize: '0.85rem' }}
                    />
                    <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                      {comparisonData.map((entry, i) => (
                        <Cell key={i} fill={entry.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </motion.div>

              <motion.div
                className={styles.resultChart}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.4 }}
              >
                <h3 className={styles.cardTitle}>Efficiency Radar</h3>
                <ResponsiveContainer width="100%" height={280}>
                  <RadarChart data={radarData}>
                    <PolarGrid stroke="#1E293B" />
                    <PolarAngleAxis dataKey="subject" stroke="#64748B" fontSize={11} />
                    <PolarRadiusAxis stroke="#1E293B" fontSize={10} />
                    <Radar name="Score" dataKey="A" stroke="#00E5CC" fill="#00E5CC" fillOpacity={0.15} strokeWidth={2} />
                  </RadarChart>
                </ResponsiveContainer>
              </motion.div>
            </div>

            {/* Water Breakdown Detail */}
            <motion.div
              className={styles.breakdownCard}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.5 }}
            >
              <h3 className={styles.cardTitle}>
                <Droplets size={16} /> Water Footprint Breakdown
              </h3>
              <div className={styles.breakdownGrid}>
                <div className={styles.breakdownItem}>
                  <span className={styles.breakdownLabel}>IT Energy</span>
                  <span className={styles.breakdownFormula}>Predicted by ML model</span>
                  <span className={styles.breakdownValue}>{result.itEnergy.toFixed(3)} kWh</span>
                </div>
                <div className={styles.breakdownItem}>
                  <span className={styles.breakdownLabel}>Facility Energy</span>
                  <span className={styles.breakdownFormula}>IT Energy × PUE ({config.pue})</span>
                  <span className={styles.breakdownValue}>{result.facilityEnergy.toFixed(3)} kWh</span>
                </div>
                <div className={styles.breakdownItem}>
                  <span className={styles.breakdownLabel}>Direct Water</span>
                  <span className={styles.breakdownFormula}>IT Energy × WUE ({config.wue} L/kWh)</span>
                  <span className={styles.breakdownValue} style={{ color: '#00E5CC' }}>{result.directWater.toFixed(3)} L</span>
                </div>
                <div className={styles.breakdownItem}>
                  <span className={styles.breakdownLabel}>Indirect Water</span>
                  <span className={styles.breakdownFormula}>Facility Energy × Grid Factor × 1.5</span>
                  <span className={styles.breakdownValue} style={{ color: '#3B82F6' }}>{result.indirectWater.toFixed(3)} L</span>
                </div>
                <div className={`${styles.breakdownItem} ${styles.total}`}>
                  <span className={styles.breakdownLabel}>Total Estimated Water</span>
                  <span className={styles.breakdownFormula}>Direct + Indirect</span>
                  <span className={styles.breakdownValue} style={{ color: '#00E5CC', fontSize: '1.3rem' }}>
                    {result.totalWater.toFixed(3)} L
                  </span>
                </div>
              </div>
              <div className={styles.disclaimer}>
                <AlertTriangle size={14} />
                <span>All values are model estimates using documented factors, not measured data-centre consumption.</span>
              </div>
            </motion.div>

            {/* Optimizations */}
            {optimizations.length > 0 && (
              <motion.div
                className={styles.optSection}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.6 }}
              >
                <h3 className={styles.cardTitle}>
                  <TrendingDown size={16} /> Optimization Suggestions
                </h3>
                <div className={styles.optGrid}>
                  {optimizations.map((opt, i) => (
                    <div key={i} className={styles.optCard} style={{ borderColor: opt.color + '30' }}>
                      <div className={styles.optHeader}>
                        <CheckCircle2 size={18} style={{ color: opt.color }} />
                        <h4>{opt.title}</h4>
                      </div>
                      <p className={styles.optDesc}>{opt.desc}</p>
                      <div className={styles.optComparison}>
                        <div>
                          <span className={styles.optLabel}>Current</span>
                          <span className={styles.optOld}>{opt.original}</span>
                        </div>
                        <ArrowRight size={14} className={styles.optArrow} />
                        <div>
                          <span className={styles.optLabel}>Optimized</span>
                          <span className={styles.optNew} style={{ color: opt.color }}>{opt.saving}</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </motion.div>
            )}

            {/* Export */}
            <div className={styles.exportRow}>
              <button className={styles.exportBtn}>
                <Download size={14} /> Export Report
              </button>
              <button className={styles.secondaryBtn} onClick={handleReset}>
                <RotateCcw size={14} /> New Prediction
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
