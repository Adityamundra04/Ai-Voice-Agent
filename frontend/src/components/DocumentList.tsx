import React from 'react';
import { KBDocument } from '../../db/models';

interface DocumentListProps {
  documents: KBDocument[];
  onDelete: (docId: string) => void;
  uploading: boolean;
}

const DocumentList: React.FC<DocumentListProps> = ({ documents, onDelete, uploading }) => {
  const formatDate = (dateStr?: string) => {
    if (!dateStr) return '-';
    return new Date(dateStr).toLocaleDateString('en-US', { 
      year: 'numeric', month: 'short', day: 'numeric' 
    });
  };

  const getStatusBadge = (doc: KBDocument) => {
    if (doc.error) return <span className="status-badge error">Error: {doc.error}</span>;
    if (doc.status === 'processing') return <span className="status-badge processing">Processing</span>;
    if (doc.status === 'completed') return <span className="status-badge success">Completed</span>;
    if (doc.chunks > 0) return <span className="status-badge success">Ready ({doc.chunks} chunks)</span>;
    return <span className="status-badge pending">Processing...</span>;
  };

  if (!documents.length) {
    return (
      <div className="kb-empty glass-card">
        <svg className="empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="2" y="3" width="20" height="14" rx="2"/>
          <path d="M22 4H12"/>
          <polyline points="22 17 18 21 22 21"/>
          <rect x="1" y="5" width="15" height="14" rx="2"/>
          <path d="M22 17 18 21 22 21"/>
          <line x1="2" y1="9" x2="22" y2="9"/>
        </svg>
        <h3>No Documents Yet</h3>
        <p>Upload your first PDF to get started</p>
      </div>
    );
  }

  return (
    <div className="documents-grid">
      {documents.map(doc => (
        <article key={doc.id} className="document-card glass-card">
          <div className="document-header">
            <span className="document-filename">{doc.filename}</span>
            {getStatusBadge(doc)}
          </div>
          <div className="document-meta">
            <span>{doc.chunks} chunks</span>
            <span>{doc.chars.toLocaleString()} chars</span>
            <span>{formatDate(doc.created_at)}</span>
          </div>
          <div className="document-actions">
            <button 
              className="vv-btn vv-btn--ghost vv-btn--sm" 
              onClick={() => onDelete(doc.id)}
              disabled={uploading}
            >
              Delete
            </button>
          </div>
        </article>
      ))}
    </div>
  );
};

export default DocumentList;