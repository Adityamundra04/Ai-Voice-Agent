import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import DataTable from './components/DataTable';

const API_BASE = import.meta.env.VITE_BACKEND_URL || '';

export function CustomersPage() {
  const { loading: authLoading } = useAuth();
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const pageSize = 20;

  useEffect(() => {
    if (!authLoading) {
      fetchCustomers();
    }
  }, [authLoading, search, currentPage]);

  const fetchCustomers = async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams({
        page: currentPage,
        page_size: pageSize,
      });
      if (search) params.append('search', search);

      const response = await fetch(`${API_BASE}/api/admin/customers?${params}`);
      if (!response.ok) throw new Error('Failed to fetch customers');
      const data = await response.json();
      setCustomers(data.items || []);
      setTotalItems(data.total || 0);
    } catch (err) {
      console.error('Customers fetch error:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const columns = [
    { key: 'name', label: 'Customer Name', sortable: true },
    { key: 'organization', label: 'Organization', sortable: true },
    { key: 'email', label: 'Email', sortable: true },
    { key: 'agent_count', label: 'AI Agents', sortable: true, render: (v) => v || '0' },
    { key: 'kb_document_count', label: 'KB Docs', sortable: true, render: (v) => v || '0' },
    { key: 'call_count', label: 'Calls', sortable: true, render: (v) => v || '0' },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (v) => (
        <span className={`status-badge ${v === 'active' ? 'active' : 'inactive'}`}>
          {v}
        </span>
      ),
    },
    {
      key: 'created_at',
      label: 'Registered',
      sortable: true,
      render: (v) => v ? new Date(v).toLocaleDateString() : '—',
    },
  ];

  if (authLoading) return <div className="admin-loading">Loading...</div>;

  return (
    <div className="admin-page customers-page">
      <header className="page-header">
        <div className="header-content">
          <h1 className="page-title">Customers</h1>
          <p className="page-subtitle">Manage customer accounts and organizations</p>
        </div>
        <div className="header-actions">
          <button className="btn-primary" disabled>+ Add Customer</button>
        </div>
      </header>

      {error && (
        <div className="error-banner" role="alert">
          <span className="error-icon">⚠️</span>
          <span className="error-text">Failed to load customers: {error}</span>
          <button className="btn-retry" onClick={fetchCustomers}>Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={customers}
        searchKey={search}
        onSearchChange={setSearch}
        loading={loading}
        totalItems={totalItems}
        currentPage={currentPage}
        onPageChange={setCurrentPage}
        pageSize={pageSize}
        emptyMessage="No customers found"
      />
    </div>
  );
}

export default CustomersPage;