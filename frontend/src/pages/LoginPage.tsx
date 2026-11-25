import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Droplets, Mail, Lock, Eye, EyeOff, ArrowRight, ArrowLeft, LogOut } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import styles from './LoginPage.module.css'

export default function LoginPage() {
  const navigate = useNavigate()
  const { isAuthenticated, user, login, logout } = useAuth()
  const [isLogin, setIsLogin] = useState(true)
  const [showPassword, setShowPassword] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!email || !password) return
    setLoading(true)
    setTimeout(() => {
      login(email, name)
      setLoading(false)
      navigate('/dashboard')
    }, 800)
  }

  const handleSocialLogin = (provider: string) => {
    setLoading(true)
    setTimeout(() => {
      login(`${provider.toLowerCase()}user@aquacompute.dev`, `${provider} User`)
      setLoading(false)
      navigate('/dashboard')
    }, 600)
  }

  return (
    <div className={styles.page}>
      {/* Left Panel — Branding */}
      <motion.div
        className={styles.leftPanel}
        initial={{ opacity: 0, x: -40 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className={styles.brandContent}>
          <Link to="/dashboard" className={styles.backLink}>
            <ArrowLeft size={16} />
            <span>Back to Dashboard</span>
          </Link>

          <div className={styles.logoRow}>
            <div className={styles.logoIcon}>
              <Droplets size={28} />
            </div>
            <span className={styles.logoText}>AquaCompute</span>
          </div>

          <h1 className={styles.brandTitle}>
            Measure the
            <span className={styles.highlight}> invisible cost </span>
            of intelligence.
          </h1>

          <p className={styles.brandDesc}>
            Track, predict, and optimize the water and carbon footprint
            of your AI workloads — with real data and transparent methodology.
          </p>

          <div className={styles.stats}>
            {[
              { value: '10K+', label: 'Predictions run' },
              { value: '2.3M L', label: 'Water tracked' },
              { value: '156T', label: 'CO₂ measured' },
            ].map((s, i) => (
              <div key={i} className={styles.stat}>
                <span className={styles.statVal}>{s.value}</span>
                <span className={styles.statLabel}>{s.label}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Background decorations */}
        <div className={styles.bgCircle1} />
        <div className={styles.bgCircle2} />
        <div className={styles.bgGrid} />
      </motion.div>

      {/* Right Panel — Form */}
      <motion.div
        className={styles.rightPanel}
        initial={{ opacity: 0, x: 40 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.8, delay: 0.15, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className={styles.formContainer}>
          {/* Active Session Notification if signed in */}
          {isAuthenticated && (
            <motion.div
              className={styles.signedInBanner}
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4 }}
            >
              <div className={styles.signedInBannerLeft}>
                <div className={styles.bannerStatusDot} />
                <div className={styles.bannerText}>
                  <span className={styles.bannerTitle}>Active Session</span>
                  <span className={styles.bannerUser}>
                    <strong>{user?.name || 'User'}</strong> ({user?.email})
                  </span>
                </div>
              </div>
              <div className={styles.signedInBannerActions}>
                <button
                  type="button"
                  className={styles.bannerDashBtn}
                  onClick={() => navigate('/dashboard')}
                >
                  <span>Dashboard</span>
                  <ArrowRight size={14} />
                </button>
                <button
                  type="button"
                  className={styles.bannerLogoutBtn}
                  onClick={() => logout()}
                  title="Sign out of this session"
                >
                  <LogOut size={14} />
                  <span>Log Out</span>
                </button>
              </div>
            </motion.div>
          )}

          <div className={styles.formHeader}>
            <h2 className={styles.formTitle}>
              {isLogin ? 'Welcome back' : 'Create account'}
            </h2>
            <p className={styles.formSub}>
              {isLogin
                ? 'Enter your credentials to access your dashboard'
                : 'Start measuring your AI environmental footprint'}
            </p>
          </div>

          {/* OAuth Buttons */}
          <div className={styles.oauthRow}>
            <button
              className={styles.oauthBtn}
              onClick={() => handleSocialLogin('Google')}
              type="button"
            >
              <svg width="18" height="18" viewBox="0 0 48 48">
                <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>
                <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>
                <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>
                <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/>
              </svg>
              Google
            </button>
            <button
              className={styles.oauthBtn}
              onClick={() => handleSocialLogin('GitHub')}
              type="button"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
                <path fillRule="evenodd" clipRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"/>
              </svg>
              GitHub
            </button>
          </div>

          <div className={styles.divider}>
            <span>or continue with email</span>
          </div>

          {/* Form */}
          <form className={styles.form} onSubmit={handleSubmit}>
            {!isLogin && (
              <motion.div
                className={styles.field}
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
              >
                <label className={styles.label}>FULL NAME</label>
                <div className={styles.inputWrap}>
                  <input
                    type="text"
                    className={styles.input}
                    placeholder="Your name"
                    value={name}
                    onChange={e => setName(e.target.value)}
                  />
                </div>
              </motion.div>
            )}

            <div className={styles.field}>
              <label className={styles.label}>EMAIL</label>
              <div className={styles.inputWrap}>
                <Mail size={16} className={styles.inputIcon} />
                <input
                  type="email"
                  className={styles.input}
                  placeholder="you@example.com"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className={styles.field}>
              <label className={styles.label}>PASSWORD</label>
              <div className={styles.inputWrap}>
                <Lock size={16} className={styles.inputIcon} />
                <input
                  type={showPassword ? 'text' : 'password'}
                  className={styles.input}
                  placeholder="••••••••"
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  required
                />
                <button
                  type="button"
                  className={styles.eyeBtn}
                  onClick={() => setShowPassword(!showPassword)}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {isLogin && (
              <div className={styles.rememberRow}>
                <label className={styles.checkLabel}>
                  <input type="checkbox" className={styles.checkbox} defaultChecked />
                  <span>Keep me logged in</span>
                </label>
                <button type="button" className={styles.forgotBtn}>Forgot password?</button>
              </div>
            )}

            <motion.button
              className={styles.submitBtn}
              type="submit"
              disabled={loading}
              whileHover={{ scale: 1.01 }}
              whileTap={{ scale: 0.99 }}
            >
              {loading ? (
                <div className={styles.spinner} />
              ) : (
                <>
                  {isLogin ? 'Log in now' : 'Create account'}
                  <ArrowRight size={16} />
                </>
              )}
            </motion.button>
          </form>

          <p className={styles.switchText}>
            {isLogin ? "Don't have an account?" : 'Already have an account?'}
            <button className={styles.switchBtn} onClick={() => setIsLogin(!isLogin)}>
              {isLogin ? 'Register now' : 'Log in'}
            </button>
          </p>
        </div>
      </motion.div>
    </div>
  )
}
