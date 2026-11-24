// ========================================
// VOICEVISION — LOGIN PAGE
// ========================================

import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { gsap } from 'gsap';

export const Login = () => {
  const { adminLogin, login, error: authError, loading: authLoading } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<'admin' | 'otp'>('admin');
  const [password, setPassword] = useState('');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [step, setStep] = useState<'request' | 'verify'>('request');
  const formRef = React.useRef<HTMLFormElement>(null);

  const handleAdminLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await adminLogin(password);
      navigate('/app/kb');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Admin login failed');
    }
  };

  const handleRequestCode = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await login.requestCode(email);
      setStep('verify');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to send code');
    }
  };

  const handleVerifyCode = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await login.verifyCode(email, code, name);
      navigate('/app/kb');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid code');
    }
  };

  // Animate on mount
  React.useEffect(() => {
    gsap.from('.login-card', { opacity: 0, y: 30, duration: 0.6, ease: 'power3.out' });
    gsap.from('.login-input', { opacity: 0, y: 20, stagger: 0.1, duration: 0.5, ease: 'power3.out', delay: 0.2 });
  }, []);

  return (
    <div className="login-page">
      <div className="login-container glass-card">
        <div className="login-header">
          <div className="login-logo">
            <span className="logo-pulse" />
            <span>VOICEVISION</span>
          </div>
          <h1 className="login-title">Welcome Back</h1>
          <p className="login-subtitle">Sign in to access your Knowledge Base</p>
        </div>

        <div className="login-mode-toggle" role="tablist">
          <button
            role="tab"
            aria-selected={mode === 'admin'}
            onClick={() => { setMode('admin'); setError(''); setStep('request'); }}
            className={`login-mode-btn ${mode === 'admin' ? 'active' : ''}`}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
            </svg>
            <span>Admin Login</span>
          </button>
          <button
            role="tab"
            aria-selected={mode === 'otp'}
            onClick={() => { setMode('otp'); setError(''); setStep('request'); }}
            className={`login-mode-btn ${mode === 'otp' ? 'active' : ''}`}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <rect x="2" y="3" width="20" height="14" rx="2"/>
              <path d="M22 4H12"/>
              <polyline points="22 17 18 21 22 21"/>
              <line x1="2" y1="9" x2="22" y2="9"/>
            </svg>
            <span>Email OTP</span>
          </button>
        </div>

        {error && (
          <div className="login-error glass-card" role="alert">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <circle cx="12" cy="12" r="10"/>
              <line x1="12" y1="8" x2="12" y2="12"/>
              <line x1="12" y1="16" x2="12.01" y2="16"/>
            </svg>
            <span>{error}</span>
          </div>
        )}

        {mode === 'admin' ? (
          <form ref={formRef} onSubmit={handleAdminLogin} className="login-form">
            <div className="input-group">
              <label htmlFor="admin-password" className="input-label">Admin Password</label>
              <input
                type="password"
                id="admin-password"
                name="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="login-input vv-input"
                placeholder="Enter admin password"
                required
                autoComplete="current-password"
                disabled={authLoading}
              />
            </div>
            <button type="submit" className="vv-btn vv-btn--primary vv-btn--full" disabled={authLoading}>
              {authLoading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        ) : (
          step === 'request' ? (
            <form ref={formRef} onSubmit={handleRequestCode} className="login-form">
              <div className="input-group">
                <label htmlFor="otp-email" className="input-label">Email Address</label>
                <input
                  type="email"
                  id="otp-email"
                  name="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="login-input vv-input"
                  placeholder="you@example.com"
                  required
                  autoComplete="email"
                  disabled={authLoading}
                />
              </div>
              <button type="submit" className="vv-btn vv-btn--primary vv-btn--full" disabled={authLoading}>
                {authLoading ? 'Sending...' : 'Send Code'}
              </button>
            </form>
          ) : (
            <form ref={formRef} onSubmit={handleVerifyCode} className="login-form">
              <div className="input-group">
                <label htmlFor="otp-name" className="input-label">Your Name</label>
                <input
                  type="text"
                  id="otp-name"
                  name="name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="login-input vv-input"
                  placeholder="John Doe"
                  required
                  autoComplete="name"
                  disabled={authLoading}
                />
              </div>
              <div className="input-group">
                <label htmlFor="otp-code" className="input-label">Verification Code</label>
                <input
                  type="text"
                  id="otp-code"
                  name="code"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  className="login-input vv-input code-input"
                  placeholder="123456"
                  required
                  autoComplete="one-time-code"
                  disabled={authLoading}
                  maxLength={6}
                />
              </div>
              <button type="submit" className="vv-btn vv-btn--primary vv-btn--full" disabled={authLoading}>
                {authLoading ? 'Verifying...' : 'Verify & Sign In'}
              </button>
            </form>
          )
        )}

        <p className="login-hint">
          Demo mode: Use <strong>admin password</strong> from <code>.env</code> (ADMIN_DASHBOARD_PASSWORD)
        </p>
      </div>
    </div>
  );
};

export default Login;