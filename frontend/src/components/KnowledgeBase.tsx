import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';

const API_BASE = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';

export const KnowledgeBase: React.FC = () => {
  const { user } = useAuth();
  const userId = user?.user_id || 'demo-user';
  const [documents, setDocuments] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Upload state
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<Record<string, number>>({});
  const [uploadErrors, setUploadErrors] = useState<Record<string, string>>({});

  // Search state
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [answerResult, setAnswerResult] = useState<any>(null);
  const [answerLoading, setAnswerLoading] = useState(false);
  const [answerError, setAnswerError] = useState<string | null>(null);

  const fetchDocuments = useCallback(async () => {
    try {
      setLoading(true);
      const response = await fetch(`${API_BASE}/api/kb?user_id=${userId}`, {
        cache: 'no-store',
      });
      if (!response.ok) throw new Error('Failed to fetch documents');
      const data = await response.json();
      setDocuments(Array.isArray(data) ? data : (data.documents || data.items || []));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load documents');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(event.target.files || []);
    setSelectedFiles((prev) => [...prev, ...files]);
    event.target.value = '';
  };

  const removeSelectedFile = (index: number) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const clearSelectedFiles = () => {
    setSelectedFiles([]);
  };

  const uploadFile = (file: File, userId: string): Promise<void> => {
    return new Promise<void>((resolve, reject) => {
      const formData = new FormData();
      formData.append('file', file);

      const xhr = new XMLHttpRequest();

      xhr.upload.addEventListener('progress', (event: ProgressEvent) => {
        if (event.lengthComputable) {
          const progress = Math.round((event.loaded / event.total) * 100);
          setUploadProgress((prev) => ({ ...prev, [file.name]: progress }));
        }
      });

      xhr.addEventListener('load', () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          setUploadProgress((prev) => ({ ...prev, [file.name]: 100 }));
          resolve();
        } else {
          reject(new Error(xhr.responseText || 'Upload failed'));
        }
      });
      xhr.addEventListener('error', () => reject(new Error('Network error')));

      xhr.open('POST', `${API_BASE}/api/kb/upload?user_id=${userId}`);
      xhr.send(formData);
    });
  };

  const handleUpload = async () => {
    if (!selectedFiles.length) return;

    setUploading(true);
    setUploadProgress({});
    setUploadErrors({});

    for (const file of selectedFiles) {
      if (file.type !== 'application/pdf' && file.type !== 'text/plain' && !file.name.endsWith('.md') && !file.name.endsWith('.csv')) {
        setUploadErrors((prev) => ({ ...prev, [file.name]: 'Only PDF, TXT, MD, CSV files are supported' }));
        continue;
      }

      if (file.size > 10 * 1024 * 1024) {
        setUploadErrors((prev) => ({ ...prev, [file.name]: 'File size exceeds 10 MB limit' }));
        continue;
      }

      setUploadErrors((prev) => ({ ...prev, [file.name]: null }));
      setUploadProgress((prev) => ({ ...prev, [file.name]: 0 }));

      try {
        await uploadFile(file, userId);
      } catch (err) {
        setUploadErrors((prev) => ({ ...prev, [file.name]: err instanceof Error ? err.message : 'Upload failed' }));
      }
    }

    setUploading(false);
    setSelectedFiles([]);
    setUploadProgress({});
    fetchDocuments();
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;

    setSearchLoading(true);
    setAnswerError(null);
    setSearchResults([]);
    setAnswerResult(null);
    setAnswerError(null);

    try {
      const response = await fetch(`${API_BASE}/api/kb/answer`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query: searchQuery,
          strategy: 'hybrid_rrf',
          top_k: 8,
          user_id: userId,
        }),
      });

      if (!response.ok) throw new Error('Answer generation failed');
      const data = await response.json();
      setAnswerResult(data);
    } catch (err) {
      setAnswerError(err instanceof Error ? err.message : 'Answer generation failed');
    } finally {
      setSearchLoading(false);
    }
  };

  const handleDelete = async (docId: string) => {
    if (!window.confirm('Are you sure you want to delete this document?')) return;

    try {
      const response = await fetch(`${API_BASE}/api/kb/${docId}?user_id=${userId}`, {
        method: 'DELETE',
      });
      if (!response.ok) throw new Error('Failed to delete document');
      fetchDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete document');
    }
  };

  const handleReprocess = async (docId: string) => {
    if (!window.confirm('Are you sure you want to reprocess this document?')) return;

    try {
      const response = await fetch(`${API_BASE}/api/kb/${docId}/reprocess?user_id=${userId}`, {
        method: 'POST',
      });
      if (!response.ok) throw new Error('Failed to reprocess document');
      fetchDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reprocess document');
    }
  };

  const formatDate = (dateStr?: string) => {
    if (!dateStr) return '-';
    return new Date(dateStr).toLocaleDateString('en-US', {
      year: 'numeric', month: 'short', day: 'numeric'
    });
  };

  const getStatusBadge = (doc: any) => {
    if (doc.error) return <span className="status-badge error">Error: {doc.error}</span>;
    if (doc.status === 'processing') return <span className="status-badge pending">Processing...</span>;
    if (doc.status === 'completed' || doc.chunks > 0) return <span className="status-badge success">Ready ({doc.chunks} chunks)</span>;
    return <span className="status-badge pending">Processing...</span>;
  };

  return (
    <div className="kb-page">
      {/* Header */}
      <header className="kb-header">
        <div className="kb-header-content">
          <div className="kb-header-left">
            <div className="kb-logo">
              <span className="kb-logo-icon">🧠</span>
              <span className="kb-logo-text">Knowledge Base</span>
            </div>
            <p className="kb-subtitle">Manage your documents and test retrieval with AI</p>
          </div>
          <div className="kb-header-right">
            <input
              type="file"
              id="kb-file-input"
              accept=".pdf,.txt,.md,.csv"
              multiple
              onChange={handleFileSelect}
              className="hidden"
              disabled={uploading}
            />
            <div className="kb-upload-controls" style={{ display: 'flex', gap: 'var(--space-3)', alignItems: 'center' }}>
              <label htmlFor="kb-file-input" className="vv-btn vv-btn--outline" disabled={uploading || selectedFiles.length > 0}>
                {selectedFiles.length > 0 ? `${selectedFiles.length} file(s) selected` : 'Choose Files'}
              </label>

              {selectedFiles.length > 0 && (
                <div style={{ display: 'flex', gap: 'var(--space-2)' }}>
                  <button
                    type="button"
                    className="vv-btn vv-btn--primary"
                    onClick={handleUpload}
                    disabled={uploading}
                  >
                    {uploading ? 'Uploading...' : 'Upload'}
                  </button>
                  <button
                    type="button"
                    className="vv-btn vv-btn--ghost vv-btn--sm"
                    onClick={clearSelectedFiles}
                    disabled={uploading}
                  >
                    Clear
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      {error && (
        <div className="kb-error glass-card">{error}</div>
      )}

      {selectedFiles.length > 0 && !uploading && (
        <div className="upload-preview glass-card">
          <h4 style={{ margin: '0 0 var(--space-3)', fontSize: '14px', fontWeight: 600 }}>
            Files ready to upload ({selectedFiles.length})
          </h4>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
            {selectedFiles.map((file, index) => (
              <div key={index} className="upload-preview-item" style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: 'var(--space-2) var(--space-3)',
                background: 'var(--bg-soft)',
                borderRadius: 'var(--radius-md)',
                border: '1px solid var(--border)'
              }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)' }}>
                  <span style={{ color: 'var(--coral)', fontSize: '20px' }}>📄</span>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: '14px' }}>{file.name}</div>
                    <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                      {(file.size / 1024 / 1024).toFixed(2)} MB
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  className="vv-btn vv-btn--ghost vv-btn--sm"
                  onClick={() => removeSelectedFile(index)}
                  style={{ padding: 'var(--space-1) var(--space-2)', fontSize: '12px' }}
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {uploading && (
        <div className="upload-progress glass-card">
          {Object.entries(uploadProgress).map(([fileName, progress]) => (
            <div key={fileName} className="upload-item">
              <div className="upload-item-info">
                <span className="upload-filename">{fileName}</span>
                {uploadErrors[fileName] && <span className="upload-error">{uploadErrors[fileName]}</span>}
              </div>
              <div className="progress-bar">
                <div className="progress-fill" style={{ width: `${Math.min(100, Math.max(0, uploadProgress[fileName] || 0))}%` }} />
              </div>
              <span className="progress-text">{uploadProgress[fileName] || 0}%</span>
            </div>
          ))}
        </div>
      )}

      <section className="kb-section">
        <h2 className="section-title">Documents</h2>
        {loading ? (
          <div className="kb-loading glass-card">
            <div className="loader-spinner" />
            <p>Loading documents...</p>
          </div>
        ) : documents.length === 0 ? (
          <div className="kb-empty glass-card">
            <svg className="empty-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <rect x="2" y="3" width="20" height="14" rx="2"/>
              <path d="M22 4H12"/>
              <polyline points="22 17 18 21 22 21"/>
              <line x1="2" y1="9" x2="22" y2="9"/>
            </svg>
            <h3>No Documents Yet</h3>
            <p>Upload your first PDF to get started</p>
          </div>
        ) : (
          <div className="documents-grid">
            {documents.map((doc) => (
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
                    type="button"
                    className="vv-btn vv-btn--ghost vv-btn--sm"
                    onClick={() => handleDelete(doc.id)}
                    disabled={uploading}
                  >
                    Delete
                  </button>
                  <button
                    type="button"
                    className="vv-btn vv-btn--ghost vv-btn--sm"
                    onClick={() => handleReprocess(doc.id)}
                    disabled={uploading}
                  >
                    Reprocess
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="kb-section">
        <header className="section-header">
          <h2 className="section-title">Ask a Question</h2>
          <p className="section-description">Get grounded answers with citations from your documents</p>
        </header>

        <div className="search-interface glass-card">
          <form onSubmit={handleSearch} className="search-form">
            <div className="search-input-group">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Ask a question about your documents... (English or Hindi)"
                className="search-input"
              />
              <button
                type="submit"
                className="vv-btn vv-btn--primary"
                disabled={answerLoading || !searchQuery.trim()}
              >
                {answerLoading ? 'Generating...' : 'Get Answer'}
              </button>
              {searchQuery && (
                <button type="button" onClick={() => { setSearchQuery(''); setAnswerResult(null); setAnswerError(null); }} className="vv-btn vv-btn--ghost vv-btn--sm">
                  Clear
                </button>
              )}
            </div>
            {answerError && <div className="search-error">{answerError}</div>}
          </form>

          {answerResult && (
            <div className="answer-section">
              <div className="answer-header">
                <h3 className="answer-title">Generated Answer</h3>
                <div className="answer-meta">
                  <span className="strategy-badge">{answerResult.retrieval_strategy}</span>
                  <span className={`confidence-badge ${answerResult.confidence >= 0.7 ? 'confidence-high' : answerResult.confidence >= 0.4 ? 'confidence-medium' : 'confidence-low'}`}>
                    Confidence: {(answerResult.confidence * 100).toFixed(0)}%
                  </span>
                  <span className="chunks-badge">
                    {answerResult.retrieved_chunks_count} chunks retrieved
                  </span>
                </div>
              </div>

              {answerResult.abstention_reason && (
                <div className="answer-abstention">
                  <p className="abstention-text">{answerResult.answer}</p>
                  <p className="abstention-reason">Reason: {answerResult.abstention_reason.replace('_', ' ')}</p>
                </div>
              )}

              {!answerResult.abstention_reason && (
                <div className="answer-content">
                  <p className="answer-text">{answerResult.answer}</p>
                </div>
              )}

              {answerResult.citations.length > 0 && (
                <div className="citations-section">
                  <h4 className="citations-title">Sources &amp; Citations</h4>
                  <div className="citations-list">
                    {answerResult.citations.map((citation: any, idx: number) => (
                      <article key={idx} className="citation-item glass-card">
                        <div className="citation-header">
                          <span className="citation-source">{citation.document_filename}</span>
                          <span className="citation-page">{citation.page_number ? `p. ${citation.page_number}` : ''}</span>
                          <span className="citation-score">Score: {(citation.score || 0).toFixed(4)}</span>
                        </div>
                        <div className="citation-claim">
                          <strong>Claim:</strong> {citation.claim || 'General reference'}
                        </div>
                        <details className="citation-evidence">
                          <summary>View supporting evidence</summary>
                          <pre className="evidence-text">{citation.evidence_text}</pre>
                        </details>
                      </article>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="debug-toggle">
            <label>
              <input
                type="checkbox"
                checked={false}
                onChange={() => {}}
              />
              Show raw retrieval results (debug)
            </label>
          </div>
        </div>
      </section>
    </div>
  );
};

export default KnowledgeBase;
