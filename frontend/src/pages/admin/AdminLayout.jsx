import React, { useState, useEffect } from 'react';
import { Outlet, NavLink, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';

const navigation = [
  { path: '/admin', label: 'Overview', icon: '📊' },
  { path: '/admin/customers', label: 'Customers', icon: '👥' },
  { path: '/admin/agents', label: 'AI Agents', icon: '🤖' },
  { path: '/admin/knowledge-bases', label: 'Knowledge Bases', icon: '📚' },
  { path: '/admin/analytics', label: 'Usage & Analytics', icon: '📈' },
  { path: '/admin/activity', label: 'System Activity', icon: '📋' },
  { path: '/admin/settings', label: 'Settings', icon: '⚙️' },
];

export function AdminLayout() {
  const { user, logout, loading: authLoading } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const location = useLocation();

  // Close mobile menu on navigation
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location]);

  if (authLoading) {
    return (
      <div className="admin-layout">
        <div className="admin-loading">Loading...</div>
      </div>
    );
  }

  return (
    <div className="admin-layout">
      {/* Sidebar */}
      <aside className={`admin-sidebar ${sidebarOpen ? 'open' : 'collapsed'} ${mobileMenuOpen ? 'mobile-open' : ''}`}>
        <div className="sidebar-header">
          <div className="sidebar-logo">
            <span className="logo-icon">🎙️</span>
            <span className="logo-text">VoiceVision</span>
            <span className="logo-badge">Admin</span>
          </div>
          <button
            className="sidebar-toggle"
            onClick={() => setSidebarOpen(!sidebarOpen)}
            aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
          >
            {sidebarOpen ? '←' : '→'}
          </button>
        </div>

        <nav className="sidebar-nav" role="navigation" aria-label="Admin navigation">
          <ul>
            {navigation.map((item) => (
              <li key={item.path}>
                <NavLink
                  to={item.path}
                  className={({ isActive }) =>
                    `nav-link ${isActive ? 'active' : ''}`
                  }
                  end={item.path === '/admin'}
                >
                  <span className="nav-icon" aria-hidden="true">{item.icon}</span>
                  <span className="nav-label">{item.label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <div className="sidebar-footer">
          <div className="admin-profile">
            <div className="profile-avatar">
              {user?.email?.charAt(0)?.toUpperCase() || 'A'}
            </div>
            <div className="profile-info">
              <span className="profile-name">{user?.name || 'Admin User'}</span>
              <span className="profile-role">{user?.role || 'Administrator'}</span>
            </div>
          </div>
          <button className="btn-logout" onClick={logout}>
            <span className="btn-icon" aria-hidden="true">🚪</span>
            <span className="btn-text">Logout</span>
          </button>
        </div>
      </aside>

      {/* Mobile sidebar overlay */}
      {mobileMenuOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setMobileMenuOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Mobile menu toggle button */}
      <button
        className="mobile-menu-toggle"
        onClick={() => setMobileMenuOpen(true)}
        aria-label="Open navigation menu"
        aria-expanded={mobileMenuOpen}
      >
        ☰
      </button>

      {/* Main content */}
      <main className="admin-main" role="main">
        <header className="admin-header">
          <div className="header-left">
            <h1 className="page-title">
              {navigation.find(n => location.pathname.startsWith(n.path))?.label || 'Admin'}
            </h1>
            <p className="page-subtitle">
              {new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
            </p>
          </div>
          <div className="header-right">
            <button className="btn-refresh" title="Refresh data" aria-label="Refresh dashboard data">
              ⟳
            </button>
            <button className="btn-sidebar-toggle" onClick={() => setMobileMenuOpen(true)} aria-label="Open menu">
              ☰
            </button>
          </div>
        </header>

        <div className="admin-content">
          <Outlet />
        </div>
      </main>
    </div>
  );
}

export default AdminLayout;