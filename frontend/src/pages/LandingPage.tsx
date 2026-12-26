import { useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  ShieldAlert,
  TrendingUp,
  Cpu,
  CheckCircle2,
  Lock,
  Sparkles,
  Sun,
  Moon,
  ArrowUpRight,
  ShieldCheck,
  Target,
  Layers,
  Activity,
} from "lucide-react";
import { ResponsiveContainer, PieChart, Pie, Cell, Tooltip } from "recharts";
import { useTheme } from "@/lib/theme";
import { BrandMark, CHART_PALETTE, CHART_TOOLTIP_STYLE, DemoDataBanner } from "@/components/ui";
import { cn, formatINR } from "@/lib/format";

const AGENTS = [
  {
    icon: TrendingUp,
    tag: "AGENT 01",
    name: "Trend Scout v2",
    metric: "+0.3110",
    metricLabel: "Mean Spearman",
    desc: "Forecasts 4-week topic growth across 80 frozen Tech & Gaming tags via damped exponential smoothing under a strict 7-day lag.",
    iconWrap: "from-forecast to-indigo text-white shadow-sm",
    tint: "hover:border-forecast/40",
    pill: "bg-forecast-soft text-forecast border-forecast/20",
  },
  {
    icon: BarChart3,
    tag: "AGENT 02",
    name: "Influencer Intel v2",
    metric: "77.93%",
    metricLabel: "80% Coverage",
    desc: "Quantile LightGBM (P10 / P50 / P90) with independent Split-CQR calibration. Significantly beats baselines across seen & unseen creators.",
    iconWrap: "from-trust to-emerald-500 text-white shadow-sm",
    tint: "hover:border-trust/40",
    pill: "bg-trust-soft text-trust border-trust/20",
  },
  {
    icon: ShieldAlert,
    tag: "AGENT 03",
    name: "Campaign Auditor v2",
    metric: "0.716",
    metricLabel: "ROC-AUC (synth.)",
    desc: "Detects extreme spikes, drops, dormancy bursts, and title spam while keeping genuine brief fit strictly decoupled to surface conflicts.",
    iconWrap: "from-amber to-orange-500 text-white shadow-sm",
    tint: "hover:border-amber/40",
    pill: "bg-amber-soft text-amber border-amber/20",
  },
  {
    icon: Cpu,
    tag: "OPTIMIZER",
    name: "HiGHS MILP Solver",
    metric: "5 / 5",
    metricLabel: "Exact Rules",
    desc: "Solves integer post allocations with diminishing returns in <0.3s. Never silently relaxes budget, cap, or creator-count rules.",
    iconWrap: "from-indigo to-violet text-white shadow-sm",
    tint: "hover:border-violet/40",
    pill: "bg-violet-soft text-violet border-violet/20",
  },
];

// Real verified Phase 4 ₹10,00,000 v1 demo output (historical_youniverse_2019_demo)
const DEMO_DONUT = [
  { name: "Band 5 · Mega (1)", value: 300000, color: CHART_PALETTE.violet },
  { name: "Band 3 · Mid (5)", value: 460000, color: CHART_PALETTE.blue },
  { name: "Band 2 · Micro (7)", value: 240000, color: CHART_PALETTE.teal },
];

const WORKFLOW = [
  {
    step: "01",
    icon: Target,
    title: "Define Brief",
    desc: "Brand goal, audience, avoid guardrails & fixed INR budget.",
    accent: "from-forecast to-indigo",
  },
  {
    step: "02",
    icon: Activity,
    title: "Agent Scoring",
    desc: "Three independent ML models evaluate 624 historical creators.",
    accent: "from-indigo to-violet",
  },
  {
    step: "03",
    icon: Layers,
    title: "Exact Allocation",
    desc: "MILP optimizer assigns posts with risk & diminishing-return penalties.",
    accent: "from-violet to-trust",
  },
  {
    step: "04",
    icon: ShieldCheck,
    title: "Edit & Approve",
    desc: "Refine in plain language, diff v1 → v2, sign off the exact revision.",
    accent: "from-trust to-emerald-500",
  },
];

const PREVIEW_TABS = [
  { id: "overview", label: "Allocation Mix" },
  { id: "uncertainty", label: "MC Range" },
  { id: "rules", label: "Rule Audit" },
] as const;

type PreviewTab = (typeof PREVIEW_TABS)[number]["id"];

export function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const [previewTab, setPreviewTab] = useState<PreviewTab>("overview");

  return (
    <div className="min-h-screen bg-canvas text-ink overflow-x-hidden">
      {/* Navbar */}
      <header className="sticky top-0 z-30 border-b border-border/80 bg-canvas/85 backdrop-blur-md">
        <div className="max-w-[1240px] mx-auto px-5 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <BrandMark className="h-8 w-8" />
            <span className="text-[15px] font-bold font-display tracking-tight">Spend It Right</span>
            <span className="hidden sm:inline-block h-4 w-px bg-border" />
            <span className="hidden sm:inline text-xs font-semibold text-indigo">SRIJANX</span>
          </div>

          <nav className="hidden md:flex items-center gap-7 text-[13px] text-ink-muted font-medium">
            <a href="#agents" className="hover:text-indigo transition-colors">Architecture</a>
            <a href="#workflow" className="hover:text-indigo transition-colors">Workflow</a>
            <Link to="/app/eval" className="hover:text-indigo transition-colors">Evaluation Lab</Link>
            <Link to="/app/creators" className="hover:text-indigo transition-colors">Creators</Link>
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl border border-border bg-surface text-ink-muted hover:text-ink transition-colors shadow-sm"
              aria-label="Toggle theme"
            >
              {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </button>
            <Link
              to="/app"
              className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl brand-gradient text-white text-[13px] font-semibold hover:brightness-105 transition-all shadow-[0_6px_16px_-4px_rgba(79,70,229,0.42)]"
            >
              Launch App
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative hero-radial border-b border-border/70 overflow-hidden">
        <div className="absolute inset-0 bg-grid-subtle opacity-60 pointer-events-none [mask-image:radial-gradient(ellipse_75%_65%_at_50%_30%,black,transparent)]" />
        {/* Soft ambient orbs */}
        <div className="absolute -top-24 right-[8%] w-72 h-72 rounded-full bg-violet/15 blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 left-[5%] w-64 h-64 rounded-full bg-trust/15 blur-3xl pointer-events-none" />

        <div className="relative max-w-[1240px] mx-auto px-5 pt-14 pb-16 lg:pt-20 lg:pb-24 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          {/* Left Editorial Column */}
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, ease: "easeOut" }}
            className="lg:col-span-6 space-y-6"
          >
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full border border-indigo/20 bg-surface/90 text-[11.5px] font-semibold text-indigo shadow-sm">
              <Sparkles className="h-3.5 w-3.5 text-violet" />
              EnCode 2027 · IIT Guwahati × Live2.ai
            </div>

            <h1 className="text-[40px] sm:text-[54px] font-extrabold font-display tracking-[-0.035em] text-ink leading-[1.04]">
              Plan creator budgets with{" "}
              <span className="text-gradient">calibrated proof</span>, not guesswork.
            </h1>

            <p className="text-[15.5px] sm:text-[17px] text-ink-muted leading-relaxed max-w-xl">
              An AI marketing intelligence platform combining three leak-free ML agents
              with an exact integer optimizer — returning P10–P50–P90 view ranges,
              conflict audits, plain-language revisions, and mandatory human approval.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                to="/app/campaigns/new"
                className="inline-flex items-center gap-2 h-12 px-6 rounded-xl brand-gradient text-white text-sm font-semibold hover:brightness-105 transition-all shadow-[0_10px_24px_-6px_rgba(79,70,229,0.5)] active:scale-[0.985]"
              >
                <Sparkles className="h-4 w-4" />
                Create a Campaign
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/app/plans/latest"
                className="inline-flex items-center gap-2 h-12 px-6 rounded-xl border border-border-strong bg-surface text-ink text-sm font-semibold hover:bg-surface-subtle transition-colors shadow-sm"
              >
                Open Plan Workspace
              </Link>
            </div>

            <div className="pt-1">
              <DemoDataBanner />
            </div>
          </motion.div>

          {/* Right: Interactive Live-Blueprint Preview (REAL Verified Phase 4 Output) */}
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.55, delay: 0.1, ease: "easeOut" }}
            className="lg:col-span-6"
          >
            <div className="relative rounded-2xl border border-indigo/25 bg-surface shadow-[0_28px_70px_-18px_rgba(79,70,229,0.22)] overflow-hidden">
              <div className="h-1 w-full bg-gradient-to-r from-forecast via-indigo to-trust" />
              {/* Window chrome */}
              <div className="px-4 py-2.5 border-b border-border bg-surface-subtle/60 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose/60" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber/70" />
                  <span className="h-2.5 w-2.5 rounded-full bg-trust/70" />
                  <span className="ml-2 text-[11px] font-mono text-ink-muted truncate">
                    plan / budget-gaming-headset / v1
                  </span>
                </div>
                <span className="px-2.5 py-0.5 rounded-md bg-amber-soft text-amber border border-amber/25 text-[10px] font-bold shrink-0">
                  Pending Approval
                </span>
              </div>

              {/* Interactive Preview Tabs */}
              <div className="px-5 pt-3 border-b border-border flex items-center gap-5 bg-surface">
                {PREVIEW_TABS.map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setPreviewTab(tab.id)}
                    className={cn(
                      "relative pb-2.5 text-[12.5px] font-semibold transition-colors",
                      previewTab === tab.id ? "text-indigo" : "text-ink-muted hover:text-ink"
                    )}
                  >
                    {tab.label}
                    {previewTab === tab.id && (
                      <motion.span
                        layoutId="landing-preview-tab"
                        transition={{ type: "spring", stiffness: 450, damping: 35 }}
                        className="absolute inset-x-0 bottom-0 h-[2.5px] rounded-full brand-gradient"
                      />
                    )}
                  </button>
                ))}
              </div>

              <div className="p-5 space-y-4 min-h-[310px] flex flex-col justify-between">
                {/* Summary row */}
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="text-[10.5px] uppercase tracking-wider text-indigo font-bold">
                      Verified Phase 4 Demo · Optimal HiGHS
                    </div>
                    <div className="text-xl sm:text-2xl font-bold font-mono tabular text-ink mt-0.5">
                      ₹10,00,000 Allocated
                    </div>
                  </div>
                  <div className="text-right font-mono tabular">
                    <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-bold">
                      Portfolio P50 Views
                    </div>
                    <div className="text-xl sm:text-2xl font-bold text-gradient mt-0.5">
                      14.27M
                    </div>
                  </div>
                </div>

                <AnimatePresence mode="wait">
                  {previewTab === "overview" && (
                    <motion.div
                      key="overview"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.18 }}
                      className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-center"
                    >
                      <div className="sm:col-span-5 h-44 relative">
                        <ResponsiveContainer width="100%" height="100%">
                          <PieChart>
                            <Pie
                              data={DEMO_DONUT}
                              dataKey="value"
                              nameKey="name"
                              innerRadius={48}
                              outerRadius={70}
                              paddingAngle={3}
                              stroke="none"
                            >
                              {DEMO_DONUT.map((seg) => (
                                <Cell key={seg.name} fill={seg.color} />
                              ))}
                            </Pie>
                            <Tooltip
                              formatter={(val: number) => formatINR(val)}
                              contentStyle={CHART_TOOLTIP_STYLE}
                            />
                          </PieChart>
                        </ResponsiveContainer>
                        <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                          <span className="text-[10px] font-semibold text-ink-subtle uppercase">Creators</span>
                          <span className="text-lg font-bold font-mono text-ink">13</span>
                        </div>
                      </div>

                      <div className="sm:col-span-7 space-y-2.5">
                        {DEMO_DONUT.map((seg) => {
                          const pct = ((seg.value / 1_000_000) * 100).toFixed(0);
                          return (
                            <div
                              key={seg.name}
                              className="p-2.5 rounded-xl border border-border bg-canvas/70 flex items-center justify-between gap-2 text-xs"
                            >
                              <div className="flex items-center gap-2 min-w-0">
                                <span
                                  className="h-3 w-3 rounded-md shrink-0"
                                  style={{ backgroundColor: seg.color }}
                                />
                                <span className="font-semibold text-ink truncate">{seg.name}</span>
                              </div>
                              <div className="font-mono tabular text-right shrink-0">
                                <span className="font-bold text-ink">{formatINR(seg.value, true)}</span>
                                <span className="ml-1.5 text-[10.5px] text-ink-subtle">{pct}%</span>
                              </div>
                            </div>
                          );
                        })}
                        <div className="px-2.5 py-1.5 rounded-lg bg-trust-soft/65 border border-trust/20 flex items-center justify-between text-[11px] font-mono">
                          <span className="text-trust font-semibold">Blended CPM (P50)</span>
                          <span className="font-bold text-trust">₹70 / 1K views</span>
                        </div>
                      </div>
                    </motion.div>
                  )}

                  {previewTab === "uncertainty" && (
                    <motion.div
                      key="uncertainty"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.18 }}
                      className="space-y-3"
                    >
                      <div className="rounded-xl border border-indigo/20 bg-gradient-to-br from-forecast-soft/60 via-surface to-violet-soft/45 p-4 space-y-3">
                        <div className="flex items-center justify-between text-[11.5px]">
                          <span className="font-semibold text-ink">Correlated 80% Uncertainty Range</span>
                          <span className="font-mono tabular text-indigo font-medium">2,000 MC draws</span>
                        </div>
                        <div className="relative h-8 flex items-center">
                          <div className="w-full h-2 rounded-full bg-surface-subtle" />
                          <div className="absolute left-[18%] right-[14%] h-4 rounded-full bg-gradient-to-r from-forecast/30 via-indigo/35 to-violet/30 border border-indigo/50" />
                          <div
                            className="absolute left-[34%] h-6 w-[2px] rounded-full bg-ink/60"
                            title="Sum of individual P50: 9.55M"
                          />
                          <div className="absolute left-[48%] h-4 w-4 -translate-x-1/2 rounded-full brand-gradient ring-2 ring-surface shadow-md" />
                        </div>
                        <div className="flex justify-between text-[11.5px] font-mono tabular text-ink-muted">
                          <span>P10: <strong className="text-ink">7.50M</strong></span>
                          <span>P50: <strong className="text-indigo">14.27M</strong></span>
                          <span>P90: <strong className="text-ink">33.76M</strong></span>
                        </div>
                      </div>
                      <div className="grid grid-cols-2 gap-3 text-xs">
                        <div className="p-3.5 rounded-xl border border-border bg-canvas/60">
                          <div className="text-ink-subtle text-[11px]">Sum of Individual P50s</div>
                          <div className="mt-1 font-mono tabular text-base font-bold text-ink">9.55M</div>
                        </div>
                        <div className="p-3.5 rounded-xl border border-trust/25 bg-trust-soft/55">
                          <div className="text-trust text-[11px] font-medium">Intel v2 80% Coverage</div>
                          <div className="mt-1 font-mono tabular text-base font-bold text-trust">77.93%</div>
                        </div>
                      </div>
                    </motion.div>
                  )}

                  {previewTab === "rules" && (
                    <motion.div
                      key="rules"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -6 }}
                      transition={{ duration: 0.18 }}
                      className="space-y-2"
                    >
                      {[
                        { rule: "Minimum Creators (≥ 4)", actual: "13 selected" },
                        { rule: "Maximum Mega Creators (≤ 2)", actual: "1 mega (Band 5)" },
                        { rule: "Max Posts / Creator (≤ 3)", actual: "Verified by MILP" },
                        { rule: "Per-Creator Spend Cap (≤ 35%)", actual: "30.0% highest share" },
                        { rule: "Budget Ceiling (₹10,00,000)", actual: "Exact match" },
                      ].map((item) => (
                        <div
                          key={item.rule}
                          className="px-3.5 py-2.5 rounded-xl border border-trust/20 bg-trust-soft/50 flex items-center justify-between gap-2 text-xs"
                        >
                          <span className="inline-flex items-center gap-2 font-semibold text-ink">
                            <ShieldCheck className="h-3.5 w-3.5 text-trust shrink-0" />
                            {item.rule}
                          </span>
                          <span className="font-mono tabular text-[11px] font-bold text-trust shrink-0">
                            {item.actual}
                          </span>
                        </div>
                      ))}
                    </motion.div>
                  )}
                </AnimatePresence>

                {/* Constraint pill bar */}
                <div className="flex flex-wrap gap-1.5 text-[10px] font-mono pt-2 border-t border-border/70">
                  {["✓ ≥4 Creators (13)", "✓ ≤2 Mega (1)", "✓ ≤3 Posts", "✓ ≤35% Cap (30%)", "✓ Budget Exact"].map((lbl) => (
                    <span key={lbl} className="px-2 py-0.5 rounded-md bg-trust-soft text-trust border border-trust/20 font-semibold">
                      {lbl}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* Verified Metrics Band */}
      <section className="max-w-[1240px] mx-auto px-5 py-12">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            { label: "Eligible Creators", value: "624", sub: "500 test-active · Bands 2–5", tone: "from-forecast-soft/80 to-surface border-forecast/25 text-forecast" },
            { label: "Intel v2 Test MAE", value: "0.7055", sub: "−0.0703 vs baseline (95% CI < 0)", tone: "from-indigo-soft/80 to-surface border-indigo/25 text-indigo" },
            { label: "80% Interval Coverage", value: "77.9%", sub: "Target band: 75%–85%", tone: "from-trust-soft/80 to-surface border-trust/25 text-trust" },
            { label: "Automated Tests", value: "36 / 36", sub: "Leakage, MILP, API & approval", tone: "from-violet-soft/80 to-surface border-violet/25 text-violet" },
          ].map((m, idx) => (
            <motion.div
              key={m.label}
              initial={{ opacity: 0, y: 10 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.3, delay: idx * 0.05 }}
              className={cn("p-5 rounded-2xl border bg-gradient-to-br shadow-card", m.tone)}
            >
              <div className="text-[10.5px] font-bold uppercase tracking-[0.08em] text-ink-muted">
                {m.label}
              </div>
              <div className="mt-2 text-2xl sm:text-3xl font-bold font-mono tabular tracking-tight">
                {m.value}
              </div>
              <div className="mt-1 text-xs text-ink-muted">{m.sub}</div>
            </motion.div>
          ))}
        </div>
      </section>

      {/* Bento Architecture */}
      <section id="agents" className="border-t border-border/80 bg-surface/60 py-16">
        <div className="max-w-[1240px] mx-auto px-5">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8">
            <div className="max-w-xl">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-violet-soft border border-violet/20 text-[11px] font-bold uppercase tracking-wider text-violet">
                Multi-Agent Intelligence
              </div>
              <h2 className="mt-3 text-2xl sm:text-3xl font-bold font-display tracking-tight">
                Four specialized engines. Zero hallucinated math.
              </h2>
            </div>
            <Link
              to="/app/eval"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo hover:underline"
            >
              Inspect Evaluation Lab
              <ArrowUpRight className="h-4 w-4" />
            </Link>
          </div>

          {/* Visual Data Flow Strip */}
          <div className="mb-6 rounded-2xl border border-indigo/20 bg-gradient-to-r from-forecast-soft/55 via-indigo-soft/45 to-trust-soft/55 px-4 py-3.5 flex flex-wrap items-center justify-center gap-2 sm:gap-2.5 text-xs font-semibold">
            <span className="px-3 py-1.5 rounded-xl bg-surface border border-border text-ink shadow-sm">
              Brief &amp; INR Budget
            </span>
            <ArrowRight className="hidden lg:inline h-3.5 w-3.5 text-indigo shrink-0" />
            <span className="inline-flex flex-wrap items-center justify-center gap-1.5 px-2.5 py-1 rounded-xl bg-surface/65 border border-border/80">
              <span className="px-2 py-0.5 rounded-lg bg-forecast-soft text-forecast border border-forecast/25">
                Trend Scout
              </span>
              <span className="text-ink-subtle font-mono">+</span>
              <span className="px-2 py-0.5 rounded-lg bg-trust-soft text-trust border border-trust/25">
                Influencer Intel
              </span>
              <span className="text-ink-subtle font-mono">+</span>
              <span className="px-2 py-0.5 rounded-lg bg-amber-soft text-amber border border-amber/25">
                Campaign Auditor
              </span>
            </span>
            <ArrowRight className="hidden lg:inline h-3.5 w-3.5 text-indigo shrink-0" />
            <span className="px-3 py-1.5 rounded-xl brand-gradient text-white shadow-sm">
              HiGHS MILP Solver
            </span>
            <ArrowRight className="hidden lg:inline h-3.5 w-3.5 text-trust shrink-0" />
            <span className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-surface border border-trust/30 text-trust shadow-sm">
              <Lock className="h-3 w-3" /> Human Approval
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {AGENTS.map((a, idx) => {
              const Icon = a.icon;
              return (
                <motion.div
                  key={a.name}
                  initial={{ opacity: 0.9, y: 10 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: "some" }}
                  transition={{ duration: 0.22, delay: idx * 0.03 }}
                  className={cn(
                    "group relative overflow-hidden rounded-2xl border border-border bg-surface shadow-card p-5 flex flex-col hover:shadow-card-hover hover:-translate-y-1 transition-all duration-200",
                    a.tint
                  )}
                >
                  <div className="flex items-center justify-between">
                    <div className={cn("h-10 w-10 rounded-xl bg-gradient-to-br flex items-center justify-center", a.iconWrap)}>
                      <Icon className="h-5 w-5" />
                    </div>
                    <span className={cn("px-2 py-0.5 rounded-md border text-[10px] font-mono font-bold tracking-wider", a.pill)}>
                      {a.tag}
                    </span>
                  </div>
                  <h3 className="mt-4 text-[15px] font-bold font-display text-ink">{a.name}</h3>
                  <div className="mt-2 pt-2 border-t border-border/70 flex items-baseline gap-2">
                    <span className="text-xl font-mono tabular font-bold text-ink">{a.metric}</span>
                    <span className="text-[11px] font-medium text-ink-muted">{a.metricLabel}</span>
                  </div>
                  <p className="mt-2 text-xs text-ink-muted leading-relaxed flex-1">{a.desc}</p>
                </motion.div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Workflow & Guarantees */}
      <section id="workflow" className="border-t border-border/80 py-16">
        <div className="max-w-[1240px] mx-auto px-5">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
            <div>
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-forecast-soft border border-forecast/20 text-[11px] font-bold uppercase tracking-wider text-forecast">
                Operating Workflow
              </div>
              <h2 className="mt-3 text-2xl sm:text-3xl font-bold font-display tracking-tight">
                Brief to approved plan in four auditable steps
              </h2>
            </div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-trust px-3.5 py-1.5 rounded-full bg-trust-soft border border-trust/25 shadow-sm">
              <Lock className="h-3.5 w-3.5" />
              Mandatory human approval gate
            </div>
          </div>

          <div className="relative grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* Desktop connecting line */}
            <div
              className="hidden lg:block absolute top-9 left-12 right-12 h-[2px] bg-gradient-to-r from-forecast/35 via-indigo/35 to-trust/40 pointer-events-none"
              aria-hidden="true"
            />
            {WORKFLOW.map((w, idx) => {
              const Icon = w.icon;
              return (
                <motion.div
                  key={w.step}
                  initial={{ opacity: 0.9, y: 10 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true, amount: "some" }}
                  transition={{ duration: 0.22, delay: idx * 0.03 }}
                  className="relative rounded-2xl border border-border bg-surface shadow-card p-5 hover:shadow-card-hover hover:border-indigo/30 transition-all"
                >
                  <div className="flex items-center justify-between">
                    <span className={cn("relative z-10 inline-flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br text-white shadow-sm", w.accent)}>
                      <Icon className="h-4 w-4" />
                    </span>
                    <span className="font-mono text-xs font-bold text-ink-subtle bg-surface-subtle px-2 py-0.5 rounded-md">
                      {w.step}
                    </span>
                  </div>
                  <h3 className="mt-4 text-[15px] font-bold font-display text-ink">{w.title}</h3>
                  <p className="mt-1.5 text-xs text-ink-muted leading-relaxed">{w.desc}</p>
                </motion.div>
              );
            })}
          </div>

          {/* Gradient CTA Banner */}
          <div className="mt-14 rounded-3xl brand-gradient text-white p-8 sm:p-12 relative overflow-hidden shadow-[0_24px_60px_-16px_rgba(79,70,229,0.45)]">
            <div className="absolute inset-0 bg-dot-subtle opacity-20 pointer-events-none" />
            <div className="absolute -right-20 -bottom-20 w-72 h-72 rounded-full bg-teal-300/25 blur-3xl pointer-events-none" />
            <div className="relative flex flex-col md:flex-row md:items-center justify-between gap-6">
              <div className="max-w-xl">
                <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/15 border border-white/20 text-xs font-semibold text-white mb-3">
                  <CheckCircle2 className="h-3.5 w-3.5 text-teal-200" />
                  Ready for live judge walkthrough
                </div>
                <h3 className="text-2xl sm:text-3xl font-bold font-display tracking-tight">
                  Run the official ₹10,00,000 Tech &amp; Gaming campaign now
                </h3>
                <p className="mt-2.5 text-sm text-white/85 leading-relaxed">
                  Edit constraints in plain language, inspect v1 → v2 diffs live, and verify every official rule in real time.
                </p>
              </div>
              <Link
                to="/app/campaigns/new"
                className="inline-flex items-center gap-2 h-12 px-6 rounded-xl bg-white text-indigo text-sm font-bold hover:bg-indigo-50 transition-colors shrink-0 shadow-lg"
              >
                Start Campaign Wizard
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-border/80 py-7 bg-surface/50">
        <div className="max-w-[1240px] mx-auto px-5 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-ink-muted">
          <div className="flex items-center gap-2.5">
            <BrandMark className="h-6 w-6" />
            <span><strong className="text-ink">Spend It Right</strong> · Team SRIJANX · EnCode 2027 (IIT Guwahati)</span>
          </div>
          <div>
            Past posts suggest what may work; they do not prove what will. · YouNiverse (CC-BY-4.0)
          </div>
        </div>
      </footer>
    </div>
  );
}
