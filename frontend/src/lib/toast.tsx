import React, { createContext, useCallback, useContext, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { AlertCircle, CheckCircle2, Info, X, AlertTriangle } from "lucide-react";
import { cn } from "./format";

export type ToastTone = "success" | "info" | "warning" | "error";

export interface ToastItem {
  id: string;
  title: string;
  description?: string;
  tone: ToastTone;
}

interface ToastContextValue {
  toast: (opts: { title: string; description?: string; tone?: ToastTone; durationMs?: number }) => void;
  dismiss: (id: string) => void;
}

const ToastContext = createContext<ToastContextValue>({
  toast: () => {},
  dismiss: () => {},
});

const TONE_STYLES: Record<ToastTone, { wrap: string; icon: React.ReactNode }> = {
  success: {
    wrap: "border-trust/30 bg-surface",
    icon: <CheckCircle2 className="h-4 w-4 text-trust shrink-0 mt-0.5" />,
  },
  info: {
    wrap: "border-indigo/30 bg-surface",
    icon: <Info className="h-4 w-4 text-indigo shrink-0 mt-0.5" />,
  },
  warning: {
    wrap: "border-amber/35 bg-surface",
    icon: <AlertTriangle className="h-4 w-4 text-amber shrink-0 mt-0.5" />,
  },
  error: {
    wrap: "border-rose/35 bg-surface",
    icon: <AlertCircle className="h-4 w-4 text-rose shrink-0 mt-0.5" />,
  },
};

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const toast = useCallback(
    ({
      title,
      description,
      tone = "info",
      durationMs = 4200,
    }: {
      title: string;
      description?: string;
      tone?: ToastTone;
      durationMs?: number;
    }) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setItems((prev) => [...prev.slice(-3), { id, title, description, tone }]);
      if (durationMs > 0) {
        window.setTimeout(() => {
          setItems((prev) => prev.filter((item) => item.id !== id));
        }, durationMs);
      }
    },
    []
  );

  return (
    <ToastContext.Provider value={{ toast, dismiss }}>
      {children}
      <div
        aria-live="polite"
        aria-label="Notifications"
        className="fixed bottom-4 right-4 z-[80] flex flex-col gap-2.5 w-[calc(100vw-2rem)] max-w-sm pointer-events-none"
      >
        <AnimatePresence>
          {items.map((item) => {
            const st = TONE_STYLES[item.tone];
            return (
              <motion.div
                key={item.id}
                initial={{ opacity: 0, y: 14, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, x: 24, scale: 0.96 }}
                transition={{ type: "spring", stiffness: 420, damping: 32 }}
                className={cn(
                  "pointer-events-auto rounded-2xl border p-3.5 shadow-elevated flex items-start gap-2.5 backdrop-blur-md",
                  st.wrap
                )}
              >
                {st.icon}
                <div className="flex-1 min-w-0">
                  <div className="text-[12.5px] font-semibold text-ink leading-snug">
                    {item.title}
                  </div>
                  {item.description && (
                    <div className="text-[11.5px] text-ink-muted mt-0.5 leading-snug">
                      {item.description}
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => dismiss(item.id)}
                  className="p-1 rounded-lg text-ink-subtle hover:text-ink hover:bg-surface-subtle transition-colors shrink-0"
                  aria-label="Dismiss notification"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
