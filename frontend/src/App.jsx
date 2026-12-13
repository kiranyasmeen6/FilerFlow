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
import TaxReturn from './pages/TaxReturn'
import Form114 from './pages/Form114'
import ForgotPassword from './pages/ForgotPassword'
import ResetPassword from './pages/ResetPassword'
import ConsultantVerification from './pages/ConsultantVerification'
import AdminConsultantReview from './pages/AdminConsultants'
import Consultants, { ConsultantPublicPage } from './pages/Consultants'
import TaxRulesManager from './pages/TaxRules'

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
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword />} />
      <Route path="/" element={<Protected><Home /></Protected>} />
      <Route path="/tax-year/:workspaceId" element={<Protected roles={['TAXPAYER']}><Workspace /></Protected>} />
      <Route path="/tax-year/:workspaceId/return" element={<Protected roles={['TAXPAYER']}><TaxReturn /></Protected>} />
      <Route path="/return/:returnId" element={<Protected roles={['TAXPAYER']}><Form114 /></Protected>} />
      <Route path="/document/:documentId" element={<Protected roles={['TAXPAYER']}><DocumentReview /></Protected>} />
      <Route path="/verification" element={<Protected roles={['CONSULTANT']}><ConsultantVerification /></Protected>} />
      <Route path="/consultants" element={<Protected><Consultants /></Protected>} />
      <Route path="/consultants/:consultantId" element={<Protected><ConsultantPublicPage /></Protected>} />
      <Route path="/admin/consultants/:userId" element={<Protected roles={['ADMIN']}><AdminConsultantReview /></Protected>} />
      <Route path="/tax-rules" element={<Protected roles={['CONSULTANT', 'ADMIN']}><div className="page-title"><h1>Tax rules</h1><span className="crumb">Home / Tax rules</span></div><TaxRulesManager /></Protected>} />
      <Route path="/profile" element={<Protected><Profile /></Protected>} />
      <Route path="/help" element={<Protected><Help /></Protected>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
