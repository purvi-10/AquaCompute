import { useState, useEffect, useRef, useCallback } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  LayoutDashboard, MessageSquare, User, Cpu,
  Menu, X, Droplets, LogIn, LogOut
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import styles from './Navbar.module.css'

const navItems = [
  { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/predict', label: 'Predict', icon: Cpu },
  { path: '/chat', label: 'Ask AI', icon: MessageSquare },
  { path: '/profile', label: 'Profile', icon: User },
]

export default function Navbar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isAuthenticated, user, logout } = useAuth()
  const [scrolled, setScrolled] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const navRef = useRef<HTMLElement>(null)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20)
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const closeMobile = useCallback(() => setMobileOpen(false), [])

  const handleLogout = () => {
    logout()
    closeMobile()
    navigate('/login')
  }

  return (
    <motion.nav
      ref={navRef}
      className={`${styles.navbar} ${scrolled ? styles.scrolled : ''}`}
      initial={{ y: -80, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className={styles.inner}>
        <Link to="/dashboard" className={styles.logo}>
          <div className={styles.logoIcon}>
            <Droplets size={22} />
          </div>
          <span className={styles.logoText}>AquaCompute</span>
        </Link>

        <div className={styles.desktopNav}>
          {navItems.map(item => {
            const Icon = item.icon
            const active = location.pathname === item.path
            return (
              <Link
                key={item.path}
                to={item.path}
                className={`${styles.navLink} ${active ? styles.active : ''}`}
              >
                <Icon size={16} />
                <span>{item.label}</span>
                {active && (
                  <motion.div
                    className={styles.activeBar}
                    layoutId="navbar-indicator"
                    transition={{ type: 'spring', stiffness: 380, damping: 30 }}
                  />
                )}
              </Link>
            )
          })}
        </div>

        <div className={styles.rightSection}>
          {isAuthenticated ? (
            <div className={styles.userSection}>
              <Link to="/profile" className={styles.userBadge}>
                <span className={styles.userAvatar}>
                  {(user?.name || 'A').charAt(0).toUpperCase()}
                </span>
                <span className={styles.userNameText}>{user?.name?.split(' ')[0] || 'User'}</span>
              </Link>
              <button
                className={styles.logoutBtn}
                onClick={handleLogout}
                title="Sign Out"
              >
                <LogOut size={16} />
              </button>
            </div>
          ) : (
            <Link to="/login" className={styles.loginBtn}>
              <LogIn size={16} />
              <span>Sign In</span>
            </Link>
          )}

          <button
            className={styles.hamburger}
            onClick={() => setMobileOpen(!mobileOpen)}
            aria-label="Toggle menu"
          >
            {mobileOpen ? <X size={22} /> : <Menu size={22} />}
          </button>
        </div>
      </div>

      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            className={styles.mobileMenu}
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.3 }}
          >
            {navItems.map(item => {
              const Icon = item.icon
              const active = location.pathname === item.path
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`${styles.mobileLink} ${active ? styles.active : ''}`}
                  onClick={closeMobile}
                >
                  <Icon size={18} />
                  <span>{item.label}</span>
                </Link>
              )
            })}
            {isAuthenticated ? (
              <button className={styles.mobileLink} onClick={handleLogout}>
                <LogOut size={18} />
                <span>Sign Out ({user?.name || 'User'})</span>
              </button>
            ) : (
              <Link to="/login" className={styles.mobileLink} onClick={closeMobile}>
                <LogIn size={18} />
                <span>Sign In</span>
              </Link>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.nav>
  )
}
