import React from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import AgentDashboard from './pages/AgentDashboard'
import AnalyticsPage from './pages/AnalyticsPage'
import DemoPage from './pages/DemoPage'
import Layout from './components/Layout'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Navigate to="/demo" replace />} />
          <Route path="demo" element={<DemoPage />} />
          <Route path="dashboard" element={<AgentDashboard />} />
          <Route path="analytics" element={<AnalyticsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
