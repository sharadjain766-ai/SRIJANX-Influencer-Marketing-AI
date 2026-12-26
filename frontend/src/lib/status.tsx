import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "./api";
import type { HealthResponse } from "./types";

export type ApiConnectionState = "checking" | "online" | "offline";

interface ApiStatusValue {
  state: ApiConnectionState;
  health: HealthResponse | null;
  refresh: () => Promise<HealthResponse | null>;
}

const ApiStatusContext = createContext<ApiStatusValue>({
  state: "checking",
  health: null,
  refresh: async () => null,
});

export function ApiStatusProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<ApiConnectionState>("checking");
  const [health, setHealth] = useState<HealthResponse | null>(null);

  const refresh = useCallback(async (): Promise<HealthResponse | null> => {
    try {
      const h = await api.health();
      setHealth(h);
      setState("online");
      return h;
    } catch {
      setState("offline");
      return null;
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => {
      void refresh();
    }, 60_000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  return (
    <ApiStatusContext.Provider value={{ state, health, refresh }}>
      {children}
    </ApiStatusContext.Provider>
  );
}

export function useApiStatus() {
  return useContext(ApiStatusContext);
}
