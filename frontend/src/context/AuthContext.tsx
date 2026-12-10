import { createContext, ReactNode, useContext, useEffect, useState } from "react";
import { apiRequest, getStoredToken, setStoredToken } from "../api/client";
import type { User } from "../types/smartfind";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  unreadCount: number;
  refreshNotificationsCount: () => Promise<void>;
  refreshUser: () => Promise<void>;
  login: (email: string, password: string) => Promise<User>;
  register: (name: string, email: string, password: string) => Promise<{ token: string; user: User; dev_verification_code?: string }>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  unreadCount: 0,
  refreshNotificationsCount: async () => {},
  refreshUser: async () => {},
  login: async () => {
    throw new Error("AuthProvider missing");
  },
  register: async () => {
    throw new Error("AuthProvider missing");
  },
  logout: () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [unreadCount, setUnreadCount] = useState(0);

  const refreshNotificationsCount = async () => {
    try {
      const data = await apiRequest("/api/notifications");
      setUnreadCount(data.unread_count || 0);
    } catch {
      setUnreadCount(0);
    }
  };

  const refreshUser = async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest("/api/auth/me");
      setUser(data.user);
    } catch {
      setStoredToken("");
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshUser();
  }, []);

  useEffect(() => {
    refreshNotificationsCount();
    const token = getStoredToken();
    if (!user || !token || typeof EventSource === "undefined") return;

    const evtSource = new EventSource(`/api/notifications/stream?token=${encodeURIComponent(token)}`);
    evtSource.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data);
        if (typeof parsed.unread_count === "number") {
          setUnreadCount(parsed.unread_count);
        }
      } catch {
        // ignore parse issues
      }
    };
    return () => {
      evtSource.close();
    };
  }, [user]);

  const login = async (email: string, password: string) => {
    const data = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(data.token);
    setUser(data.user);
    return data.user;
  };

  const register = async (name: string, email: string, password: string) => {
    const data = await apiRequest("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password }),
    });
    setStoredToken(data.token);
    setUser(data.user);
    return data;
  };

  const logout = () => {
    setStoredToken("");
    setUser(null);
    setUnreadCount(0);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        unreadCount,
        refreshNotificationsCount,
        refreshUser,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
