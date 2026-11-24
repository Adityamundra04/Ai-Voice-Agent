import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import DataTable from './components/DataTable';

const API_BASE = import.meta.env.VITE_BACKEND_URL || '';

export function AgentsPage() {
  const { loading: authLoading } = useAuth();
  const [agents, setAgents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const pageSize = 20;

  useEffect(() => {
    if (!authLoading) {
      fetchAgents();
    }
  }, [authLoading, search, currentPage]);

  const fetchAgents = async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams({
        page: currentPage,
        page_size: pageSize,
      });
      if (search) params.append('search', search);

      const response = await fetch(`${API_BASE}/api/admin/agents?${params}`);
      if (!response.ok) throw new Error('Failed to fetch agents');
      const data = await response.json();
      setAgents(data.items || []);
      setTotalItems(data.total || 0);
    } catch (err) {
      console.error('Agents fetch error:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const columns = [
    { key: 'agent_name', label: 'Agent Name', sortable: true },
    { key: 'customer_name', label: 'Customer', sortable: true },
    { key: 'organization', label: 'Organization', sortable: true },
    { key: 'languages', label: 'Languages', sortable: true },
    { key: 'mode', label: 'Mode', sortable: true, render: (v) => <span className="mode-badge">{v}</span> },
    { key: 'default_language', label: 'Default Lang', sortable: true },
    { key: 'relay_enabled', label: 'Relay', render: (v) => v ? '✅' : '❌' },
    { key: 'kb_document_count', label: 'KB Docs', sortable: true, render: (v) => v || '0' },
    { key: 'call_count', label: 'Calls', sortable: true, render: (v) => v || '0' },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (v) => <span className={`status-badge ${v === 'active' ? 'active' : 'inactive'}`}>{v}</span>,
    },
    {
      key: 'created_at',
      label: 'Created',
      sortable: true,
      render: (v) => v ? new Date(v).toLocaleDateString() : '—',
    },
  ];

  if (authLoading) return <div className="admin-loading">Loading...</div>;

  return (
    <div className="admin-page agents-page">
      <header className="page-header">
        <div className="header-content">
          <h1 className="page-title">AI Agents</h1>
          <p className="page-subtitle">Configure and monitor AI voice agents</p>
        </div>
        <div className="header-actions">
          <button className="btn-primary" disabled>+ Add Agent</button>
        </div>
      </header>

      {error && (
        <div className="error-banner" role="alert">
          <span className="error-icon">⚠️</span>
          <span className="error-text">Failed to load agents: {error}</span>
          <button className="btn-retry" onClick={fetchAgents}>Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={agents}
        searchKey={search}
        onSearchChange={setSearch}
        loading={loading}
        totalItems={totalItems}
        currentPage={currentPage}
        onPageChange={setCurrentPage}
        pageSize={pageSize}
        emptyMessage="No AI agents found"
      />
    </div>
  );
}

export default AgentsPage;