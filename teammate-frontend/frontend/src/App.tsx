import { Routes, Route, useLocation, Navigate } from 'react-router-dom'
import { AnimatePresence } from 'framer-motion'
import { AuthProvider, useAuth } from './context/AuthContext'
import { ChatProvider } from './context/ChatContext'
import LandingPage from './pages/LandingPage'
import Dashboard from './pages/Dashboard'
import AIChatbot from './pages/AIChatbot'
import LoginPage from './pages/LoginPage'
import ProfilePage from './pages/ProfilePage'
import PredictionEngine from './pages/PredictionEngine'
import Navbar from './components/Navbar'
import PageTransition from './components/PageTransition'

function ProtectedProfile() {
  const { isAuthenticated } = useAuth()
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }
  return <ProfilePage />
}

function MainApp() {
  const location = useLocation()
  const hideNavbar = location.pathname === '/' || location.pathname === '/login'

  return (
    <>
      {!hideNavbar && <Navbar />}
      <AnimatePresence mode="wait">
        <Routes location={location} key={location.pathname}>
          <Route path="/" element={<PageTransition><LandingPage /></PageTransition>} />
          <Route path="/dashboard" element={<PageTransition><Dashboard /></PageTransition>} />
          <Route path="/chat" element={<PageTransition><AIChatbot /></PageTransition>} />
          <Route path="/login" element={<PageTransition><LoginPage /></PageTransition>} />
          <Route path="/profile" element={<PageTransition><ProtectedProfile /></PageTransition>} />
          <Route path="/predict" element={<PageTransition><PredictionEngine /></PageTransition>} />
        </Routes>
      </AnimatePresence>
    </>
  )
}

function App() {
  return (
    <AuthProvider>
      <ChatProvider>
        <MainApp />
      </ChatProvider>
    </AuthProvider>
  )
}

export default App
