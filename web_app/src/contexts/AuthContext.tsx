import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { tracedFetch } from '../lib/api';
import { clearCachedAuthUser, readCachedAuthUser, writeCachedAuthUser } from '../lib/authUserCache';
import { failedReadSignsOut } from '../lib/authRefresh';
import { startHeldAnalytics, trackAuthReturn } from '../lib/analytics';
import { clearNotice } from '../lib/notice';
import { forgetFollow, rememberFollow, type FollowToKeep } from '../lib/pendingFollow';
import { accountUser } from './accountUser';

interface User {
  id: number;
  email: string;
  username?: string;
  full_name?: string;
  avatar_url?: string;
  oauth_provider?: string;
  state?: string;
  county?: string;
  city?: string;
  school_board?: string;
  profile_completed?: boolean;
  is_admin?: boolean;
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  /** Start sign-in; `returnTo` (a URL on this site) is where it lands afterwards, the home page by default. `follow` is
   *  what the reader pressed Follow on, sent once they are back (#5593). */
  login: (provider: string, returnTo?: string, follow?: FollowToKeep) => void;
  logout: () => void;
  refreshUser: () => Promise<void>;
  isAuthenticated: boolean;
  isLoading: boolean;
  authError: string | null;
  clearAuthError: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

/** The current URL minus the OAuth `token`/`error` params, keeping the page's own scope (`?state=&city=`, CLAUDE.md). */
function urlWithoutAuthParams(): string {
  const params = new URLSearchParams(window.location.search);
  params.delete('token');
  params.delete('error');
  params.delete('auth');
  params.delete('auth_method');
  const q = params.toString();
  return `${window.location.pathname}${q ? `?${q}` : ''}${window.location.hash}`;
}

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [authError, setAuthError] = useState<string | null>(null);

  // Use /api for both dev and prod - Vite proxy handles dev routing
  const API_URL = '/api';

  // Load user from localStorage on mount
  useEffect(() => {
    // Check for token in URL FIRST (OAuth callback)
    const urlParams = new URLSearchParams(window.location.search);
    const urlToken = urlParams.get('token');
    const urlError = urlParams.get('error');
    
    if (urlError) {
      // Show OAuth error to user
      setAuthError(urlError);
      // Clean URL (remove error from address bar)
      window.history.replaceState({}, document.title, urlWithoutAuthParams());
      // Fall through: a failed retry of the callback (e.g. a second load on a
      // phone) must not hide a session the user already has (#1577).
    }
    
    if (urlToken && !urlError) {
      // #2595: one GA4 event per completed sign-in (sign_up for a new account, login otherwise), sent before the URL is cleaned.
      trackAuthReturn(window.location.search);
      localStorage.setItem('auth_token', urlToken);
      clearCachedAuthUser(); // a new sign-in: never reuse the last user's entry
      setToken(urlToken);
      fetchUser(urlToken);
      
      // Clean URL (remove token from address bar)
      window.history.replaceState({}, document.title, urlWithoutAuthParams());
      startHeldAnalytics(); // #4306: only now may GA read the address
      return; // Exit early, fetchUser will handle loading state
    }
    
    // Check for stored token
    const storedToken = localStorage.getItem('auth_token');

    // #5593: signing in failed, or the reader came back without it: what they pressed before is not followed later.
    if (urlError || !storedToken) forgetFollow();

    if (storedToken) {
      setToken(storedToken);
      // #3542: a user fetched with this token in the last hour, in this tab, is used as is.
      const cached = readCachedAuthUser<User>(storedToken);
      if (cached) {
        setUser(accountUser<User>(cached));
        setIsLoading(false);
      } else {
        fetchUser(storedToken);
      }
    } else {
      setIsLoading(false);
    }
  }, []);

  // The browser's Back from a provider can show the page as it was left, with nothing loaded again (#5593).
  useEffect(() => {
    const shownAgain = (e: PageTransitionEvent) => {
      if (e.persisted) forgetFollow();
    };
    window.addEventListener('pageshow', shownAgain);
    return () => window.removeEventListener('pageshow', shownAgain);
  }, []);

  // Only a 401 or 403 signs the person out, never a server problem or a dropped connection (#5514, #5518).
  const fetchUser = async (authToken: string) => {
    const signOut = () => {
      localStorage.removeItem('auth_token');
      clearCachedAuthUser();
      forgetFollow();
      setToken(null);
    };
    try {
      const response = await tracedFetch(`${API_URL}/auth/me`, {
        headers: {
          'Authorization': `Bearer ${authToken}`,
        },
      });

      if (response.ok) {
        const userData = await response.json();
        setUser(accountUser<User>(userData));
        writeCachedAuthUser(authToken, userData);
      } else {
        console.error('❌ Could not read the account, status:', response.status);
        if (failedReadSignsOut(response.status)) signOut();
      }
    } catch (error) {
      console.error('Error fetching user:', error);
      if (failedReadSignsOut(null)) signOut();
    } finally {
      setIsLoading(false);
    }
  };

  const login = (provider: string, returnTo?: string, follow?: FollowToKeep) => {
    clearCachedAuthUser();
    // Every other sign-in drops a follow left over from one the reader gave up on.
    if (follow) rememberFollow(follow);
    else forgetFollow();
    // Redirect to OAuth endpoint. The API only accepts a redirect on this site's origin, so returnTo can't leave it.
    const back = returnTo && returnTo.startsWith(window.location.origin) ? returnTo : window.location.origin;
    const redirectUri = encodeURIComponent(back);
    const authUrl = `${API_URL}/auth/login/${provider}?redirect_uri=${redirectUri}`;
    window.location.href = authUrl;
  };

  // Re-fetch the current user from /auth/me using the stored token. Lets pages
  // that mutate the profile (e.g. Settings) refresh the
  // synced city/state without a full page reload.
  const refreshUser = async () => {
    const authToken = token || localStorage.getItem('auth_token');
    if (!authToken) return;
    await fetchUser(authToken);
  };

  const logout = () => {
    localStorage.removeItem('auth_token');
    clearCachedAuthUser();
    forgetFollow();
    clearNotice(); // its Undo was theirs
    setToken(null);
    setUser(null);
  };

  const clearAuthError = () => {
    setAuthError(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        login,
        logout,
        refreshUser,
        isAuthenticated: !!user,
        isLoading,
        authError,
        clearAuthError,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

/** The auth context, or undefined outside an AuthProvider (a component that also renders in plain tests). */
export const useOptionalAuth = (): AuthContextType | undefined => useContext(AuthContext);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
