import { Routes, Route, Navigate } from 'react-router-dom'
import { Layout } from './components/Layout'
import { ErrorBoundary } from './components/ErrorBoundary'
import { Dashboard } from './pages/Dashboard'
import { Calls } from './pages/Calls'
import { Costs } from './pages/Costs'
import { Quality } from './pages/Quality'
import { Cases } from './pages/Cases'
import { Patterns } from './pages/Patterns'
import { Projects, ProjectDetail } from './pages/Projects'
import { Review } from './pages/Review'
import { Routing } from './pages/Routing'
import { Settings } from './pages/Settings'
import { MIP, MIPDetail } from './pages/MIP'

export default function App() {
  return (
    <ErrorBoundary>
      <Layout>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/calls" element={<Calls />} />
          <Route path="/costs" element={<Costs />} />
          <Route path="/quality" element={<Quality />} />
          <Route path="/cases" element={<Cases />} />
          <Route path="/patterns" element={<Patterns />} />
          <Route path="/review" element={<Review />} />
          <Route path="/routing" element={<Routing />} />
          <Route path="/projects" element={<Projects />} />
          <Route path="/projects/:id" element={<ProjectDetail />} />
          <Route path="/mip" element={<MIP />} />
          <Route path="/mip/:id" element={<MIPDetail />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </ErrorBoundary>
  )
}
