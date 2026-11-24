import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import DataTable from './components/DataTable';

const API_BASE = import.meta.env.VITE_BACKEND_URL || '';

export function ActivityPage() {
  const { loading: authLoading } = useAuth();
  const [activities, setActivities] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const pageSize = 20;

  useEffect(() => {
    if (!authLoading) {
      fetchActivity();
    }
  }, [authLoading, search, currentPage]);

  const fetchActivity = async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams({
        page: currentPage,
        page_size: pageSize,
      });
      if (search) params.append('search', search);

      const response = await fetch(`${API_BASE}/api/admin/activity?${params}`);
      if (!response.ok) throw new Error('Failed to fetch activity');
      const data = await response.json();
      setActivities(data.items || []);
      setTotalItems(data.total || data.items?.length || 0);
    } catch (err) {
      console.error('Activity fetch error:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const columns = [
    { key: 'action', label: 'Action', sortable: true },
    { key: 'actor', label: 'Actor', sortable: true },
    {
      key: 'details',
      label: 'Details',
      render: (v) => v ? (
        <details>
          <summary>View details</summary>
          <pre className="details-pre">{JSON.stringify(v, null, 2)}</pre>
        </details>
      ) : '—',
    },
    {
      key: 'timestamp',
      label: 'Timestamp',
      sortable: true,
      render: (v) => v ? new Date(v).toLocaleString() : '—',
    },
  ];

  if (authLoading) return <div className="admin-loading">Loading...</div>;

  return (
    <div className="admin-page activity-page">
      <header className="page-header">
        <div className="header-content">
          <h1 className="page-title">System Activity</h1>
          <p className="page-subtitle">Recent system events and audit log</p>
        </div>
        <div className="header-actions">
          <button className="btn-secondary" onClick={fetchActivity} disabled={loading}>
            {loading ? '⟳ Refreshing...' : '⟳ Refresh'}
          </button>
        </div>
      </header>

      {error && (
        <div className="error-banner" role="alert">
          <span className="error-icon">⚠️</span>
          <span className="error-text">Failed to load activity: {error}</span>
          <button className="btn-retry" onClick={fetchActivity}>Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={activities}
        searchKey={search}
        onSearchChange={setSearch}
        loading={loading}
        totalItems={totalItems}
        currentPage={currentPage}
        onPageChange={setCurrentPage}
        pageSize={pageSize}
        emptyMessage="No activity recorded"
      />
    </div>
  );
}

export default ActivityPage;