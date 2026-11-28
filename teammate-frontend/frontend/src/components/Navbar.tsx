import { useState, useEffect, useCallback } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { Droplets, ArrowRight, Menu, X, LogOut, LogIn, User } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import styles from './Navbar.module.css'

const navItems = [
  { path: '/dashboard', label: 'Command' },
  { path: '/predict', label: 'Predict' },
  { path: '/chat', label: 'AI Console' },
  { path: '/profile', label: 'Profile' },
]

export default function Navbar() {
  const location = useLocation()
  const navigate = useNavigate()
  const { isAuthenticated, user, logout } = useAuth()
  const [scrolled, setScrolled] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 10)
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
    <>
      <motion.nav
        className={`${styles.navbar} ${scrolled ? styles.scrolled : ''}`}
        initial={{ y: -72, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
      >
        <div className={styles.inner}>
          {/* Logo */}
          <Link to="/" className={styles.logo}>
            <div className={styles.logoIcon}>
              <Droplets size={18} />
            </div>
            <span className={styles.logoText}>AQUACOMPUTE</span>
          </Link>

          {/* Desktop nav */}
          <div className={styles.desktopNav}>
            {navItems.map(item => {
              const active = location.pathname === item.path
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`${styles.navLink} ${active ? styles.active : ''}`}
                >
                  <span>{item.label.toUpperCase()}</span>
                  {active && (
                    <motion.div
                      className={styles.activeBar}
                      layoutId="navbar-indicator"
                      transition={{ type: 'spring', stiffness: 400, damping: 32 }}
                    />
                  )}
                </Link>
              )
            })}
          </div>

          {/* Right section */}
          <div className={styles.rightSection}>
            {isAuthenticated ? (
              <div className={styles.userSection}>
                <Link to="/profile" className={styles.userBadge}>
                  <span className={styles.userAvatar}>
                    {(user?.name || 'A').charAt(0).toUpperCase()}
                  </span>
                  <span className={styles.userNameText}>{user?.name?.split(' ')[0] || 'User'}</span>
                </Link>
                <button className={styles.logoutBtn} onClick={handleLogout} title="Sign Out">
                  <LogOut size={15} />
                </button>
              </div>
            ) : (
              <Link to="/login" className={styles.launchBtn}>
                <LogIn size={14} />
                <span>SIGN IN</span>
                <ArrowRight size={13} />
              </Link>
            )}
            <button
              className={styles.hamburger}
              onClick={() => setMobileOpen(!mobileOpen)}
              aria-label="Toggle menu"
            >
              {mobileOpen ? <X size={21} /> : <Menu size={21} />}
            </button>
          </div>
        </div>

        {/* Mobile drawer */}
        <AnimatePresence>
          {mobileOpen && (
            <motion.div
              className={styles.mobileMenu}
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: 'auto' }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.28 }}
            >
              {navItems.map(item => {
                const active = location.pathname === item.path
                return (
                  <Link
                    key={item.path}
                    to={item.path}
                    className={`${styles.mobileLink} ${active ? styles.active : ''}`}
                    onClick={closeMobile}
                  >
                    {item.label.toUpperCase()}
                  </Link>
                )
              })}
              <div className={styles.mobileDivider} />
              {isAuthenticated ? (
                <button className={styles.mobileLogout} onClick={handleLogout}>
                  <LogOut size={16} />
                  <span>SIGN OUT</span>
                </button>
              ) : (
                <Link to="/login" className={styles.mobileLink} onClick={closeMobile}>
                  <User size={15} />
                  <span>SIGN IN</span>
                </Link>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </motion.nav>
    </>
  )
}
