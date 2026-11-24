import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import DataTable from './components/DataTable';

const API_BASE = import.meta.env.VITE_BACKEND_URL || '';

export function AnalyticsPage() {
  const { loading: authLoading } = useAuth();
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [period, setPeriod] = useState(30);

  useEffect(() => {
    if (!authLoading) {
      fetchAnalytics();
    }
  }, [authLoading, period]);

  const fetchAnalytics = async () => {
    try {
      setLoading(true);
      const response = await fetch(`${API_BASE}/api/admin/analytics?days=${period}`);
      if (!response.ok) throw new Error('Failed to fetch analytics');
      const data = await response.json();
      setAnalytics(data);
    } catch (err) {
      console.error('Analytics fetch error:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (authLoading) return <div className="admin-loading">Loading...</div>;

  return (
    <div className="admin-page analytics-page">
      <header className="page-header">
        <div className="header-content">
          <h1 className="page-title">Usage & Analytics</h1>
          <p className="page-subtitle">System-wide usage metrics and performance analytics</p>
        </div>
        <div className="header-actions">
          <select
            value={period}
            onChange={(e) => setPeriod(Number(e.target.value))}
            className="period-select"
            aria-label="Select time period"
          >
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>
          <button className="btn-secondary" onClick={fetchAnalytics} disabled={loading}>
            {loading ? '⟳ Refreshing...' : '⟳ Refresh'}
          </button>
        </div>
      </header>

      {error && (
        <div className="error-banner" role="alert">
          <span className="error-icon">⚠️</span>
          <span className="error-text">Failed to load analytics: {error}</span>
          <button className="btn-retry" onClick={fetchAnalytics}>Retry</button>
        </div>
      )}

      {analytics && (
        <>
          {/* Summary Cards */}
          <section className="stats-grid" aria-label="Analytics summary">
            <article className="stat-card">
              <Link className="stat-link">
                <div className="stat-icon" aria-hidden="true">📞</div>
                <div className="stat-content">
                  <div className="stat-label">Total Calls</div>
                  <div className="stat-value">{analytics.total_calls}</div>
                  <div className="stat-trend">
                    <span className="trend-value">{analytics.period_days}d</span>
                    <span className="trend-label">period</span>
                  </div>
                </div>
              </Link>
            </article>

            <article className="stat-card">
              <Link className="stat-link">
                <div className="stat-icon" aria-hidden="true">⏱️</div>
                <div className="stat-content">
                  <div className="stat-label">Total Minutes</div>
                  <div className="stat-value">{analytics.total_minutes}</div>
                  <div className="stat-trend">
                    <span className="trend-value">~{Math.round(analytics.total_minutes / Math.max(1, analytics.total_calls))} min/call</span>
                    <span className="trend-label">avg duration</span>
                  </div>
                </div>
              </Link>
            </article>

            <article className="stat-card">
              <Link className="stat-link">
                <div className="stat-icon" aria-hidden="true">💰</div>
                <div className="stat-content">
                  <div className="stat-label">Total Cost</div>
                  <div className="stat-value">₹{analytics.total_cost_inr.toFixed(2)}</div>
                  <div className="stat-trend">
                    <span className="trend-value">₹{analytics.cost_per_min_inr.toFixed(2)}/min</span>
                    <span className="trend-label">cost per minute</span>
                  </div>
                </div>
              </Link>
            </article>

            <article className="stat-card">
              <Link className="stat-link">
                <div className="stat-icon" aria-hidden="true">👥</div>
                <div className="stat-content">
                  <div className="stat-label">New Customers</div>
                  <div className="stat-value">{analytics.new_customers}</div>
                  <div className="stat-trend">
                    <span className="trend-label">{analytics.period_days}-day period</span>
                  </div>
                </div>
              </Link>
            </article>

            <article className="stat-card">
              <Link className="stat-link">
                <div className="stat-icon" aria-hidden="true">🤖</div>
                <div className="stat-content">
                  <div className="stat-label">Active Agents</div>
                  <div className="stat-value">{analytics.active_agents}</div>
                  <div className="stat-trend">
                    <span className="trend-label">business mode</span>
                  </div>
                </div>
              </Link>
            </article>

            <article className="stat-card">
              <Link className="stat-link">
                <div className="stat-icon" aria-hidden="true">📄</div>
                <div className="stat-content">
                  <div className="stat-label">Docs Uploaded</div>
                  <div className="stat-value">{analytics.documents_uploaded}</div>
                  <div className="stat-trend">
                    <span className="trend-label">{analytics.period_days}-day period</span>
                  </div>
                </div>
              </Link>
            </article>
          </section>

          {/* Calls Chart */}
          <section className="chart-section" aria-label="Calls per day chart">
            <h2 className="section-title">Calls Per Day ({period} days)</h2>
            <div className="chart-container">
              {analytics.calls_per_day && analytics.calls_per_day.length > 0 ? (
                <div className="bar-chart" role="img" aria-label={`Calls per day over ${period} days`}>
                  {analytics.calls_per_day.map((day) => {
                    const maxCalls = Math.max(1, ...analytics.calls_per_day.map(d => d.calls));
                    const height = Math.max(4, (day.calls / maxCalls) * 100);
                    return (
                      <div
                        key={day.day}
                        className="chart-bar-wrapper"
                        style={{ '--bar-height': `${height}%` }}
                        title={`${day.day}: ${day.calls} calls`}
                      >
                        <div className="chart-bar" style={{ height: `${height}%` }} />
                        <span className="chart-label">{day.day.split('-').slice(1).join('-')}</span>
                        <span className="chart-value">{day.calls}</span>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="chart-empty">No call data for this period</div>
              )}
            </div>
          </section>

          {/* Call Outcomes */}
          <section className="outcomes-section" aria-label="Call outcomes">
            <h2 className="section-title">Call Outcomes</h2>
            <div className="outcomes-grid">
              {Object.entries(analytics.outcomes || {}).map(([outcome, count]) => (
                <article key={outcome} className="outcome-card">
                  <span className="outcome-name">{outcome}</span>
                  <span className="outcome-count">{count}</span>
                  <span className="outcome-percent">
                    {((count / analytics.total_calls) * 100).toFixed(1)}%
                  </span>
                </article>
              ))}
            </div>
          </section>

          {/* Cost Breakdown */}
          <section className="cost-section" aria-label="Cost breakdown">
            <h2 className="section-title">Cost Breakdown</h2>
            <div className="cost-grid">
              <div className="cost-item">
                <span className="cost-label">Total Cost</span>
                <span className="cost-value">₹{analytics.total_cost_inr.toFixed(2)}</span>
              </div>
              <div className="cost-item">
                <span className="cost-label">TTS Characters</span>
                <span className="cost-value">{analytics.total_tts_chars.toLocaleString()}</span>
              </div>
              <div className="cost-item">
                <span className="cost-label">LLM Tokens</span>
                <span className="cost-value">{analytics.total_llm_tokens.toLocaleString()}</span>
              </div>
              <div className="cost-item">
                <span className="cost-label">Cost/Minute</span>
                <span className="cost-value">₹{analytics.cost_per_min_inr.toFixed(2)}</span>
              </div>
            </div>
          </section>

          {/* Growth Metrics */}
          <section className="growth-section" aria-label="Growth metrics">
            <h2 className="section-title">Growth Metrics</h2>
            <div className="growth-grid">
              <div className="growth-item">
                <span className="growth-label">New Customers</span>
                <span className="growth-value">{analytics.new_customers}</span>
              </div>
              <div className="growth-item">
                <span className="growth-label">Active Agents</span>
                <span className="growth-value">{analytics.active_agents}</span>
              </div>
              <div className="growth-item">
                <span className="growth-label">Documents Uploaded</span>
                <span className="growth-value">{analytics.documents_uploaded}</span>
              </div>
              <div className="growth-item">
                <span className="growth-label">Total Calls</span>
                <span className="growth-value">{analytics.total_calls}</span>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}

export default AnalyticsPage;