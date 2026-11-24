import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';

const API_BASE = import.meta.env.VITE_BACKEND_URL || '';

export function AdminDashboard() {
  const { user, loading: authLoading } = useAuth();
  const [stats, setStats] = useState(null);
  const [recentActivity, setRecentActivity] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!authLoading) {
      fetchDashboardData();
    }
  }, [authLoading]);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      const [statsRes, activityRes, analyticsRes] = await Promise.all([
        fetch(`${API_BASE}/api/admin/stats`),
        fetch(`${API_BASE}/api/admin/activity?limit=10`),
        fetch(`${API_BASE}/api/admin/analytics?days=30`),
      ]);

      if (!statsRes.ok) throw new Error('Failed to fetch stats');
      if (!activityRes.ok) throw new Error('Failed to fetch activity');
      if (!analyticsRes.ok) throw new Error('Failed to fetch analytics');

      const [statsData, activityData, analyticsData] = await Promise.all([
        statsRes.json(),
        activityRes.json(),
        analyticsRes.json(),
      ]);

      setStats(statsData);
      setRecentActivity(activityData.items || []);
      setAnalytics(analyticsData);
    } catch (err) {
      console.error('Dashboard fetch error:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const statCards = [
    {
      key: 'customers',
      label: 'Total Customers',
      value: stats?.total_customers ?? 0,
      icon: '👥',
      trend: '+12%',
      trendLabel: 'vs last month',
      link: '/admin/customers',
    },
    {
      key: 'agents',
      label: 'AI Agents',
      value: stats?.total_agents ?? 0,
      icon: '🤖',
      trend: '+5',
      trendLabel: 'active agents',
      link: '/admin/agents',
    },
    {
      key: 'knowledgeBases',
      label: 'Active Knowledge Bases',
      value: stats?.active_knowledge_bases ?? 0,
      icon: '📚',
      trend: '+3',
      trendLabel: 'this week',
      link: '/admin/knowledge-bases',
    },
    {
      key: 'documents',
      label: 'Total Documents',
      value: stats?.total_documents ?? 0,
      icon: '📄',
      trend: '+27',
      trendLabel: 'indexed',
      link: '/admin/knowledge-bases',
    },
    {
      key: 'calls',
      label: 'Total Calls',
      value: stats?.total_calls ?? 0,
      icon: '📞',
      trend: analytics?.total_calls ? `${analytics.total_calls} (30d)` : '—',
      trendLabel: 'last 30 days',
      link: '/admin/analytics',
    },
    {
      key: 'systemStatus',
      label: 'System Status',
      value: stats?.system_status === 'healthy' ? 'Healthy' : 'Degraded',
      icon: stats?.system_status === 'healthy' ? '✅' : '⚠️',
      variant: stats?.system_status === 'healthy' ? 'success' : 'warning',
      link: '/admin/activity',
    },
  ];

  if (authLoading) {
    return <div className="admin-loading">Loading dashboard...</div>;
  }

  if (loading) {
    return (
      <div className="admin-dashboard">
        <div className="dashboard-skeleton">
          <div className="skeleton-header">
            <div className="skeleton-title"></div>
            <div className="skeleton-subtitle"></div>
          </div>
          <div className="skeleton-grid">
            {[...Array(6)].map((_, i) => <div key={i} className="skeleton-card" />)}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="admin-dashboard">
      {/* Header */}
      <div className="dashboard-header">
        <div className="header-content">
          <h1 className="dashboard-title">Admin Dashboard</h1>
          <p className="dashboard-subtitle">
            Welcome back, {user?.name || 'Admin'}. Here's what's happening with your VoiceVision platform.
          </p>
        </div>
        <div className="header-actions">
          <button className="btn-refresh" onClick={fetchDashboardData} disabled={loading} aria-label="Refresh dashboard">
            <span className={`refresh-icon ${loading ? 'spinning' : ''}`}>⟳</span>
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="error-banner" role="alert">
          <span className="error-icon">⚠️</span>
          <span className="error-text">Failed to load dashboard data: {error}</span>
          <button className="btn-retry" onClick={fetchDashboardData}>Retry</button>
        </div>
      )}

      {/* Stat Cards */}
      <section className="stats-grid" aria-label="Key statistics">
        {statCards.map((stat) => (
          <article key={stat.key} className={`stat-card ${stat.variant || ''}`}>
            <Link to={stat.link} className="stat-link" aria-label={`View ${stat.label} details`}>
              <div className="stat-icon" aria-hidden="true">{stat.icon}</div>
              <div className="stat-content">
                <div className="stat-label">{stat.label}</div>
                <div className="stat-value">{stat.value}</div>
                <div className="stat-trend">
                  <span className="trend-value">{stat.trend}</span>
                  <span className="trend-label">{stat.trendLabel}</span>
                </div>
              </div>
            </Link>
          </article>
        ))}
      </section>

      {/* Quick Actions */}
      <section className="quick-actions" aria-label="Quick actions">
        <h2 className="section-title">Quick Actions</h2>
        <div className="actions-grid">
          <Link to="/admin/customers" className="action-card">
            <span className="action-icon" aria-hidden="true">👥</span>
            <span className="action-label">Manage Customers</span>
            <span className="action-count">{stats?.total_customers ?? 0} customers</span>
          </Link>
          <Link to="/admin/agents" className="action-card">
            <span className="action-icon" aria-hidden="true">🤖</span>
            <span className="action-label">Configure AI Agents</span>
            <span className="action-count">{stats?.total_agents ?? 0} agents</span>
          </Link>
          <Link to="/admin/knowledge-bases" className="action-card">
            <span className="action-icon" aria-hidden="true">📚</span>
            <span className="action-label">Manage Knowledge Bases</span>
            <span className="action-count">{stats?.total_documents ?? 0} documents</span>
          </Link>
          <Link to="/admin/analytics" className="action-card">
            <span className="action-icon" aria-hidden="true">📈</span>
            <span className="action-label">View Analytics</span>
            <span className="action-count">{analytics?.total_calls ?? 0} calls (30d)</span>
          </Link>
        </div>
      </section>

      {/* Recent Activity & Analytics Summary */}
      <section className="dashboard-bottom" aria-label="Recent activity and analytics">
        <div className="bottom-grid">
          {/* Recent Activity */}
          <article className="activity-panel">
            <header className="panel-header">
              <h2 className="panel-title">Recent System Activity</h2>
              <Link to="/admin/activity" className="panel-link">View all</Link>
            </header>
            <div className="activity-list">
              {recentActivity.length > 0 ? (
                recentActivity.map((activity) => (
                  <div key={activity.id} className="activity-item">
                    <div className="activity-icon" aria-hidden="true">📋</div>
                    <div className="activity-content">
                      <div className="activity-action">{activity.action}</div>
                      <div className="activity-meta">
                        <span className="activity-actor">{activity.actor}</span>
                        <span className="activity-time">
                          {activity.timestamp ? new Date(activity.timestamp).toLocaleString() : 'Unknown time'}
                        </span>
                      </div>
                    </div>
                  </div>
                ))
              ) : (
                <div className="activity-empty">
                  <span className="empty-icon" aria-hidden="true">📋</span>
                  <p>No recent activity</p>
                </div>
              )}
            </div>
          </article>

          {/* Analytics Summary */}
          <article className="analytics-panel">
            <header className="panel-header">
              <h2 className="panel-title">30-Day Analytics</h2>
              <Link to="/admin/analytics" className="panel-link">View all</Link>
            </header>
            <div className="analytics-grid">
              <div className="analytics-item">
                <span className="analytics-label">Total Calls</span>
                <span className="analytics-value">{analytics?.total_calls ?? 0}</span>
              </div>
              <div className="analytics-item">
                <span className="analytics-label">Total Minutes</span>
                <span className="analytics-value">{analytics?.total_minutes ?? 0} min</span>
              </div>
              <div className="analytics-item">
                <span className="analytics-label">Total Cost</span>
                <span className="analytics-value">₹{analytics?.total_cost_inr?.toFixed(2) ?? '0.00'}</span>
              </div>
              <div className="analytics-item">
                <span className="analytics-label">Cost/Min</span>
                <span className="analytics-value">₹{analytics?.cost_per_min_inr?.toFixed(2) ?? '0.00'}</span>
              </div>
              <div className="analytics-item">
                <span className="analytics-label">New Customers</span>
                <span className="analytics-value">{analytics?.new_customers ?? 0}</span>
              </div>
              <div className="analytics-item">
                <span className="analytics-label">Docs Uploaded</span>
                <span className="analytics-value">{analytics?.documents_uploaded ?? 0}</span>
              </div>
            </div>

            {/* Call Outcomes */}
            {analytics?.outcomes && Object.keys(analytics.outcomes).length > 0 && (
              <div className="outcomes-section">
                <h3 className="outcomes-title">Call Outcomes</h3>
                <div className="outcomes-list">
                  {Object.entries(analytics.outcomes).map(([outcome, count]) => (
                    <div key={outcome} className="outcome-item">
                      <span className="outcome-name">{outcome}</span>
                      <span className="outcome-count">{count}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Calls per day mini chart */}
            {analytics?.calls_per_day && analytics.calls_per_day.length > 0 && (
              <div className="calls-chart-section">
                <h3 className="chart-title">Calls (Last 30 Days)</h3>
                <div className="calls-mini-chart" role="img" aria-label="Calls per day chart">
                  {analytics.calls_per_day.map((day, i) => (
                    <div
                      key={day.day}
                      className="chart-bar"
                      style={{
                        height: `${Math.max(10, (day.calls / Math.max(1, ...analytics.calls_per_day.map(d => d.calls))) * 100)}%`,
                      }}
                      title={`${day.day}: ${day.calls} calls`}
                    />
                  ))}
                </div>
              </div>
            )}
          </article>
        </div>
      </section>

      {/* Demo Data Notice */}
      <div className="demo-notice" role="note">
        <span className="notice-icon" aria-hidden="true">ℹ️</span>
        <span className="notice-text">
          <strong>Demo Data Notice:</strong> Some statistics may include sample data for demonstration purposes.
          Real production metrics will replace these as the system is used.
        </span>
      </div>
    </div>
  );
}

export default AdminDashboard;