import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';

const AuthContext = createContext(null);

// Token storage key
const TOKEN_KEY = 'voicevision_tokens';
const ORG_KEY = 'voicevision_active_org';

/**
 * AuthProvider - Manages authentication state, token refresh, and organization context
 * 
 * Features:
 * - Access token + Refresh token storage
 * - Auto-refresh tokens before expiry
 * - Organization switching
 * - WebSocket ticket generation for LiveCall
 * - httpOnly cookie sync (for SSR if needed)
 */
export function AuthProvider({ children }) {
  const [accessToken, setAccessToken] = useState(null);
  const [refreshToken, setRefreshToken] = useState(null);
  const [activeOrgId, setActiveOrgId] = useState(null);
  const [organizations, setOrganizations] = useState([]);
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  
  const refreshTimeoutRef = useRef(null);
  const isRefreshingRef = useRef(false);

  // Load tokens from localStorage on mount
  useEffect(() => {
    const stored = localStorage.getItem(TOKEN_KEY);
    if (stored) {
      try {
        const { access, refresh, orgId, orgs, user: userData } = JSON.parse(stored);
        setAccessToken(access);
        setRefreshToken(refresh);
        setActiveOrgId(orgId);
        setOrganizations(orgs || []);
        setUser(userData);
        if (access) scheduleRefresh(access);
      } catch (e) {
        console.error('Failed to parse stored tokens:', e);
        clearAuth();
      }
    }
    setLoading(false);
  }, []);

  // Persist tokens to localStorage
  const persistTokens = useCallback((tokens) => {
    localStorage.setItem(TOKEN_KEY, JSON.stringify(tokens));
  }, []);

  const clearAuth = useCallback(() => {
    setAccessToken(null);
    setRefreshToken(null);
    setActiveOrgId(null);
    setOrganizations([]);
    setUser(null);
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(ORG_KEY);
    if (refreshTimeoutRef.current) {
      clearTimeout(refreshTimeoutRef.current);
      refreshTimeoutRef.current = null;
    }
  }, []);

  // Schedule token refresh before expiry
  const scheduleRefresh = useCallback((token) => {
    if (refreshTimeoutRef.current) {
      clearTimeout(refreshTimeoutRef.current);
    }
    
    try {
      const payload = JSON.parse(atob(token.split('.')[1]));
      const expiry = payload.exp * 1000; // Convert to milliseconds
      const now = Date.now();
      const timeUntilExpiry = expiry - now;
      
      // Refresh 5 minutes before expiry, or immediately if less than 5 min left
      const refreshIn = Math.max(timeUntilExpiry - 5 * 60 * 1000, 1000);
      
      refreshTimeoutRef.current = setTimeout(() => {
        refreshAccessToken();
      }, refreshIn);
    } catch (e) {
      console.error('Failed to schedule token refresh:', e);
    }
  }, []);

  // Refresh access token using refresh token
  const refreshAccessToken = useCallback(async () => {
    if (isRefreshingRef.current || !refreshToken) return;
    
    isRefreshingRef.current = true;
    try {
      const response = await fetch('/api/auth/refresh', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      
      if (!response.ok) throw new Error('Refresh failed');
      
      const data = await response.json();
      const newTokens = {
        access: data.access_token,
        refresh: data.refresh_token || refreshToken,
        orgId: activeOrgId,
        orgs: organizations,
        user: user,
      };
      
      setAccessToken(data.access_token);
      if (data.refresh_token) setRefreshToken(data.refresh_token);
      persistTokens(newTokens);
      scheduleRefresh(data.access_token);
    } catch (e) {
      console.error('Token refresh failed:', e);
      clearAuth();
      // Redirect to login if needed
      if (window.location.pathname !== '/') {
        window.location.href = '/';
      }
    } finally {
      isRefreshingRef.current = false;
    }
  }, [refreshToken, activeOrgId, organizations, user, persistTokens]);

  // Login with email OTP (existing flow)
  const requestLoginCode = useCallback(async (email) => {
    const response = await fetch('/api/auth/request-code', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email }),
    });
    return response.json();
  }, []);

  const verifyLoginCode = useCallback(async (email, code, name) => {
    const response = await fetch('/api/auth/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, code, name }),
    });
    const data = await response.json();
    if (data.token) {
      // The verify endpoint returns a token directly
      setAccessToken(data.token);
      // We need to decode to get user info
      try {
        const payload = JSON.parse(atob(data.token.split('.')[1]));
        const newUser = { 
          user_id: payload.uid, 
          role: payload.role, 
          email: payload.email 
        };
        setUser(newUser);
      } catch (e) {}
      const newTokens = {
        access: data.token,
        refresh: '', // OTP flow doesn't use refresh tokens currently
        orgId: activeOrgId,
        orgs: organizations,
        user: user,
      };
      persistTokens(newTokens);
      scheduleRefresh(data.token);
    }
    return data;
  }, [activeOrgId, organizations, user, persistTokens]);

  // Admin login
  const adminLogin = useCallback(async (password) => {
    const response = await fetch('/api/admin/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password }),
    });
    const data = await response.json();
    if (data.token) {
      // Admin token is the dashboard password
      setAccessToken(data.token);
      const newTokens = {
        access: data.token,
        refresh: '',
        orgId: activeOrgId,
        orgs: organizations,
        user: { role: 'admin' },
      };
      persistTokens(newTokens);
    }
    return data;
  }, [activeOrgId, organizations]);

  // Logout
  const logout = useCallback(async () => {
    if (accessToken) {
      try {
        await fetch('/api/auth/logout', {
          method: 'POST',
          headers: { 'Authorization': `Bearer ${accessToken}` },
        });
      } catch (e) {
        // Ignore logout errors
      }
    }
    clearAuth();
  }, [accessToken, clearAuth]);

  // Get WebSocket ticket for LiveCall
  const getWSTicket = useCallback(async () => {
    if (!accessToken) throw new Error('No access token');
    
    const response = await fetch('/api/auth/ws-ticket', {
      method: 'POST',
      headers: { 
        'Authorization': `Bearer ${accessToken}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({}),
    });
    
    if (!response.ok) {
      if (response.status === 401) {
        // Token expired, try refresh
        await refreshAccessToken();
        return getWSTicket(); // Retry
      }
      throw new Error('Failed to get WebSocket ticket');
    }
    
    const data = await response.json();
    return data.ticket;
  }, [accessToken, refreshAccessToken]);

  // Fetch user's organizations
  const fetchOrganizations = useCallback(async () => {
    if (!accessToken) return;
    
    try {
      const response = await fetch('/api/organizations', {
        headers: { 'Authorization': `Bearer ${accessToken}` },
      });
      if (response.ok) {
        const data = await response.json();
        setOrganizations(data.items || []);
        // Set first org as active if none selected
        if (!activeOrgId && data.items?.length > 0) {
          const firstOrg = data.items[0];
          setActiveOrgId(firstOrg.id);
          persistTokens({
            access: accessToken,
            refresh: refreshToken,
            orgId: firstOrg.id,
            orgs: data.items,
            user,
          });
        }
      }
    } catch (e) {
      console.error('Failed to fetch organizations:', e);
    }
  }, [accessToken, refreshToken, activeOrgId, user, persistTokens]);

  // Switch active organization
  const switchOrganization = useCallback(async (orgId) => {
    if (!accessToken) return;
    
    try {
      const response = await fetch('/api/auth/switch-organization', {
        method: 'POST',
        headers: { 
          'Authorization': `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ organization_id: orgId }),
      });
      
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.error?.message || 'Failed to switch organization');
      }
      
      const data = await response.json();
      
      // Update tokens with new access token and org info
      setAccessToken(data.access_token);
      setActiveOrgId(data.organization_id);
      
      // Update organizations list if needed
      const org = organizations.find(o => o.id === data.organization_id);
      if (org && !organizations.find(o => o.id === data.organization_id)) {
        setOrganizations(prev => [...prev, org]);
      }
      
      persistTokens({
        access: data.access_token,
        refresh: refreshToken, // Refresh token stays the same
        orgId: data.organization_id,
        orgs: organizations,
        user: { ...user, role: data.role },
      });
      
      // Schedule refresh for new token
      scheduleRefresh(data.access_token);
      
      return data;
    } catch (e) {
      console.error('Failed to switch organization:', e);
      throw e;
    }
  }, [accessToken, refreshToken, organizations, user, persistTokens]);

  // Fetch user profile
  const fetchProfile = useCallback(async () => {
    if (!accessToken) return;
    
    try {
      const response = await fetch('/api/auth/me', {
        headers: { 'Authorization': `Bearer ${accessToken}` },
      });
      if (response.ok) {
        const data = await response.json();
        setUser(data);
        persistTokens({
          access: accessToken,
          refresh: refreshToken,
          orgId: activeOrgId,
          orgs: organizations,
          user: data,
        });
      }
    } catch (e) {
      console.error('Failed to fetch profile:', e);
    }
  }, [accessToken, refreshToken, activeOrgId, organizations, persistTokens]);

  // Fetch organizations on token change
  useEffect(() => {
    if (accessToken && organizations.length === 0) {
      fetchOrganizations();
    }
  }, [accessToken, fetchOrganizations]);

  // Provide auth context
  const value = {
    // State
    accessToken,
    refreshToken,
    activeOrgId,
    organizations,
    user,
    loading,
    error,
    isAuthenticated: !!accessToken,
    
    // Actions
    login: { requestCode: requestLoginCode, verifyCode: verifyLoginCode },
    adminLogin,
    logout,
    getWSTicket,
    fetchOrganizations,
    switchOrganization,
    fetchProfile,
    refreshAccessToken,
    setError,
    clearAuth,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export default AuthContext;