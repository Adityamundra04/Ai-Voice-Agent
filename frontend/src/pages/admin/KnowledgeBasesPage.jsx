import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';
import DataTable from './components/DataTable';

const API_BASE = import.meta.env.VITE_BACKEND_URL || '';

export function KnowledgeBasesPage() {
  const { loading: authLoading } = useAuth();
  const [kbs, setKbs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState('');
  const [currentPage, setCurrentPage] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const pageSize = 20;

  useEffect(() => {
    if (!authLoading) {
      fetchKnowledgeBases();
    }
  }, [authLoading, search, currentPage]);

  const fetchKnowledgeBases = async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams({
        page: currentPage,
        page_size: pageSize,
      });
      if (search) params.append('search', search);

      const response = await fetch(`${API_BASE}/api/admin/knowledge-bases?${params}`);
      if (!response.ok) throw new Error('Failed to fetch knowledge bases');
      const data = await response.json();
      setKbs(data.items || []);
      setTotalItems(data.total || 0);
    } catch (err) {
      console.error('Knowledge bases fetch error:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const columns = [
    { key: 'filename', label: 'Document', sortable: true },
    { key: 'organization', label: 'Organization', sortable: true },
    { key: 'customer_name', label: 'Customer', sortable: true },
    { key: 'chars', label: 'Chars', sortable: true, render: (v) => v ? v.toLocaleString() : '0' },
    { key: 'chunks', label: 'Chunks', sortable: true, render: (v) => v || '0' },
    { key: 'indexed_chunks', label: 'Indexed', sortable: true, render: (v) => v || '0' },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (v) => (
        <span className={`status-badge ${v === 'ready' || v === 'indexed' ? 'active' : v === 'processing' ? 'processing' : 'error'}`}>
          {v}
        </span>
      ),
    },
    { key: 'file_path', label: 'File Path', render: (v) => v ? <code className="file-path">{v}</code> : '—' },
    {
      key: 'created_at',
      label: 'Uploaded',
      sortable: true,
      render: (v) => v ? new Date(v).toLocaleDateString() : '—',
    },
  ];

  if (authLoading) return <div className="admin-loading">Loading...</div>;

  return (
    <div className="admin-page knowledge-bases-page">
      <header className="page-header">
        <div className="header-content">
          <h1 className="page-title">Knowledge Bases</h1>
          <p className="page-subtitle">Monitor RAG document ingestion and processing status</p>
        </div>
        <div className="header-actions">
          <button className="btn-primary" disabled>+ Upload Document</button>
        </div>
      </header>

      {error && (
        <div className="error-banner" role="alert">
          <span className="error-icon">⚠️</span>
          <span className="error-text">Failed to load knowledge bases: {error}</span>
          <button className="btn-retry" onClick={fetchKnowledgeBases}>Retry</button>
        </div>
      )}

      <DataTable
        columns={columns}
        data={kbs}
        searchKey={search}
        onSearchChange={setSearch}
        loading={loading}
        totalItems={totalItems}
        currentPage={currentPage}
        onPageChange={setCurrentPage}
        pageSize={pageSize}
        emptyMessage="No knowledge base documents found"
      />
    </div>
  );
}

export default KnowledgeBasesPage;