import React, { useState, useEffect } from 'react';
import { useAuth } from '../../context/AuthContext';

const API_BASE = import.meta.env.VITE_BACKEND_URL || '';

export function SettingsPage() {
  const { user, loading: authLoading } = useAuth();
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState(null);
  const [error, setError] = useState(null);

  const settingsSections = [
    {
      id: 'general',
      title: 'General Settings',
      description: 'Platform-wide configuration',
      items: [
        { key: 'platform_name', label: 'Platform Name', type: 'text', value: 'VoiceVision' },
        { key: 'default_language', label: 'Default Language', type: 'select', options: ['en', 'hi', 'en,hi'], value: 'en' },
        { key: 'timezone', label: 'Default Timezone', type: 'text', value: 'Asia/Kolkata' },
        { key: 'maintenance_mode', label: 'Maintenance Mode', type: 'boolean', value: false },
      ],
    },
    {
      id: 'integrations',
      title: 'Integrations',
      description: 'External service connections',
      items: [
        { key: 'twilio_enabled', label: 'Twilio Voice', type: 'boolean', value: true },
        { key: 'whatsapp_enabled', label: 'WhatsApp Relay', type: 'boolean', value: true },
        { key: 'gmail_enabled', label: 'Gmail Integration', type: 'boolean', value: false },
        { key: 'calendar_enabled', label: 'Google Calendar', type: 'boolean', value: false },
      ],
    },
    {
      id: 'limits',
      title: 'Usage Limits',
      description: 'Default limits for new accounts',
      items: [
        { key: 'max_call_duration', label: 'Max Call Duration (seconds)', type: 'number', value: 300 },
        { key: 'max_concurrent_calls', label: 'Max Concurrent Calls', type: 'number', value: 10 },
        { key: 'tts_char_limit', label: 'Monthly TTS Character Limit', type: 'number', value: 1000000 },
        { key: 'kb_storage_limit', label: 'KB Storage Limit (MB)', type: 'number', value: 100 },
      ],
    },
    {
      id: 'security',
      title: 'Security',
      description: 'Authentication and access control',
      items: [
        { key: 'token_expiry_days', label: 'Token Expiry (days)', type: 'number', value: 30 },
        { key: 'require_2fa', label: 'Require 2FA for Admins', type: 'boolean', value: false },
        { key: 'session_timeout', label: 'Session Timeout (minutes)', type: 'number', value: 60 },
        { key: 'audit_log_retention', label: 'Audit Log Retention (days)', type: 'number', value: 90 },
      ],
    },
  ];

  const handleSave = async (sectionId) => {
    setLoading(true);
    setError(null);
    setMessage(null);
    try {
      // In a real implementation, this would call an API endpoint
      await new Promise(resolve => setTimeout(resolve, 500));
      setMessage(`${sectionId} settings saved successfully`);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (authLoading) return <div className="admin-loading">Loading...</div>;

  return (
    <div className="admin-page settings-page">
      <header className="page-header">
        <div className="header-content">
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">Configure platform-wide settings and integrations</p>
        </div>
      </header>

      {message && (
        <div className="success-banner" role="status">
          <span className="success-icon">✅</span>
          <span className="success-text">{message}</span>
        </div>
      )}

      {error && (
        <div className="error-banner" role="alert">
          <span className="error-icon">⚠️</span>
          <span className="error-text">{error}</span>
        </div>
      )}

      <div className="settings-layout">
        <nav className="settings-nav" aria-label="Settings sections">
          {settingsSections.map((section) => (
            <button
              key={section.id}
              className={`settings-nav-item ${section.id === 'general' ? 'active' : ''}`}
              onClick={() => document.getElementById(section.id)?.scrollIntoView({ behavior: 'smooth' })}
            >
              {section.title}
            </button>
          ))}
        </nav>

        <div className="settings-content">
          {settingsSections.map((section) => (
            <section key={section.id} id={section.id} className="settings-section">
              <header className="section-header">
                <h2 className="section-title">{section.title}</h2>
                <p className="section-description">{section.description}</p>
              </header>

              <form className="settings-form" onSubmit={(e) => { e.preventDefault(); handleSave(section.id); }}>
                <div className="form-grid">
                  {section.items.map((item) => (
                    <div key={item.key} className="form-field">
                      <label htmlFor={item.key} className="field-label">
                        {item.label}
                        {item.type === 'boolean' && <span className="optional">(toggle)</span>}
                      </label>
                      {item.type === 'text' && (
                        <input
                          id={item.key}
                          type="text"
                          defaultValue={item.value}
                          className="form-input"
                        />
                      )}
                      {item.type === 'number' && (
                        <input
                          id={item.key}
                          type="number"
                          defaultValue={item.value}
                          className="form-input"
                        />
                      )}
                      {item.type === 'select' && (
                        <select id={item.key} defaultValue={item.value} className="form-select">
                          {item.options?.map((opt) => (
                            <option key={opt} value={opt}>{opt}</option>
                          ))}
                        </select>
                      )}
                      {item.type === 'boolean' && (
                        <label className="toggle-switch">
                          <input
                            id={item.key}
                            type="checkbox"
                            defaultChecked={item.value}
                          />
                          <span className="toggle-slider"></span>
                        </label>
                      )}
                    </div>
                  ))}
                </div>
                <div className="form-actions">
                  <button type="submit" className="btn-primary" disabled={loading}>
                    {loading ? 'Saving...' : 'Save Changes'}
                  </button>
                  <button type="button" className="btn-secondary">Reset to Defaults</button>
                </div>
              </form>
            </section>
          ))}
        </div>
      </div>

      <div className="demo-notice" role="note">
        <span className="notice-icon" aria-hidden="true">ℹ️</span>
        <span className="notice-text">
          <strong>Demo Mode:</strong> Settings changes are not persisted in this demo. 
          A production implementation would connect to backend configuration APIs.
        </span>
      </div>
    </div>
  );
}

export default SettingsPage;