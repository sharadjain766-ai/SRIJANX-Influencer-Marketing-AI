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
} from "lucide-react";
import { cn } from "@/lib/format";
import { useTheme } from "@/lib/theme";
import { BrandMark, DemoDataBanner } from "./ui";

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
      { to: "/app/campaigns/new", label: "New Campaign", icon: PlusCircle },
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
  "/app/campaigns/new": "New Campaign",
  "/app/creators": "Influencer Explorer",
  "/app/eval": "Evaluation Lab",
  "/app/history": "Campaign History",
};

export function AppShell({ children }: { children: React.ReactNode }) {
  const { theme, toggleTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [mobileOpen]);

  const isActivePlan = location.pathname.startsWith("/app/plans/");
  const pageTitle = isActivePlan
    ? "AI Plan Workspace"
    : ROUTE_TITLES[location.pathname] ?? "Workspace";

  return (
    <div className="min-h-screen bg-canvas text-ink flex">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-[236px] lg:flex-col lg:fixed lg:inset-y-0 border-r border-border bg-surface z-30">
        <div className="h-14 px-4 flex items-center border-b border-border">
          <Link to="/" className="flex items-center gap-2.5 group">
            <BrandMark className="h-7 w-7 transition-transform group-hover:scale-105" />
            <div>
              <div className="text-[13px] font-semibold tracking-tight text-ink leading-none">
                Spend It Right
              </div>
              <div className="text-[10px] font-medium text-ink-subtle tracking-wider uppercase mt-0.5">
                SRIJANX · EnCode 27
              </div>
            </div>
          </Link>
        </div>

        <nav className="flex-1 px-2.5 py-4 space-y-5 overflow-y-auto">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink-subtle">
                {group.label}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const forceActive = item.to === "/app/plans/latest" && isActivePlan;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.end}
                      className={({ isActive }) =>
                        cn(
                          "relative flex items-center gap-2.5 px-2.5 py-[7px] rounded-lg text-[13px] font-medium transition-colors",
                          isActive || forceActive
                            ? "text-ink"
                            : "text-ink-muted hover:text-ink hover:bg-surface-subtle/60"
                        )
                      }
                    >
                      {({ isActive }) => {
                        const active = isActive || forceActive;
                        return (
                          <>
                            {active && (
                              <motion.span
                                layoutId="nav-active-pill"
                                transition={{ type: "spring", stiffness: 420, damping: 34 }}
                                className="absolute inset-0 rounded-lg bg-surface-subtle border border-border/80 -z-10"
                              />
                            )}
                            <Icon
                              className={cn(
                                "h-[15px] w-[15px] shrink-0",
                                active ? "text-trust" : "text-ink-subtle"
                              )}
                            />
                            <span className="truncate">{item.label}</span>
                          </>
                        );
                      }}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-2.5 border-t border-border space-y-2">
          <div className="px-2.5 py-2 rounded-lg bg-trust-soft/75 border border-trust/20 flex items-center gap-2">
            <ShieldCheck className="h-3.5 w-3.5 text-trust shrink-0" />
            <div className="text-[11px] leading-tight">
              <div className="font-semibold text-trust">Approval Gate On</div>
              <div className="text-ink-muted text-[10.5px]">Zero real payments</div>
            </div>
          </div>
          <div className="px-2.5 flex items-center justify-between text-[11px] text-ink-muted">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-trust" />
              FastAPI v0.4
            </span>
            <button
              onClick={toggleTheme}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-md hover:bg-surface-subtle text-ink-muted hover:text-ink transition-colors"
              aria-label="Toggle theme"
            >
              {theme === "light" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
              <span>{theme === "light" ? "Dark" : "Light"}</span>
            </button>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden flex">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-ink/40 backdrop-blur-[2px]"
              onClick={() => setMobileOpen(false)}
            />
            <motion.aside
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", stiffness: 380, damping: 36 }}
              className="relative w-64 max-w-[82vw] bg-surface border-r border-border flex flex-col h-full shadow-elevated"
            >
              <div className="h-14 px-4 flex items-center justify-between border-b border-border">
                <Link
                  to="/"
                  onClick={() => setMobileOpen(false)}
                  className="flex items-center gap-2"
                >
                  <BrandMark className="h-7 w-7" />
                  <span className="text-sm font-semibold">Spend It Right</span>
                </Link>
                <button
                  onClick={() => setMobileOpen(false)}
                  className="p-1.5 rounded-lg text-ink-muted hover:bg-surface-subtle"
                  aria-label="Close menu"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <nav className="flex-1 p-3 space-y-4 overflow-y-auto">
                {NAV_GROUPS.map((group) => (
                  <div key={group.label}>
                    <div className="px-2.5 mb-1 text-[10px] font-semibold uppercase tracking-wider text-ink-subtle">
                      {group.label}
                    </div>
                    <div className="space-y-0.5">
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
                                "flex items-center gap-2.5 px-2.5 py-2 rounded-lg text-sm font-medium transition-colors",
                                isActive || forceActive
                                  ? "bg-surface-subtle text-ink"
                                  : "text-ink-muted hover:text-ink hover:bg-surface-subtle/60"
                              )
                            }
                          >
                            <Icon className="h-4 w-4" />
                            <span>{item.label}</span>
                          </NavLink>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </nav>
              <div className="p-3 border-t border-border flex items-center justify-between text-xs text-ink-muted">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full bg-trust" />
                  FastAPI v0.4
                </span>
                <button
                  onClick={toggleTheme}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md border border-border bg-canvas text-ink-muted hover:text-ink"
                >
                  {theme === "light" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
                  <span>{theme === "light" ? "Dark" : "Light"}</span>
                </button>
              </div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main Column */}
      <div className="flex-1 lg:pl-[236px] flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-14 bg-canvas/85 backdrop-blur-md border-b border-border px-4 sm:px-6 lg:px-8 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink"
              aria-label="Open menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="hidden sm:flex items-center gap-1.5 text-xs text-ink-muted">
              <Link to="/" className="hover:text-ink transition-colors">SRIJANX</Link>
              <ChevronRight className="h-3.5 w-3.5 text-ink-subtle" />
              <span className="font-medium text-ink">{pageTitle}</span>
            </div>
            <div className="sm:hidden text-sm font-semibold truncate">{pageTitle}</div>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden md:block">
              <DemoDataBanner compact />
            </div>
            <Link
              to="/app/campaigns/new"
              className="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg bg-ink text-canvas text-xs font-medium hover:opacity-90 transition-opacity shadow-sm"
            >
              <PlusCircle className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">New Campaign</span>
            </Link>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
