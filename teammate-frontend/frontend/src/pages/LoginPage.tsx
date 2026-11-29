import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Droplets, Mail, Lock, Eye, EyeOff, ArrowRight, ArrowLeft,
  LogOut, AlertCircle, X, Check, ShieldCheck
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import DashboardBackground from '../components/DashboardBackground/DashboardBackground'
import styles from './LoginPage.module.css'

interface MockAccount {
  name: string
  email: string
  avatarText: string
  avatarColor: string
}

const DEFAULT_GOOGLE_ACCOUNTS: MockAccount[] = [
  { name: 'Kaushik', email: 'kaushik@gmail.com', avatarText: 'K', avatarColor: '#4285F4' },
  { name: 'Work Account', email: 'kaushik@aquacompute.dev', avatarText: 'A', avatarColor: '#00E5CC' },
]

export default function LoginPage() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const {
    isAuthenticated,
    user,
    oauthConfig,
    login,
    register,
    loginWithGoogleCode,
    loginWithGitHubCode,
    socialLoginDirect,
    logout,
  } = useAuth()

  const [isLogin, setIsLogin] = useState(true)
  const [showPassword, setShowPassword] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [name, setName] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // OAuth In-Flight state
  const [oauthExchanging, setOauthExchanging] = useState<string | null>(null)

  // Account Chooser Dialog state
  const [activeChooser, setActiveChooser] = useState<'Google' | 'GitHub' | null>(null)
  const [customEmailMode, setCustomEmailMode] = useState(false)
  const [customEmail, setCustomEmail] = useState('')
  const [customName, setCustomName] = useState('')
  const [signingInAs, setSigningInAs] = useState<string | null>(null)

  const redirectUri = typeof window !== 'undefined' ? `${window.location.origin}/login` : 'http://localhost:5173/login'

  // Handle incoming OAuth redirect code
  useEffect(() => {
    const code = searchParams.get('code')
    const state = searchParams.get('state')
    const errorParam = searchParams.get('error')
    const errorDesc = searchParams.get('error_description')

    if (errorParam) {
      const friendlyMsg =
        errorParam === 'access_denied'
          ? 'Google sign-in was cancelled.'
          : (errorDesc || `Authentication failed: ${errorParam}`)
      setError(friendlyMsg)
      try {
        sessionStorage.removeItem('oauth_state_google')
        sessionStorage.removeItem('oauth_state_github')
      } catch {
        // Ignore storage exceptions
      }
      window.history.replaceState({}, '', '/login')
      return
    }

    if (code) {
      let storedGoogleState: string | null = null
      let storedGitHubState: string | null = null
      try {
        storedGoogleState = sessionStorage.getItem('oauth_state_google')
        storedGitHubState = sessionStorage.getItem('oauth_state_github')
      } catch {
        // Ignore storage exceptions
      }

      const isGitHub = state === 'github' || state?.startsWith('github_') || (!state && !searchParams.get('scope')?.includes('google'))
      const providerName = isGitHub ? 'GitHub' : 'Google'

      // Anti-CSRF verification
      if (!isGitHub && state && storedGoogleState) {
        if (state !== storedGoogleState && state !== 'google') {
          setError('Invalid Google OAuth state. Possible CSRF detected.')
          try {
            sessionStorage.removeItem('oauth_state_google')
          } catch {}
          window.history.replaceState({}, '', '/login')
          return
        }
      }
      if (isGitHub && state && storedGitHubState) {
        if (state !== storedGitHubState && state !== 'github') {
          setError('Invalid GitHub OAuth state. Possible CSRF detected.')
          try {
            sessionStorage.removeItem('oauth_state_github')
          } catch {}
          window.history.replaceState({}, '', '/login')
          return
        }
      }

      try {
        sessionStorage.removeItem('oauth_state_google')
        sessionStorage.removeItem('oauth_state_github')
      } catch {}

      setOauthExchanging(providerName)

      const exchange = async () => {
        try {
          if (isGitHub) {
            await loginWithGitHubCode(code, redirectUri)
          } else {
            await loginWithGoogleCode(code, redirectUri)
          }
          window.history.replaceState({}, '', '/login')
          navigate('/dashboard')
        } catch (err) {
          setError(err instanceof Error ? err.message : `${providerName} authorization failed.`)
          window.history.replaceState({}, '', '/login')
        } finally {
          setOauthExchanging(null)
        }
      }

      exchange()
    }
  }, [searchParams, redirectUri, loginWithGoogleCode, loginWithGitHubCode, navigate])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (!email.trim() || !password) {
      setError('Please enter your email and password.')
      return
    }
    if (!isLogin && password.length < 6) {
      setError('Password must be at least 6 characters.')
      return
    }
    setLoading(true)
    try {
      if (isLogin) {
        await login(email.trim(), password)
      } else {
        await register(name.trim() || email.split('@')[0], email.trim(), password)
      }
      navigate('/dashboard')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.')
    } finally {
      setLoading(false)
    }
  }

  const handleOAuthClick = (provider: 'Google' | 'GitHub') => {
    setError(null)
    const isGoogle = provider === 'Google'
    const isConfigured = isGoogle ? oauthConfig?.google?.enabled : oauthConfig?.github?.enabled

    if (isConfigured) {
      // Live Google/GitHub OAuth App Redirect
      if (isGoogle && oauthConfig?.google?.client_id) {
        const stateNonce = 'google_' + (typeof window !== 'undefined' && window.crypto && window.crypto.randomUUID ? window.crypto.randomUUID() : Math.random().toString(36).substring(2))
        try {
          sessionStorage.setItem('oauth_state_google', stateNonce)
        } catch {
          // Ignore storage exceptions
        }
        const authUrl = `https://accounts.google.com/o/oauth2/v2/auth?client_id=${encodeURIComponent(
          oauthConfig.google.client_id
        )}&redirect_uri=${encodeURIComponent(
          redirectUri
        )}&response_type=code&scope=${encodeURIComponent(
          'openid email profile'
        )}&access_type=offline&prompt=select_account&state=${encodeURIComponent(stateNonce)}`
        window.location.href = authUrl
      } else if (!isGoogle && oauthConfig?.github?.client_id) {
        const stateNonce = 'github_' + (typeof window !== 'undefined' && window.crypto && window.crypto.randomUUID ? window.crypto.randomUUID() : Math.random().toString(36).substring(2))
        try {
          sessionStorage.setItem('oauth_state_github', stateNonce)
        } catch {
          // Ignore storage exceptions
        }
        const authUrl = `https://github.com/login/oauth/authorize?client_id=${encodeURIComponent(
          oauthConfig.github.client_id
        )}&redirect_uri=${encodeURIComponent(
          redirectUri
        )}&scope=${encodeURIComponent('read:user user:email')}&state=${encodeURIComponent(stateNonce)}`
        window.location.href = authUrl
      }
    } else {
      // Mock social login is strictly disabled outside development/test mode
      if (!import.meta.env.DEV) {
        setError(`${provider} OAuth is not configured on this server. Please contact an administrator to configure OAuth.`)
        return
      }
      // Open the development Account Chooser dialog
      setActiveChooser(provider)
      setCustomEmailMode(false)
      setCustomEmail('')
      setCustomName('')
      setSigningInAs(null)
    }
  }

  const handleSelectAccount = async (accountName: string, accountEmail: string) => {
    if (!activeChooser) return
    setError(null)
    setSigningInAs(accountEmail)
    try {
      const isGoogle = activeChooser === 'Google'
      await socialLoginDirect(activeChooser, {
        name: accountName,
        email: accountEmail,
        avatar_url: isGoogle
          ? `https://api.dicebear.com/7.x/initials/svg?seed=${encodeURIComponent(accountName)}&backgroundColor=4285f4`
          : 'https://avatars.githubusercontent.com/u/583231?v=4',
      })
      setActiveChooser(null)
      navigate('/dashboard')
    } catch (err) {
      setError(err instanceof Error ? err.message : `${activeChooser} sign-in failed.`)
      setSigningInAs(null)
    }
  }

  return (
    <div className={styles.page}>
      <DashboardBackground />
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

          {/* OAuth Exchange HUD in progress */}
          {oauthExchanging && (
            <motion.div
              className={styles.authHud}
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
            >
              <div className={styles.authHudSpinner} />
              <div className={styles.authHudTitle}>
                Connecting via {oauthExchanging}
              </div>
              <p className={styles.authHudDesc}>
                Verifying your account and preparing your telemetry dashboard...
              </p>
            </motion.div>
          )}

          <div className={styles.formHeader}>
            <h2 className={styles.formTitle}>
              {isLogin ? 'Welcome back' : 'Create account'}
            </h2>
            <p className={styles.formSub}>
              {isLogin
                ? 'Sign in with Google, GitHub, or your email'
                : 'Start measuring your AI environmental footprint'}
            </p>
          </div>

          {/* OAuth Buttons */}
          <div className={styles.oauthRow}>
            <button
              className={styles.oauthBtn}
              onClick={() => handleOAuthClick('Google')}
              type="button"
            >
              <svg width="18" height="18" viewBox="0 0 48 48">
                <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>
                <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>
                <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>
                <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/>
              </svg>
              <span>Google</span>
            </button>

            <button
              className={styles.oauthBtn}
              onClick={() => handleOAuthClick('GitHub')}
              type="button"
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
                <path fillRule="evenodd" clipRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"/>
              </svg>
              <span>GitHub</span>
            </button>
          </div>

          <div className={styles.divider}>
            <span>or continue with email</span>
          </div>

          {/* Email / Password Form */}
          <form className={styles.form} onSubmit={handleSubmit}>
            {error && (
              <div className={styles.errorBanner} role="alert">
                <AlertCircle size={15} />
                <span>{error}</span>
              </div>
            )}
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
            <button
              className={styles.switchBtn}
              type="button"
              onClick={() => {
                setIsLogin(!isLogin)
                setError(null)
              }}
            >
              {isLogin ? 'Register now' : 'Log in'}
            </button>
          </p>
        </div>
      </motion.div>

      {/* ── Google "Choose an account" Dialog ── */}
      <AnimatePresence>
        {activeChooser === 'Google' && (
          <div className={styles.modalBackdrop} onClick={() => setActiveChooser(null)}>
            <motion.div
              className={styles.googleModalCard}
              onClick={e => e.stopPropagation()}
              initial={{ opacity: 0, scale: 0.92, y: 15 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.92, y: 15 }}
              transition={{ duration: 0.2 }}
            >
              <div className={styles.googleHeader}>
                <button
                  className={styles.googleHeaderClose}
                  onClick={() => setActiveChooser(null)}
                  type="button"
                >
                  <X size={18} />
                </button>
                <div className={styles.googleIconLarge}>
                  <svg width="28" height="28" viewBox="0 0 48 48">
                    <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>
                    <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>
                    <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>
                    <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/>
                  </svg>
                </div>
                <h3 className={styles.googleTitle}>Choose an account</h3>
                <p className={styles.googleSubtitle}>to continue to <strong>AquaCompute</strong></p>
              </div>

              <div className={styles.googleAccountsList}>
                {DEFAULT_GOOGLE_ACCOUNTS.map(acc => (
                  <button
                    key={acc.email}
                    className={styles.googleAccountItem}
                    onClick={() => handleSelectAccount(acc.name, acc.email)}
                    disabled={Boolean(signingInAs)}
                    type="button"
                  >
                    <div
                      className={styles.googleAvatar}
                      style={{ background: acc.avatarColor }}
                    >
                      {acc.avatarText}
                    </div>
                    <div className={styles.googleAccountInfo}>
                      <span className={styles.googleAccountName}>{acc.name}</span>
                      <span className={styles.googleAccountEmail}>{acc.email}</span>
                    </div>
                    {signingInAs === acc.email && (
                      <div className={styles.spinner} style={{ width: 16, height: 16, borderColor: '#8AB4F8', borderTopColor: 'transparent' }} />
                    )}
                  </button>
                ))}

                {!customEmailMode ? (
                  <button
                    type="button"
                    className={styles.googleUseAnotherBtn}
                    onClick={() => setCustomEmailMode(true)}
                  >
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
                      <circle cx="12" cy="7" r="4"/>
                    </svg>
                    <span>Use another account</span>
                  </button>
                ) : (
                  <div className={styles.googleCustomEmailForm}>
                    <input
                      type="email"
                      className={styles.googleCustomInput}
                      placeholder="Email or phone"
                      value={customEmail}
                      onChange={e => setCustomEmail(e.target.value)}
                      autoFocus
                    />
                    <input
                      type="text"
                      className={styles.googleCustomInput}
                      placeholder="Your Name (optional)"
                      value={customName}
                      onChange={e => setCustomName(e.target.value)}
                    />
                    <button
                      type="button"
                      className={styles.googleNextBtn}
                      disabled={!customEmail.trim() || Boolean(signingInAs)}
                      onClick={() =>
                        handleSelectAccount(
                          customName.trim() || customEmail.split('@')[0],
                          customEmail.trim()
                        )
                      }
                    >
                      {signingInAs ? 'Signing in...' : 'Next'}
                    </button>
                  </div>
                )}
              </div>

              <div className={styles.googleFooter}>
                To continue, Google will share your name, email address, language preference, and profile picture with AquaCompute.
              </div>
            </motion.div>
          </div>
        )}

        {/* ── GitHub "Authorize AquaCompute" Dialog ── */}
        {activeChooser === 'GitHub' && (
          <div className={styles.modalBackdrop} onClick={() => setActiveChooser(null)}>
            <motion.div
              className={styles.githubModalCard}
              onClick={e => e.stopPropagation()}
              initial={{ opacity: 0, scale: 0.92, y: 15 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.92, y: 15 }}
              transition={{ duration: 0.2 }}
            >
              <div className={styles.githubHeader}>
                <button
                  className={styles.googleHeaderClose}
                  onClick={() => setActiveChooser(null)}
                  type="button"
                >
                  <X size={18} />
                </button>

                <div className={styles.githubLogosRow}>
                  <div className={styles.githubAquaLogoBox}>
                    <Droplets size={26} />
                  </div>
                  <div style={{ color: '#8B949E', fontSize: '1.2rem' }}>✕</div>
                  <div className={styles.githubLogoBox}>
                    <svg width="28" height="28" viewBox="0 0 24 24" fill="currentColor">
                      <path fillRule="evenodd" clipRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z"/>
                    </svg>
                  </div>
                </div>

                <h3 className={styles.githubTitle}>Authorize AquaCompute</h3>
                <p className={styles.githubSubtitle}>
                  AquaCompute by <strong>@aquacompute</strong> wants permission to access your GitHub account
                </p>
              </div>

              <div className={styles.githubBody}>
                <div className={styles.githubUserBox}>
                  <img
                    src="https://avatars.githubusercontent.com/u/583231?v=4"
                    alt="GitHub Avatar"
                    className={styles.githubUserAvatar}
                  />
                  <div className={styles.githubUserInfo}>
                    <span className={styles.githubUserName}>octocat</span>
                    <span className={styles.githubUserEmail}>octocat@github.com</span>
                  </div>
                </div>

                <div className={styles.githubPermissions}>
                  <div className={styles.githubPermItem}>
                    <Check size={16} />
                    <span>Verify your GitHub identity (read-only)</span>
                  </div>
                  <div className={styles.githubPermItem}>
                    <Check size={16} />
                    <span>Access primary and verified email addresses</span>
                  </div>
                  <div className={styles.githubPermItem}>
                    <ShieldCheck size={16} />
                    <span>No repository or code access requested</span>
                  </div>
                </div>

                <button
                  type="button"
                  className={styles.githubAuthorizeBtn}
                  disabled={Boolean(signingInAs)}
                  onClick={() => handleSelectAccount('octocat', 'octocat@github.com')}
                >
                  {signingInAs ? 'Authorizing...' : 'Authorize AquaCompute'}
                </button>
              </div>

              <div className={styles.githubFooter}>
                Authorizing will redirect to <strong>{window.location.origin}/dashboard</strong>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  )
}
