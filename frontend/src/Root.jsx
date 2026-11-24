import React from 'react';
import { BrowserRouter, Routes, Route, Link, Navigate } from 'react-router-dom';
import App from './App';
import LiveCall from './components/LiveCall';
import StartPage from './components/StartPage';
import ProjectInquiry from './components/ProjectInquiry';
import KnowledgeBase from './components/KnowledgeBase';
import { AdminLayout } from './pages/admin/AdminLayout';
import { AdminDashboard } from './pages/admin/AdminDashboard';
import { CustomersPage } from './pages/admin/CustomersPage';
import { AgentsPage } from './pages/admin/AgentsPage';
import { KnowledgeBasesPage } from './pages/admin/KnowledgeBasesPage';
import { AnalyticsPage } from './pages/admin/AnalyticsPage';
import { ActivityPage } from './pages/admin/ActivityPage';
import { SettingsPage } from './pages/admin/SettingsPage';
import { AuthProvider } from './context/AuthContext';

function Root() {
  return (
    <BrowserRouter>
      <div className="app-root">
        <AuthProvider>
          <Routes>
            {/* Landing page - shows StartPage with preloader */}
            <Route path="/" element={<StartPage />} />

            {/* Project Inquiry Page */}
            <Route path="/start-project" element={<ProjectInquiry />} />

            {/* Voice agent dashboards */}
            <Route path="/app/live" element={<AppShell mode="live" />} />
            <Route path="/app/ptt" element={<AppShell mode="ptt" />} />
            <Route path="/app/kb" element={<KnowledgeBase />} />

            {/* Admin Dashboard */}
            <Route element={<AdminLayout />}>
              <Route path="/admin" element={<AdminDashboard />} />
              <Route path="/admin/customers" element={<CustomersPage />} />
              <Route path="/admin/agents" element={<AgentsPage />} />
              <Route path="/admin/knowledge-bases" element={<KnowledgeBasesPage />} />
              <Route path="/admin/analytics" element={<AnalyticsPage />} />
              <Route path="/admin/activity" element={<ActivityPage />} />
              <Route path="/admin/settings" element={<SettingsPage />} />
            </Route>

            {/* Fallback - redirect to home */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AuthProvider>
      </div>
    </BrowserRouter>
  );
}

// Shared shell for the voice agent dashboards
function AppShell({ mode }) {
  return (
    <div className="app-shell">
      <nav className="mode-tabs glass-card" aria-label="Voice agent modes">
        <Link to="/app/live" className={`mode-tab ${mode === 'live' ? 'active' : ''} btn-3d`}>
          <span className="mode-tab__icon" aria-hidden="true">📞</span>
          <span className="mode-tab__label">Live call</span>
        </Link>
        <span className="mode-tabs__divider" aria-hidden="true" />
        <Link to="/app/ptt" className={`mode-tab ${mode === 'ptt' ? 'active' : ''} btn-3d`}>
          <span className="mode-tab__icon" aria-hidden="true">🎤</span>
          <span className="mode-tab__label">Push-to-talk</span>
        </Link>
      </nav>
      {mode === 'live' ? <LiveCall /> : <App />}
    </div>
  );
}

export default Root;