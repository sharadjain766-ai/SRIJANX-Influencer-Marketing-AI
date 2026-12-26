import React, { useState } from "react";
import { Loader2, AlertCircle, Inbox, HelpCircle } from "lucide-react";
import { cn } from "@/lib/format";

export function BrandMark({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <div
      className={cn(
        "rounded-xl brand-gradient text-white flex items-center justify-center shadow-glow shrink-0 relative overflow-hidden",
        className
      )}
    >
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_30%_20%,rgba(255,255,255,0.28),transparent_55%)]" />
      <svg viewBox="0 0 24 24" className="w-[60%] h-[60%] relative" fill="none" aria-hidden="true">
        <rect x="2.5" y="13" width="4.5" height="8" rx="1.3" fill="white" opacity="0.65" />
        <rect x="9.75" y="7" width="4.5" height="14" rx="1.3" fill="#5EEAD4" />
        <rect x="17" y="3" width="4.5" height="18" rx="1.3" fill="white" />
      </svg>
    </div>
  );
}

const AVATAR_GRADIENTS = [
  "from-forecast to-indigo text-white border-forecast/20",
  "from-indigo to-violet text-white border-indigo/20",
  "from-trust to-forecast text-white border-trust/20",
  "from-violet to-rose/80 text-white border-violet/20",
  "from-sky-500 to-indigo text-white border-sky-500/20",
  "from-emerald-500 to-trust text-white border-emerald-500/20",
];

export function CreatorAvatar({
  name,
  flagged = false,
  className,
}: {
  name: string;
  flagged?: boolean;
  className?: string;
}) {
  const initials =
    (name || "?")
      .replace(/[^A-Za-z0-9 ]/g, " ")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((s) => s[0].toUpperCase())
      .join("") || "?";

  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) | 0;
  const tone = flagged
    ? "from-amber to-orange-500 text-white border-amber/30"
    : AVATAR_GRADIENTS[Math.abs(hash) % AVATAR_GRADIENTS.length];

  return (
    <div
      className={cn(
        "h-8 w-8 rounded-xl bg-gradient-to-br border flex items-center justify-center text-[11px] font-bold font-display shrink-0 select-none shadow-sm",
        tone,
        className
      )}
    >
      {initials}
    </div>
  );
}

/**
 * Lightweight accessible tooltip for explaining technical ML terms to judges.
 */
export function InfoTooltip({
  text,
  className,
}: {
  text: string;
  className?: string;
}) {
  const [open, setOpen] = useState(false);

  return (
    <span
      className={cn("relative inline-flex items-center align-middle", className)}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      <button
        type="button"
        aria-label={text}
        className="inline-flex items-center justify-center text-ink-subtle hover:text-indigo transition-colors focus:outline-none"
      >
        <HelpCircle className="h-3.5 w-3.5" />
      </button>
      {open && (
        <span
          role="tooltip"
          className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 z-50 w-56 rounded-lg border border-border-strong bg-surface px-2.5 py-2 text-[11px] font-normal normal-case tracking-normal text-ink-muted leading-snug shadow-elevated pointer-events-none"
        >
          {text}
        </span>
      )}
    </span>
  );
}

export function Card({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-border bg-surface surface-elevated transition-all duration-200",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("px-5 pt-4 pb-3 flex items-start justify-between gap-4", className)}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardTitle({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn(
        "text-[13.5px] font-semibold tracking-tight text-ink flex items-center gap-1.5",
        className
      )}
      {...props}
    >
      {children}
    </h3>
  );
}

export function CardDescription({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p className={cn("text-[12px] text-ink-muted mt-0.5 leading-relaxed", className)} {...props}>
      {children}
    </p>
  );
}

export function CardContent({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("px-5 pb-5", className)} {...props}>
      {children}
    </div>
  );
}

type ButtonVariant = "primary" | "secondary" | "ghost" | "trust" | "indigo" | "danger";
type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary:
    "brand-gradient text-white hover:brightness-105 border border-transparent shadow-[0_6px_16px_-4px_rgba(79,70,229,0.42)]",
  secondary:
    "bg-surface text-ink border border-border hover:bg-surface-subtle hover:border-border-strong shadow-sm",
  ghost:
    "bg-transparent text-ink-muted hover:text-ink hover:bg-surface-subtle border border-transparent",
  trust:
    "bg-gradient-to-r from-trust to-emerald-600 text-white hover:brightness-105 border border-transparent shadow-[0_6px_16px_-4px_rgba(13,148,136,0.42)]",
  indigo:
    "bg-indigo-soft text-indigo border border-indigo/25 hover:bg-indigo hover:text-white",
  danger:
    "bg-rose-soft text-rose border border-rose/25 hover:bg-rose hover:text-white",
};

const BUTTON_SIZES: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-xs rounded-lg gap-1.5",
  md: "h-9 px-3.5 text-[13px] rounded-xl gap-2",
  lg: "h-11 px-5 text-sm rounded-xl gap-2 font-semibold",
};

export function Button({
  className,
  variant = "primary",
  size = "md",
  loading = false,
  disabled,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center font-medium transition-all duration-150 active:scale-[0.985] focus:outline-none focus:ring-2 focus:ring-indigo/35 disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap",
        BUTTON_VARIANTS[variant],
        BUTTON_SIZES[size],
        className
      )}
      {...props}
    >
      {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
      {children}
    </button>
  );
}

export type BadgeTone = "neutral" | "trust" | "forecast" | "indigo" | "violet" | "amber" | "rose";

const BADGE_TONES: Record<BadgeTone, string> = {
  neutral: "bg-surface-subtle text-ink-muted border-border",
  trust: "bg-trust-soft text-trust border-trust/25",
  forecast: "bg-forecast-soft text-forecast border-forecast/25",
  indigo: "bg-indigo-soft text-indigo border-indigo/25",
  violet: "bg-violet-soft text-violet border-violet/25",
  amber: "bg-amber-soft text-amber border-amber/25",
  rose: "bg-rose-soft text-rose border-rose/25",
};

export function Badge({
  tone = "neutral",
  className,
  children,
}: {
  tone?: BadgeTone;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 px-2 py-[3.5px] text-[10.5px] font-semibold rounded-md border whitespace-nowrap leading-none",
        BADGE_TONES[tone],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "w-full h-9 px-3 text-[13px] rounded-xl border border-border bg-surface text-ink placeholder:text-ink-subtle focus:outline-none focus:ring-2 focus:ring-indigo/25 focus:border-indigo transition-colors",
        className
      )}
      {...props}
    />
  );
}

export function Textarea({
  className,
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        "w-full px-3 py-2.5 text-[13px] rounded-xl border border-border bg-surface text-ink placeholder:text-ink-subtle focus:outline-none focus:ring-2 focus:ring-indigo/25 focus:border-indigo transition-colors resize-none leading-relaxed",
        className
      )}
      {...props}
    />
  );
}

export function Select({
  className,
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "h-9 px-3 text-[13px] rounded-xl border border-border bg-surface text-ink focus:outline-none focus:ring-2 focus:ring-indigo/25 focus:border-indigo transition-colors",
        className
      )}
      {...props}
    >
      {children}
    </select>
  );
}

/**
 * Gradient-accented KPI StatTile for premium executive dashboards.
 */
export function StatTile({
  label,
  value,
  hint,
  icon,
  tone = "indigo",
  badge,
  tooltip,
}: {
  label: string;
  value: string;
  hint?: string;
  icon?: React.ReactNode;
  tone?: BadgeTone;
  badge?: React.ReactNode;
  tooltip?: string;
}) {
  const cardBg: Record<BadgeTone, string> = {
    neutral: "from-surface via-surface to-surface-subtle/60 border-border",
    indigo: "from-indigo-soft/75 via-surface to-violet-soft/45 border-indigo/20",
    violet: "from-violet-soft/75 via-surface to-indigo-soft/45 border-violet/20",
    forecast: "from-forecast-soft/80 via-surface to-indigo-soft/35 border-forecast/20",
    trust: "from-trust-soft/80 via-surface to-forecast-soft/35 border-trust/20",
    amber: "from-amber-soft/80 via-surface to-orange-50/40 dark:to-amber-soft/20 border-amber/25",
    rose: "from-rose-soft/80 via-surface to-rose-soft/30 border-rose/25",
  };

  const iconBg: Record<BadgeTone, string> = {
    neutral: "bg-surface-subtle text-ink-muted border border-border",
    indigo: "bg-gradient-to-br from-indigo to-violet text-white shadow-sm",
    violet: "bg-gradient-to-br from-violet to-indigo text-white shadow-sm",
    forecast: "bg-gradient-to-br from-forecast to-indigo text-white shadow-sm",
    trust: "bg-gradient-to-br from-trust to-emerald-500 text-white shadow-sm",
    amber: "bg-gradient-to-br from-amber to-orange-500 text-white shadow-sm",
    rose: "bg-gradient-to-br from-rose to-pink-500 text-white shadow-sm",
  };

  const valueColor: Record<BadgeTone, string> = {
    neutral: "text-ink",
    indigo: "text-indigo",
    violet: "text-violet",
    forecast: "text-forecast",
    trust: "text-trust",
    amber: "text-amber",
    rose: "text-rose",
  };

  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-2xl border bg-gradient-to-br p-4 shadow-card hover:shadow-card-hover hover:-translate-y-0.5 transition-all duration-200",
        cardBg[tone]
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted flex items-center gap-1">
          {label}
          {tooltip && <InfoTooltip text={tooltip} />}
        </span>
        {icon && (
          <span
            className={cn(
              "h-8 w-8 rounded-xl flex items-center justify-center shrink-0",
              iconBg[tone]
            )}
          >
            {icon}
          </span>
        )}
      </div>
      <div className="mt-2.5 flex items-baseline justify-between gap-2">
        <div
          className={cn(
            "text-[26px] font-bold tracking-tight font-mono tabular leading-none",
            valueColor[tone]
          )}
        >
          {value}
        </div>
        {badge}
      </div>
      {hint && <p className="mt-2 text-[11.5px] text-ink-muted leading-snug">{hint}</p>}
    </div>
  );
}

export function LoadingState({ label = "Loading live backend data..." }: { label?: string }) {
  return (
    <div className="space-y-4 py-4">
      <div className="flex items-center gap-2.5 text-xs font-medium text-ink-muted">
        <Loader2 className="h-4 w-4 animate-spin text-indigo" />
        <span>{label}</span>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-28 rounded-2xl border border-border shimmer" />
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 h-64 rounded-2xl border border-border shimmer" />
        <div className="h-64 rounded-2xl border border-border shimmer" />
      </div>
    </div>
  );
}

export function ErrorState({
  title = "Could not load data",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="p-6 border-rose/30 bg-rose-soft/45">
      <div className="flex items-start gap-3">
        <AlertCircle className="h-5 w-5 text-rose shrink-0 mt-0.5" />
        <div className="flex-1 min-w-0">
          <h4 className="text-sm font-semibold text-ink">{title}</h4>
          <p className="text-xs text-ink-muted mt-1 leading-relaxed">{message}</p>
          {onRetry && (
            <Button variant="secondary" size="sm" onClick={onRetry} className="mt-3">
              Retry Request
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="p-10 text-center bg-gradient-to-br from-indigo-soft/35 via-surface to-trust-soft/25 border-dashed border-border-strong">
      <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-soft to-violet-soft border border-indigo/20 text-indigo shadow-sm">
        <Inbox className="h-5 w-5" />
      </div>
      <h4 className="text-sm font-semibold text-ink">{title}</h4>
      <p className="mt-1 text-xs text-ink-muted max-w-md mx-auto leading-relaxed">{description}</p>
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </Card>
  );
}

export function DemoDataBanner({ compact = false }: { compact?: boolean }) {
  return (
    <div
      className={cn(
        "inline-flex items-center gap-2 rounded-full border border-indigo/20 bg-indigo-soft/75 text-indigo",
        compact ? "px-3 py-1 text-[11px]" : "px-3.5 py-1.5 text-[11.5px]"
      )}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-trust shrink-0 animate-pulse" />
      <span className="leading-snug">
        <strong className="font-semibold">Historical Demo:</strong>{" "}
        {compact
          ? "YouNiverse 2019 · Real ML & MILP · No live payments"
          : "YouNiverse 2019 (CC-BY-4.0) + real Phase 3B/3C ML forecasts & HiGHS MILP. No live payments."}
      </span>
    </div>
  );
}

export function MiniGauge({
  value,
  tone = "trust",
}: {
  value: number;
  tone?: "trust" | "amber" | "rose" | "forecast" | "indigo";
}) {
  const fill: Record<string, string> = {
    trust: "bg-gradient-to-r from-trust to-emerald-400",
    amber: "bg-gradient-to-r from-amber to-orange-400",
    rose: "bg-gradient-to-r from-rose to-pink-400",
    forecast: "bg-gradient-to-r from-forecast to-indigo",
    indigo: "bg-gradient-to-r from-indigo to-violet",
  };
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div className="flex items-center justify-end gap-2">
      <div className="hidden sm:block w-11 h-1.5 rounded-full bg-surface-subtle overflow-hidden">
        <div
          className={cn("h-full rounded-full transition-all duration-300", fill[tone])}
          style={{ width: `${clamped}%` }}
        />
      </div>
      <span className="font-mono tabular text-[11.5px] font-semibold text-ink w-7 text-right">
        {Math.round(clamped)}
      </span>
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
  badges,
  actions,
}: {
  eyebrow?: React.ReactNode;
  title: string;
  description?: string;
  badges?: React.ReactNode;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-5 border-b border-border/80">
      <div className="min-w-0">
        {eyebrow && (
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-indigo-soft/80 border border-indigo/15 text-[11px] font-semibold text-indigo mb-2">
            {eyebrow}
          </div>
        )}
        <div className="flex items-center gap-2.5 flex-wrap">
          <h1 className="text-2xl sm:text-[28px] font-bold tracking-tight text-ink font-display">
            {title}
          </h1>
          {badges}
        </div>
        {description && (
          <p className="text-[13px] text-ink-muted mt-1 max-w-2xl leading-relaxed">
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
    </div>
  );
}

export const CHART_TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: "rgb(var(--surface))",
  border: "1px solid rgb(var(--border-strong))",
  borderRadius: "12px",
  fontSize: "12px",
  color: "rgb(var(--ink))",
  boxShadow: "0 12px 32px rgb(15 23 42 / 0.14)",
  padding: "9px 12px",
};

export const CHART_PALETTE = {
  indigo: "#4F46E5",
  violet: "#7C3AED",
  blue: "#2563EB",
  teal: "#0D9488",
  cyan: "#0891B2",
  sky: "#0EA5E9",
  amber: "#D97706",
  orange: "#EA580C",
  rose: "#E11D48",
};
