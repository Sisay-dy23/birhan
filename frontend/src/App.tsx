import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { useAuth } from './context/AuthContext'
import Landing from './pages/Landing'
import Login from './pages/Login'
import Register from './pages/Register'
import Dashboard from './pages/Dashboard'
import SmeProfile from './pages/SmeProfile'
import SmesList from './pages/SmesList'
import Credit from './pages/Credit'
import Marketplace from './pages/Marketplace'
import Applications from './pages/Applications'
import Projects from './pages/Projects'
import ProjectDetail from './pages/ProjectDetail'
import Alerts from './pages/Alerts'
import Analytics from './pages/Analytics'
import Admin from './pages/Admin'
import TrustCenter from './pages/TrustCenter'
import Verification from './pages/Verification'

function Protected({ children, roles }: { children: JSX.Element; roles?: string[] }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">Loading…</div>
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to="/app/dashboard" replace />
  return children
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/app" element={<Protected><Layout /></Protected>}>
        <Route index element={<Navigate to="/app/dashboard" replace />} />
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="profile" element={<Protected roles={['sme']}><SmeProfile /></Protected>} />
        <Route path="trust" element={<TrustCenter />} />
        <Route path="verification" element={<Protected roles={['admin', 'credit_officer']}><Verification /></Protected>} />
        <Route path="verification/:id" element={<Protected roles={['admin', 'credit_officer']}><Verification /></Protected>} />
        <Route path="smes" element={<Protected roles={['admin', 'credit_officer', 'monitoring_officer', 'fi_partner']}><SmesList /></Protected>} />
        <Route path="smes/:id" element={<Protected roles={['admin', 'credit_officer', 'monitoring_officer', 'fi_partner']}><SmeProfile /></Protected>} />
        <Route path="credit" element={<Credit />} />
        <Route path="credit/:assessmentId" element={<Credit />} />
        <Route path="marketplace" element={<Marketplace />} />
        <Route path="applications" element={<Applications />} />
        <Route path="projects" element={<Projects />} />
        <Route path="projects/:id" element={<ProjectDetail />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="analytics" element={<Protected roles={['admin', 'credit_officer', 'monitoring_officer', 'fi_partner']}><Analytics /></Protected>} />
        <Route path="admin" element={<Protected roles={['admin']}><Admin /></Protected>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
