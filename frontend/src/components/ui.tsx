import React from "react";
import { Loader2, AlertCircle, Inbox } from "lucide-react";
import { cn } from "@/lib/format";

export function BrandMark({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <div
      className={cn(
        "rounded-lg bg-ink text-canvas flex items-center justify-center shadow-sm shrink-0 relative overflow-hidden",
        className
      )}
    >
      <svg viewBox="0 0 24 24" className="w-[62%] h-[62%]" fill="none" aria-hidden="true">
        <rect x="3" y="13" width="4.5" height="8" rx="1.2" fill="currentColor" opacity="0.55" />
        <rect x="9.75" y="7" width="4.5" height="14" rx="1.2" fill="#2DD4BF" />
        <rect x="16.5" y="3" width="4.5" height="18" rx="1.2" fill="currentColor" />
      </svg>
    </div>
  );
}

export function CreatorAvatar({
  name,
  flagged = false,
  className,
}: {
  name: string;
  flagged?: boolean;
  className?: string;
}) {
  const initials = (name || "?")
    .replace(/[^A-Za-z0-9 ]/g, " ")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((s) => s[0].toUpperCase())
    .join("") || "?";

  // Deterministic restrained neutral/teal/blue tint from name hash
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) | 0;
  const palettes = [
    "bg-trust-soft text-trust border-trust/25",
    "bg-forecast-soft text-forecast border-forecast/25",
    "bg-surface-subtle text-ink border-border-strong",
  ];
  const tone = flagged
    ? "bg-amber-soft text-amber border-amber/30"
    : palettes[Math.abs(hash) % palettes.length];

  return (
    <div
      className={cn(
        "h-8 w-8 rounded-lg border flex items-center justify-center text-[11px] font-semibold font-mono shrink-0 select-none",
        tone,
        className
      )}
    >
      {initials}
    </div>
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
        "rounded-xl border border-border bg-surface surface-elevated transition-all duration-150",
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
    <h3 className={cn("text-[13px] font-semibold tracking-tight text-ink", className)} {...props}>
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
    <p className={cn("text-[11.5px] text-ink-muted mt-0.5 leading-relaxed", className)} {...props}>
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

type ButtonVariant = "primary" | "secondary" | "ghost" | "trust" | "danger";
type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary:
    "bg-ink text-canvas hover:opacity-90 border border-transparent shadow-[0_1px_2px_rgba(0,0,0,0.12)]",
  secondary:
    "bg-surface text-ink border border-border hover:bg-surface-subtle hover:border-border-strong shadow-[0_1px_1px_rgba(0,0,0,0.03)]",
  ghost:
    "bg-transparent text-ink-muted hover:text-ink hover:bg-surface-subtle border border-transparent",
  trust:
    "bg-trust text-white hover:brightness-105 border border-transparent shadow-[0_1px_2px_rgba(13,118,110,0.28)]",
  danger:
    "bg-rose-soft text-rose border border-rose/25 hover:bg-rose hover:text-white",
};

const BUTTON_SIZES: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-xs rounded-lg gap-1.5",
  md: "h-9 px-3.5 text-[13px] rounded-lg gap-2",
  lg: "h-11 px-5 text-sm rounded-xl gap-2 font-medium",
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
        "inline-flex items-center justify-center font-medium transition-all duration-150 active:scale-[0.985] focus:outline-none focus:ring-2 focus:ring-forecast/35 disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap",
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

type BadgeTone = "neutral" | "trust" | "forecast" | "amber" | "rose";

const BADGE_TONES: Record<BadgeTone, string> = {
  neutral: "bg-surface-subtle text-ink-muted border-border",
  trust: "bg-trust-soft text-trust border-trust/25",
  forecast: "bg-forecast-soft text-forecast border-forecast/25",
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
        "inline-flex items-center gap-1 px-2 py-[3px] text-[10.5px] font-medium rounded-md border whitespace-nowrap leading-none",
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
        "w-full h-9 px-3 text-[13px] rounded-lg border border-border bg-surface text-ink placeholder:text-ink-subtle focus:outline-none focus:ring-2 focus:ring-forecast/25 focus:border-forecast transition-colors",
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
        "w-full px-3 py-2 text-[13px] rounded-lg border border-border bg-surface text-ink placeholder:text-ink-subtle focus:outline-none focus:ring-2 focus:ring-forecast/25 focus:border-forecast transition-colors resize-none leading-relaxed",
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
        "h-9 px-3 text-[13px] rounded-lg border border-border bg-surface text-ink focus:outline-none focus:ring-2 focus:ring-forecast/25 focus:border-forecast transition-colors",
        className
      )}
      {...props}
    >
      {children}
    </select>
  );
}

export function StatTile({
  label,
  value,
  hint,
  icon,
  tone = "neutral",
  badge,
}: {
  label: string;
  value: string;
  hint?: string;
  icon?: React.ReactNode;
  tone?: BadgeTone;
  badge?: React.ReactNode;
}) {
  const accentRule: Record<BadgeTone, string> = {
    neutral: "bg-border-strong",
    trust: "bg-trust",
    forecast: "bg-forecast",
    amber: "bg-amber",
    rose: "bg-rose",
  };
  const accentText: Record<BadgeTone, string> = {
    neutral: "text-ink",
    trust: "text-trust",
    forecast: "text-forecast",
    amber: "text-amber",
    rose: "text-rose",
  };
  return (
    <Card className="relative overflow-hidden p-4 hover:border-border-strong">
      <div className={cn("absolute inset-x-0 top-0 h-[2px] opacity-70", accentRule[tone])} />
      <div className="flex items-center justify-between gap-2">
        <span className="text-[10.5px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
          {label}
        </span>
        {icon && <span className="text-ink-subtle">{icon}</span>}
      </div>
      <div className="mt-2.5 flex items-baseline justify-between gap-2">
        <div className={cn("text-[24px] font-semibold tracking-tight font-mono tabular leading-none", accentText[tone])}>
          {value}
        </div>
        {badge}
      </div>
      {hint && <p className="mt-2 text-[11.5px] text-ink-muted leading-snug">{hint}</p>}
    </Card>
  );
}

export function LoadingState({ label = "Loading live backend data..." }: { label?: string }) {
  return (
    <div className="space-y-4 py-4">
      <div className="flex items-center gap-2.5 text-xs text-ink-muted">
        <Loader2 className="h-3.5 w-3.5 animate-spin text-forecast" />
        <span>{label}</span>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="h-24 rounded-xl border border-border shimmer" />
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 h-64 rounded-xl border border-border shimmer" />
        <div className="h-64 rounded-xl border border-border shimmer" />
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
    <Card className="p-6 border-rose/30 bg-rose-soft/40">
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
    <Card className="p-10 text-center bg-canvas/50 border-dashed">
      <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-surface border border-border text-ink-muted shadow-sm">
        <Inbox className="h-[18px] w-[18px]" />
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
        "inline-flex items-center gap-2 rounded-lg border border-amber/25 bg-amber-soft/65 text-amber",
        compact ? "px-2.5 py-1 text-[11px]" : "px-3 py-1.5 text-[11.5px]"
      )}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-amber shrink-0" />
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
  tone?: "trust" | "amber" | "rose" | "forecast";
}) {
  const fill: Record<string, string> = {
    trust: "bg-trust",
    amber: "bg-amber",
    rose: "bg-rose",
    forecast: "bg-forecast",
  };
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div className="flex items-center justify-end gap-2">
      <div className="hidden sm:block w-10 h-1.5 rounded-full bg-surface-subtle overflow-hidden">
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
    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-4 border-b border-border">
      <div className="min-w-0">
        {eyebrow && (
          <div className="inline-flex items-center gap-1.5 text-[11px] font-medium text-trust mb-1">
            {eyebrow}
          </div>
        )}
        <div className="flex items-center gap-2 flex-wrap">
          <h1 className="text-2xl sm:text-[26px] font-semibold tracking-tight text-ink">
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
      {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
    </div>
  );
}

export const CHART_TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: "rgb(var(--surface))",
  border: "1px solid rgb(var(--border-strong))",
  borderRadius: "10px",
  fontSize: "12px",
  color: "rgb(var(--ink))",
  boxShadow: "0 8px 24px rgb(0 0 0 / 0.12)",
  padding: "8px 10px",
};
