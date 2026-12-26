import React, { useEffect, useState } from "react";
import { NavLink, Link, useLocation } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  LayoutDashboard,
  PlusCircle,
  Sparkles,
  Users,
  FlaskConical,
  History,
  Sun,
  Moon,
  Menu,
  X,
  ShieldCheck,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  WifiOff,
  Home,
} from "lucide-react";
import { cn } from "@/lib/format";
import { apiConnectionHint } from "@/lib/api";
import { useTheme } from "@/lib/theme";
import { useApiStatus } from "@/lib/status";
import { useToast } from "@/lib/toast";
import { BrandMark, DemoDataBanner } from "./ui";

const NAV_GROUPS = [
  {
    label: "Planning",
    items: [
      { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
      { to: "/app/campaigns/new", label: "Campaign Wizard", icon: PlusCircle },
      { to: "/app/plans/latest", label: "AI Plan Workspace", icon: Sparkles },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { to: "/app/creators", label: "Influencer Explorer", icon: Users },
      { to: "/app/eval", label: "Evaluation Lab", icon: FlaskConical },
      { to: "/app/history", label: "Campaign History", icon: History },
    ],
  },
];

const ROUTE_TITLES: Record<string, string> = {
  "/app": "Dashboard",
  "/app/campaigns/new": "Campaign Wizard",
  "/app/creators": "Influencer Explorer",
  "/app/eval": "Evaluation Lab",
  "/app/history": "Campaign History",
};

const SIDEBAR_STORAGE_KEY = "sir_sidebar_collapsed";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { theme, toggleTheme } = useTheme();
  const { state: apiState, health, refresh: refreshApi } = useApiStatus();
  const { toast } = useToast();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [checking, setChecking] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem(SIDEBAR_STORAGE_KEY) === "1";
    } catch {
      return false;
    }
  });
  const location = useLocation();

  useEffect(() => {
    try {
      localStorage.setItem(SIDEBAR_STORAGE_KEY, collapsed ? "1" : "0");
    } catch {
      // ignore storage errors
    }
  }, [collapsed]);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen]);

  // Close mobile drawer on route change
  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const isActivePlan = location.pathname.startsWith("/app/plans/");
  const pageTitle = isActivePlan
    ? "AI Plan Workspace"
    : ROUTE_TITLES[location.pathname] ?? "Workspace";

  const handleCheckConnection = async () => {
    setChecking(true);
    const fresh = await refreshApi();
    setChecking(false);
    toast({
      tone: fresh ? "success" : "warning",
      title: fresh ? "FastAPI backend connected" : "Backend unreachable",
      description: fresh
        ? `v${fresh.version} live · ${fresh.creators_loaded} creators & ${fresh.trends_loaded} topics loaded.`
        : apiConnectionHint,
      durationMs: 2800,
    });
  };

  const apiBadgeColor =
    apiState === "online"
      ? "bg-trust"
      : apiState === "checking"
      ? "bg-amber"
      : "bg-rose";

  const apiLabel =
    apiState === "online"
      ? `API v${health?.version ?? "0.4"} · Live`
      : apiState === "checking"
      ? "Connecting..."
      : "API Offline";

  return (
    <div className="min-h-screen bg-canvas text-ink flex">
      {/* Desktop Left Vertical Sidebar */}
      <aside
        className={cn(
          "hidden lg:flex lg:flex-col lg:fixed lg:inset-y-0 border-r border-border bg-surface z-30 transition-[width] duration-250 ease-out",
          collapsed ? "lg:w-[78px]" : "lg:w-[258px]"
        )}
      >
        {/* Brand Header */}
        <div
          className={cn(
            "h-16 flex items-center border-b border-border/80 shrink-0",
            collapsed ? "justify-center px-2" : "justify-between px-4"
          )}
        >
          <Link
            to="/"
            className="flex items-center gap-3 group min-w-0"
            title="Back to Spend It Right landing page"
          >
            <BrandMark className="h-9 w-9 transition-transform duration-200 group-hover:scale-105" />
            {!collapsed && (
              <div className="min-w-0">
                <div className="text-[14.5px] font-bold font-display tracking-tight text-ink leading-none truncate">
                  Spend It Right
                </div>
                <div className="text-[10px] font-bold text-indigo tracking-[0.08em] uppercase mt-1 truncate">
                  AI Budget Studio
                </div>
              </div>
            )}
          </Link>
          {!collapsed && (
            <button
              type="button"
              onClick={() => setCollapsed(true)}
              className="p-1.5 rounded-lg text-ink-subtle hover:text-ink hover:bg-surface-subtle transition-colors shrink-0"
              aria-label="Collapse sidebar"
              title="Collapse sidebar"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Navigation Groups */}
        <nav className="flex-1 px-3 py-5 space-y-6 overflow-y-auto" aria-label="Primary navigation">
          {collapsed && (
            <div className="flex justify-center mb-1">
              <button
                type="button"
                onClick={() => setCollapsed(false)}
                className="p-2 rounded-xl text-ink-subtle hover:text-indigo hover:bg-indigo-soft/60 transition-colors"
                aria-label="Expand sidebar"
                title="Expand sidebar"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </button>
            </div>
          )}

          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              {!collapsed && (
                <div className="px-3 mb-2 text-[10px] font-bold uppercase tracking-[0.12em] text-ink-subtle">
                  {group.label}
                </div>
              )}
              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const forceActive = item.to === "/app/plans/latest" && isActivePlan;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      title={collapsed ? item.label : undefined}
                      className={({ isActive }) =>
                        cn(
                          "group relative isolate flex items-center rounded-xl text-[13px] font-medium transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo/40",
                          collapsed ? "justify-center p-2" : "gap-2.5 px-2.5 py-2",
                          isActive || forceActive
                            ? "text-indigo font-semibold"
                            : "text-ink-muted hover:text-ink"
                        )
                      }
                    >
                      {({ isActive }) => {
                        const active = isActive || forceActive;
                        return (
                          <>
                            {active ? (
                              <motion.span
                                layoutId="sidebar-active-pill"
                                transition={{ type: "spring", stiffness: 420, damping: 34 }}
                                className="absolute inset-0 rounded-xl bg-gradient-to-r from-indigo-soft via-violet-soft/70 to-forecast-soft/55 border border-indigo/25 shadow-[0_2px_10px_-3px_rgba(79,70,229,0.2)]"
                                aria-hidden="true"
                              />
                            ) : (
                              <span
                                className="absolute inset-0 rounded-xl bg-surface-subtle/0 group-hover:bg-surface-subtle/85 transition-colors"
                                aria-hidden="true"
                              />
                            )}
                            {active && !collapsed && (
                              <span
                                className="absolute left-0 top-2 bottom-2 w-[3px] rounded-full brand-gradient"
                                aria-hidden="true"
                              />
                            )}
                            <span
                              className={cn(
                                "relative z-10 flex h-8 w-8 items-center justify-center rounded-lg transition-all shrink-0",
                                active
                                  ? "brand-gradient text-white shadow-[0_4px_12px_-3px_rgba(79,70,229,0.5)]"
                                  : "bg-surface-subtle text-ink-subtle group-hover:text-indigo group-hover:bg-indigo-soft/70"
                              )}
                            >
                              <Icon className="h-[15px] w-[15px]" />
                            </span>
                            {!collapsed && (
                              <span className="relative z-10 truncate flex-1">{item.label}</span>
                            )}
                          </>
                        );
                      }}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}

          {/* Quick link back to landing */}
          <div className="pt-2 border-t border-border/60">
            <Link
              to="/"
              title={collapsed ? "Product Overview" : undefined}
              className={cn(
                "flex items-center rounded-xl text-[12.5px] font-medium text-ink-subtle hover:text-ink hover:bg-surface-subtle/75 transition-colors",
                collapsed ? "justify-center p-2.5" : "gap-2.5 px-3 py-2"
              )}
            >
              <Home className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">Product Overview</span>}
            </Link>
          </div>
        </nav>

        {/* Bottom Safety, Live API & Profile Controls */}
        <div className="p-3 border-t border-border/80 space-y-2.5 shrink-0 bg-surface-subtle/25">
          {/* Compact Approval Safety Indicator */}
          <div
            className={cn(
              "rounded-xl bg-gradient-to-br from-trust-soft/95 to-forecast-soft/50 border border-trust/25 flex items-center",
              collapsed ? "justify-center p-2" : "p-2.5 gap-2.5"
            )}
            title="Human approval gate required · Zero real payments executed"
          >
            <div className="h-7 w-7 rounded-lg bg-trust/15 flex items-center justify-center shrink-0">
              <ShieldCheck className="h-4 w-4 text-trust" />
            </div>
            {!collapsed && (
              <div className="text-[11px] leading-tight min-w-0">
                <div className="font-bold text-trust truncate">Approval Gate On</div>
                <div className="text-ink-muted text-[10.5px] mt-0.5 truncate">
                  Zero real payments
                </div>
              </div>
            )}
          </div>

          {/* Live API Status Row */}
          {!collapsed ? (
            <button
              type="button"
              onClick={() => void handleCheckConnection()}
              className="w-full px-2.5 py-2 rounded-xl border border-border bg-surface hover:border-indigo/30 flex items-center justify-between text-[11px] transition-colors group"
              title="Click to re-check FastAPI backend status"
            >
              <span className="inline-flex items-center gap-2 font-medium text-ink min-w-0">
                {apiState === "offline" ? (
                  <WifiOff className="h-3.5 w-3.5 text-rose shrink-0" />
                ) : (
                  <span className={cn("h-2 w-2 rounded-full shrink-0", apiBadgeColor, apiState === "online" && "animate-pulse")} />
                )}
                <span className="truncate">{apiLabel}</span>
              </span>
              <span className="inline-flex items-center gap-1 text-ink-subtle group-hover:text-indigo shrink-0 font-mono text-[10px]">
                {health ? `${health.creators_loaded}` : ""}
                <RefreshCw className={cn("h-3 w-3", checking && "animate-spin")} />
              </span>
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void handleCheckConnection()}
              className="w-full p-2 rounded-xl border border-border bg-surface flex items-center justify-center hover:border-indigo/30 transition-colors"
              title={`${apiLabel} — click to refresh`}
            >
              <span className={cn("h-2.5 w-2.5 rounded-full", apiBadgeColor, apiState === "online" && "animate-pulse")} />
            </button>
          )}

          {/* Profile / Workspace & Theme Toggle */}
          <div
            className={cn(
              "flex items-center pt-1",
              collapsed ? "justify-center" : "justify-between gap-2 px-1"
            )}
          >
            {!collapsed && (
              <div className="flex items-center gap-2 min-w-0">
                <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-indigo to-violet text-white text-[10.5px] font-bold font-display flex items-center justify-center shrink-0 shadow-sm">
                  SX
                </div>
                <div className="min-w-0 leading-tight">
                  <div className="text-[11.5px] font-semibold text-ink truncate">Team SRIJANX</div>
                  <div className="text-[10px] text-ink-subtle truncate">EnCode 2027</div>
                </div>
              </div>
            )}
            <button
              type="button"
              onClick={toggleTheme}
              className={cn(
                "inline-flex items-center justify-center rounded-lg border border-border bg-surface hover:bg-surface-subtle text-ink-muted hover:text-indigo transition-colors",
                collapsed ? "h-8 w-8" : "h-8 px-2.5 gap-1.5 text-[11px] font-medium"
              )}
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
              title={`Switch to ${theme === "light" ? "dark" : "light"} mode`}
            >
              {theme === "light" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
              {!collapsed && <span>{theme === "light" ? "Dark" : "Light"}</span>}
            </button>
          </div>
        </div>
      </aside>

      {/* Mobile Slide-Out Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden flex" role="dialog" aria-modal="true" aria-label="Navigation menu">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-ink/45 backdrop-blur-[2px]"
              onClick={() => setMobileOpen(false)}
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", stiffness: 380, damping: 36 }}
              className="relative w-72 max-w-[84vw] bg-surface border-r border-border flex flex-col h-full shadow-elevated"
            >
              <div className="h-16 px-4 flex items-center justify-between border-b border-border">
                <Link
                  to="/"
                  onClick={() => setMobileOpen(false)}
                  className="flex items-center gap-2.5"
                >
                  <BrandMark className="h-8 w-8" />
                  <div>
                    <div className="text-sm font-bold font-display leading-none">Spend It Right</div>
                    <div className="text-[10px] font-bold text-indigo uppercase tracking-wider mt-0.5">
                      AI Budget Studio
                    </div>
                  </div>
                </Link>
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  className="p-1.5 rounded-lg text-ink-muted hover:bg-surface-subtle"
                  aria-label="Close menu"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <nav className="flex-1 p-3 space-y-5 overflow-y-auto" aria-label="Mobile navigation">
                {NAV_GROUPS.map((group) => (
                  <div key={group.label}>
                    <div className="px-3 mb-1.5 text-[10px] font-bold uppercase tracking-[0.12em] text-ink-subtle">
                      {group.label}
                    </div>
                    <div className="space-y-1">
                      {group.items.map((item) => {
                        const Icon = item.icon;
                        const forceActive = item.to === "/app/plans/latest" && isActivePlan;
                        return (
                          <NavLink
                            key={item.to}
                            to={item.to}
                            end={item.end}
                            onClick={() => setMobileOpen(false)}
                            className={({ isActive }) =>
                              cn(
                                "flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors",
                                isActive || forceActive
                                  ? "bg-gradient-to-r from-indigo-soft to-violet-soft/65 text-indigo font-semibold border border-indigo/20"
                                  : "text-ink-muted hover:text-ink hover:bg-surface-subtle/60"
                              )
                            }
                          >
                            <Icon className="h-4 w-4 shrink-0" />
                            <span>{item.label}</span>
                          </NavLink>
                        );
                      })}
                    </div>
                  </div>
                ))}
                <div className="pt-2 border-t border-border/60">
                  <Link
                    to="/"
                    onClick={() => setMobileOpen(false)}
                    className="flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium text-ink-muted hover:text-ink hover:bg-surface-subtle/60"
                  >
                    <Home className="h-4 w-4" />
                    Product Overview
                  </Link>
                </div>
              </nav>
              <div className="p-3 border-t border-border space-y-2.5 bg-surface-subtle/25">
                <div className="p-2.5 rounded-xl bg-trust-soft/85 border border-trust/25 flex items-center gap-2.5">
                  <ShieldCheck className="h-4 w-4 text-trust shrink-0" />
                  <div className="text-[11px] leading-tight">
                    <span className="font-bold text-trust">Approval Gate On</span>
                    <span className="block text-ink-muted text-[10.5px]">Zero real payments</span>
                  </div>
                </div>
                <div className="flex items-center justify-between text-xs text-ink-muted px-1">
                  <span className="inline-flex items-center gap-1.5 font-medium text-ink">
                    <span className={cn("h-2 w-2 rounded-full", apiBadgeColor)} />
                    {apiLabel}
                  </span>
                  <button
                    type="button"
                    onClick={toggleTheme}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink"
                  >
                    {theme === "light" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
                    <span>{theme === "light" ? "Dark" : "Light"}</span>
                  </button>
                </div>
              </div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content Area */}
      <div
        className={cn(
          "flex-1 flex flex-col min-w-0 transition-[padding] duration-250 ease-out",
          collapsed ? "lg:pl-[78px]" : "lg:pl-[258px]"
        )}
      >
        <header className="sticky top-0 z-20 h-16 bg-canvas/85 backdrop-blur-md border-b border-border/80 px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-xl border border-border bg-surface text-ink-muted hover:text-ink shadow-sm"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="hidden sm:flex items-center gap-1.5 text-xs text-ink-muted">
              <Link to="/" className="hover:text-indigo font-medium transition-colors">
                Spend It Right
              </Link>
              <ChevronRight className="h-3.5 w-3.5 text-ink-subtle" />
              <span className="font-semibold text-ink">{pageTitle}</span>
            </div>
            <div className="sm:hidden text-sm font-bold font-display truncate">{pageTitle}</div>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden md:block">
              <DemoDataBanner compact />
            </div>
            <Link
              to="/app/campaigns/new"
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded-xl brand-gradient text-white text-xs font-semibold hover:brightness-105 transition-all shadow-[0_6px_16px_-4px_rgba(79,70,229,0.42)] active:scale-[0.985]"
            >
              <PlusCircle className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">New Campaign</span>
            </Link>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-[1460px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
