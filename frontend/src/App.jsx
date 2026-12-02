import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './components/Layout'
import Login from './pages/Login'
import Register from './pages/Register'
import Dashboard from './pages/Dashboard'
import Workspace from './pages/Workspace'
import DocumentReview from './pages/DocumentReview'
import Profile from './pages/Profile'
import ConsultantHome from './pages/ConsultantHome'
import AdminHome from './pages/AdminHome'
import Help from './pages/Help'

function Protected({ roles, children }) {
  const { me, loading } = useAuth()
  if (loading) return <div className="page-loading">Loading...</div>
  if (!me) return <Navigate to="/login" replace />
  if (roles && !roles.includes(me.user.role)) return <Navigate to="/" replace />
  return <Layout>{children}</Layout>
}

function Home() {
  const { me } = useAuth()
  if (me?.user.role === 'ADMIN') return <AdminHome />
  if (me?.user.role === 'CONSULTANT') return <ConsultantHome />
  return <Dashboard />
}

export default function App() {
  const { me } = useAuth()
  return (
    <Routes>
      <Route path="/login" element={me ? <Navigate to="/" replace /> : <Login />} />
      <Route path="/register" element={me ? <Navigate to="/" replace /> : <Register />} />
      <Route path="/" element={<Protected><Home /></Protected>} />
      <Route path="/tax-year/:workspaceId" element={<Protected roles={['TAXPAYER']}><Workspace /></Protected>} />
      <Route path="/document/:documentId" element={<Protected roles={['TAXPAYER']}><DocumentReview /></Protected>} />
      <Route path="/profile" element={<Protected><Profile /></Protected>} />
      <Route path="/help" element={<Protected><Help /></Protected>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
