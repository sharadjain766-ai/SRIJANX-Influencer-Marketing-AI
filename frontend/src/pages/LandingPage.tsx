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
} from "lucide-react";
import { useTheme } from "@/lib/theme";
import { BrandMark, DemoDataBanner } from "@/components/ui";
import { cn } from "@/lib/format";

const AGENTS = [
  {
    icon: TrendingUp,
    tag: "AGENT 01",
    name: "Trend Scout v2",
    metric: "+0.3110",
    metricLabel: "Mean Spearman",
    desc: "Forecasts 4-week topic growth across 80 frozen Tech & Gaming tags via damped exponential smoothing under a strict 7-day lag.",
    accent: "text-forecast bg-forecast-soft border-forecast/25",
  },
  {
    icon: BarChart3,
    tag: "AGENT 02",
    name: "Influencer Intel v2",
    metric: "77.93%",
    metricLabel: "80% Coverage",
    desc: "Quantile LightGBM (P10 / P50 / P90) with independent Split-CQR calibration. Significantly beats baselines across seen & unseen creators.",
    accent: "text-trust bg-trust-soft border-trust/25",
  },
  {
    icon: ShieldAlert,
    tag: "AGENT 03",
    name: "Campaign Auditor v2",
    metric: "0.716",
    metricLabel: "ROC-AUC (synth.)",
    desc: "Detects extreme spikes, drops, dormancy bursts, and title spam while keeping genuine brief fit strictly decoupled to surface conflicts.",
    accent: "text-amber bg-amber-soft border-amber/25",
  },
  {
    icon: Cpu,
    tag: "SOLVER",
    name: "HiGHS MILP Optimizer",
    metric: "5 / 5",
    metricLabel: "Exact Rules",
    desc: "Solves integer post allocations with diminishing returns in <0.3s. Never silently relaxes budget, cap, or creator-count rules.",
    accent: "text-ink bg-surface-subtle border-border-strong",
  },
];

// Real verified Phase 4 ₹10,00,000 v1 demo output (historical_youniverse_2019_demo)
const DEMO_ALLOC_BAR = [
  { label: "Band 5 (Mega · 1)", pct: 30, amount: "₹3.00L", color: "bg-ink" },
  { label: "Band 3 (Mid · 5)", pct: 46, amount: "₹4.60L", color: "bg-forecast" },
  { label: "Band 2 (Micro · 7)", pct: 24, amount: "₹2.40L", color: "bg-trust" },
];

const WORKFLOW = [
  { step: "01", title: "Define Brief", desc: "Brand goal, audience, avoid guardrails & fixed INR budget." },
  { step: "02", title: "Agent Scoring", desc: "Three independent models evaluate 624 historical creators." },
  { step: "03", title: "Exact Allocation", desc: "MILP optimizer assigns posts with risk & diminishing-return penalties." },
  { step: "04", title: "Edit & Approve", desc: "Refine in plain language, diff v1 → v2, sign off the exact revision." },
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
        <div className="max-w-[1200px] mx-auto px-5 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <BrandMark className="h-7 w-7" />
            <span className="text-sm font-semibold tracking-tight">Spend It Right</span>
            <span className="hidden sm:inline-block h-3.5 w-px bg-border" />
            <span className="hidden sm:inline text-xs text-ink-muted">SRIJANX</span>
          </div>

          <nav className="hidden md:flex items-center gap-7 text-[13px] text-ink-muted font-medium">
            <a href="#agents" className="hover:text-ink transition-colors">Architecture</a>
            <a href="#workflow" className="hover:text-ink transition-colors">Workflow</a>
            <Link to="/app/eval" className="hover:text-ink transition-colors">Evaluation Lab</Link>
            <Link to="/app/creators" className="hover:text-ink transition-colors">Creators</Link>
          </nav>

          <div className="flex items-center gap-2">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-border bg-surface text-ink-muted hover:text-ink transition-colors"
              aria-label="Toggle theme"
            >
              {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </button>
            <Link
              to="/app"
              className="inline-flex items-center gap-1.5 h-9 px-4 rounded-lg bg-ink text-canvas text-[13px] font-medium hover:opacity-90 transition-opacity shadow-sm"
            >
              Launch App
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      {/* Split Hero with subtle grid & ambient gradient */}
      <section className="relative hero-radial border-b border-border/70">
        <div className="absolute inset-0 bg-grid-subtle opacity-[0.42] pointer-events-none [mask-image:radial-gradient(ellipse_75%_65%_at_50%_30%,black,transparent)]" />

        <div className="relative max-w-[1200px] mx-auto px-5 pt-14 pb-16 lg:pt-20 lg:pb-20 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          {/* Left Editorial Column */}
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, ease: "easeOut" }}
            className="lg:col-span-6 space-y-6"
          >
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-border bg-surface/90 text-[11.5px] font-medium text-ink-muted shadow-sm">
              <span className="h-1.5 w-1.5 rounded-full bg-trust" />
              EnCode 2027 · IIT Guwahati × Live2.ai
            </div>

            <h1 className="text-[40px] sm:text-[52px] font-semibold tracking-[-0.035em] text-ink leading-[1.04]">
              Plan creator budgets with{" "}
              <span className="text-trust">calibrated proof</span>, not guesswork.
            </h1>

            <p className="text-[15.5px] sm:text-[16.5px] text-ink-muted leading-relaxed max-w-xl">
              An AI marketing intelligence platform combining three leak-free ML agents
              with an exact integer optimizer — returning P10–P50–P90 view ranges,
              conflict audits, plain-language revisions, and mandatory human approval.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                to="/app/campaigns/new"
                className="inline-flex items-center gap-2 h-11 px-5 rounded-xl bg-ink text-canvas text-sm font-medium hover:opacity-90 transition-all shadow-sm active:scale-[0.99]"
              >
                <Sparkles className="h-4 w-4 text-trust" />
                Create a Campaign
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                to="/app/plans/latest"
                className="inline-flex items-center gap-2 h-11 px-5 rounded-xl border border-border-strong bg-surface text-ink text-sm font-medium hover:bg-surface-subtle transition-colors"
              >
                Open Plan Workspace
              </Link>
            </div>

            <div className="pt-2">
              <DemoDataBanner />
            </div>
          </motion.div>

          {/* Right: Interactive Live-Blueprint Preview (REAL Verified Phase 4 Output) */}
          <motion.div
            initial={{ opacity: 0, y: 18, scale: 0.985 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ duration: 0.55, delay: 0.1, ease: "easeOut" }}
            className="lg:col-span-6"
          >
            <div className="relative rounded-2xl border border-border-strong/75 bg-surface shadow-[0_24px_60px_-16px_rgba(18,19,22,0.14)] dark:shadow-[0_24px_60px_-16px_rgba(0,0,0,0.65)] overflow-hidden">
              {/* Window chrome */}
              <div className="px-4 py-2.5 border-b border-border bg-surface-subtle/60 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="h-2.5 w-2.5 rounded-full bg-border-strong" />
                  <span className="h-2.5 w-2.5 rounded-full bg-border-strong" />
                  <span className="h-2.5 w-2.5 rounded-full bg-border-strong" />
                  <span className="ml-2 text-[11px] font-mono text-ink-muted truncate">
                    plan / budget-gaming-headset / v1
                  </span>
                </div>
                <span className="px-2 py-0.5 rounded-md bg-amber-soft text-amber border border-amber/25 text-[10px] font-semibold shrink-0">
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
                      "relative pb-2.5 text-[12px] font-medium transition-colors",
                      previewTab === tab.id ? "text-ink" : "text-ink-muted hover:text-ink"
                    )}
                  >
                    {tab.label}
                    {previewTab === tab.id && (
                      <motion.span
                        layoutId="landing-preview-tab"
                        transition={{ type: "spring", stiffness: 450, damping: 35 }}
                        className="absolute inset-x-0 bottom-0 h-[2px] rounded-full bg-trust"
                      />
                    )}
                  </button>
                ))}
              </div>

              <div className="p-5 space-y-4 min-h-[296px] flex flex-col justify-between">
                {/* Summary row */}
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">
                      Verified Phase 4 Demo · Optimal HiGHS
                    </div>
                    <div className="text-xl font-semibold font-mono tabular text-ink mt-0.5">
                      ₹10,00,000 Allocated
                    </div>
                  </div>
                  <div className="text-right font-mono tabular">
                    <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">
                      Portfolio P50 Views
                    </div>
                    <div className="text-xl font-semibold text-forecast mt-0.5">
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
                      className="space-y-4"
                    >
                      <div className="space-y-2">
                        <div className="h-3 w-full rounded-full overflow-hidden flex gap-0.5 bg-surface-subtle">
                          {DEMO_ALLOC_BAR.map((seg) => (
                            <motion.div
                              key={seg.label}
                              initial={{ width: 0 }}
                              animate={{ width: `${seg.pct}%` }}
                              transition={{ duration: 0.65, ease: "easeOut" }}
                              className={`h-full ${seg.color}`}
                            />
                          ))}
                        </div>
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-muted">
                          {DEMO_ALLOC_BAR.map((seg) => (
                            <span key={seg.label} className="inline-flex items-center gap-1.5 font-mono tabular">
                              <span className={`h-2 w-2 rounded-sm ${seg.color}`} />
                              <span>{seg.label}</span>
                              <span className="text-ink font-semibold">{seg.amount}</span>
                            </span>
                          ))}
                        </div>
                      </div>

                      <div className="divide-y divide-border rounded-xl border border-border overflow-hidden text-xs">
                        {[
                          { name: "LDShadowLady", meta: "Gaming · Band 5 · 1 post", spend: "₹3.00L", range: "1.10M – 2.21M", tone: "text-trust" },
                          { name: "13 Selected · 29 Posts", meta: "1 mega · 5 mid · 7 micro", spend: "₹10.00L", range: "Blended ₹70 CPM", tone: "text-trust" },
                        ].map((row) => (
                          <div key={row.name} className="px-3.5 py-2.5 flex items-center justify-between gap-2 bg-canvas/55">
                            <div className="min-w-0">
                              <div className="font-semibold text-ink truncate">{row.name}</div>
                              <div className="text-[10.5px] text-ink-muted">{row.meta}</div>
                            </div>
                            <div className="text-right font-mono tabular shrink-0">
                              <div className="font-semibold text-ink">{row.spend}</div>
                              <div className={`text-[10.5px] ${row.tone}`}>{row.range}</div>
                            </div>
                          </div>
                        ))}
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
                      <div className="rounded-xl border border-border bg-canvas/70 p-4 space-y-2.5">
                        <div className="flex items-center justify-between text-[11px]">
                          <span className="font-medium text-ink">Correlated 80% Uncertainty Range</span>
                          <span className="font-mono tabular text-ink-muted">2,000 log-space MC draws</span>
                        </div>
                        <div className="relative h-7 flex items-center">
                          <div className="w-full h-1.5 rounded-full bg-surface-subtle" />
                          <div className="absolute left-[18%] right-[14%] h-3 rounded-full bg-forecast/20 border border-forecast/45" />
                          <div className="absolute left-[34%] h-5 w-[2px] rounded-full bg-ink/55" title="Sum of individual P50: 9.55M" />
                          <div className="absolute left-[48%] h-3.5 w-3.5 -translate-x-1/2 rounded-full bg-forecast ring-2 ring-surface shadow-sm" />
                        </div>
                        <div className="flex justify-between text-[11px] font-mono tabular text-ink-muted">
                          <span>P10: <strong className="text-ink">7.50M</strong></span>
                          <span>P50: <strong className="text-forecast">14.27M</strong></span>
                          <span>P90: <strong className="text-ink">33.76M</strong></span>
                        </div>
                      </div>
                      <div className="grid grid-cols-2 gap-2.5 text-[11px]">
                        <div className="p-3 rounded-lg border border-border bg-canvas/50">
                          <div className="text-ink-subtle">Sum of Individual P50s</div>
                          <div className="mt-1 font-mono tabular text-sm font-semibold text-ink">9.55M</div>
                        </div>
                        <div className="p-3 rounded-lg border border-border bg-canvas/50">
                          <div className="text-ink-subtle">Intel v2 80% Coverage</div>
                          <div className="mt-1 font-mono tabular text-sm font-semibold text-trust">77.93%</div>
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
                          className="px-3.5 py-2 rounded-lg border border-trust/20 bg-trust-soft/45 flex items-center justify-between gap-2 text-xs"
                        >
                          <span className="inline-flex items-center gap-2 font-medium text-ink">
                            <ShieldCheck className="h-3.5 w-3.5 text-trust shrink-0" />
                            {item.rule}
                          </span>
                          <span className="font-mono tabular text-[11px] font-semibold text-trust shrink-0">
                            {item.actual}
                          </span>
                        </div>
                      ))}
                    </motion.div>
                  )}
                </AnimatePresence>

                {/* Constraint pill bar */}
                <div className="flex flex-wrap gap-1.5 text-[10px] font-mono pt-1 border-t border-border/60">
                  {["✓ ≥4 Creators (13)", "✓ ≤2 Mega (1)", "✓ ≤3 Posts", "✓ ≤35% Cap (30%)", "✓ Budget Exact"].map((lbl) => (
                    <span key={lbl} className="px-2 py-0.5 rounded-md bg-trust-soft text-trust border border-trust/20 font-medium">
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
      <section className="max-w-[1200px] mx-auto px-5 py-12">
        <div className="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-border rounded-2xl border border-border bg-surface surface-elevated overflow-hidden">
          {[
            { label: "Eligible Creators", value: "624", sub: "500 test-active · Bands 2–5" },
            { label: "Intel v2 Test MAE", value: "0.7055", sub: "−0.0703 vs baseline (95% CI < 0)" },
            { label: "80% Interval Coverage", value: "77.9%", sub: "Target band: 75%–85%" },
            { label: "Automated Tests", value: "36 / 36", sub: "Leakage, MILP, API & approval" },
          ].map((m) => (
            <div key={m.label} className="p-5 sm:p-6">
              <div className="text-[10.5px] font-semibold uppercase tracking-[0.07em] text-ink-subtle">
                {m.label}
              </div>
              <div className="mt-2 text-2xl sm:text-3xl font-semibold font-mono tabular text-ink tracking-tight">
                {m.value}
              </div>
              <div className="mt-1 text-xs text-ink-muted">{m.sub}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Bento Architecture */}
      <section id="agents" className="border-t border-border bg-surface/40 py-16">
        <div className="max-w-[1200px] mx-auto px-5">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
            <div className="max-w-xl">
              <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-trust">
                Multi-Agent Intelligence
              </div>
              <h2 className="mt-2 text-2xl sm:text-3xl font-semibold tracking-tight">
                Four specialized engines. Zero hallucinated math.
              </h2>
            </div>
            <Link
              to="/app/eval"
              className="inline-flex items-center gap-1 text-sm font-medium text-forecast hover:underline"
            >
              Inspect Evaluation Lab
              <ArrowUpRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {AGENTS.map((a, idx) => {
              const Icon = a.icon;
              return (
                <motion.div
                  key={a.name}
                  initial={{ opacity: 0, y: 12 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.35, delay: idx * 0.05 }}
                  className="group relative overflow-hidden rounded-xl border border-border bg-surface surface-elevated p-5 flex flex-col hover:border-border-strong hover:-translate-y-0.5 transition-all duration-200"
                >
                  <div className="absolute inset-x-0 top-0 h-[2px] bg-border-strong/50 group-hover:bg-trust transition-colors" />
                  <div className="flex items-center justify-between">
                    <div className={`h-9 w-9 rounded-lg border flex items-center justify-center ${a.accent}`}>
                      <Icon className="h-4 w-4" />
                    </div>
                    <span className="text-[10px] font-mono font-semibold text-ink-subtle tracking-wider">
                      {a.tag}
                    </span>
                  </div>
                  <h3 className="mt-4 text-sm font-semibold text-ink">{a.name}</h3>
                  <div className="mt-2 pt-2 border-t border-border/70 flex items-baseline gap-2">
                    <span className="text-lg font-mono tabular font-semibold text-ink">{a.metric}</span>
                    <span className="text-[11px] text-ink-muted">{a.metricLabel}</span>
                  </div>
                  <p className="mt-2 text-xs text-ink-muted leading-relaxed flex-1">{a.desc}</p>
                </motion.div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Workflow & Guarantees */}
      <section id="workflow" className="border-t border-border py-16">
        <div className="max-w-[1200px] mx-auto px-5">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-[0.08em] text-forecast">
                Operating Workflow
              </div>
              <h2 className="mt-2 text-2xl sm:text-3xl font-semibold tracking-tight">
                Brief to approved plan in four auditable steps
              </h2>
            </div>
            <div className="inline-flex items-center gap-1.5 text-xs font-medium text-trust px-3 py-1 rounded-full bg-trust-soft border border-trust/20">
              <Lock className="h-3.5 w-3.5" />
              Mandatory human approval gate
            </div>
          </div>

          <div className="relative grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="hidden lg:block absolute top-[34px] left-[12%] right-[12%] h-px bg-border pointer-events-none" />
            {WORKFLOW.map((w, idx) => (
              <motion.div
                key={w.step}
                initial={{ opacity: 0, y: 10 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.3, delay: idx * 0.06 }}
                className="relative rounded-xl border border-border bg-surface surface-elevated p-5 hover:border-border-strong transition-colors"
              >
                <span className="inline-flex h-6 px-2 items-center rounded-md bg-canvas border border-border font-mono text-[11px] font-semibold text-ink-muted">
                  {w.step}
                </span>
                <h3 className="mt-3 text-sm font-semibold text-ink">{w.title}</h3>
                <p className="mt-1 text-xs text-ink-muted leading-relaxed">{w.desc}</p>
              </motion.div>
            ))}
          </div>

          {/* CTA Banner */}
          <div className="mt-12 rounded-2xl border border-border bg-ink text-canvas p-8 sm:p-10 relative overflow-hidden">
            <div className="absolute inset-0 bg-dot-subtle opacity-15 pointer-events-none" />
            <div className="relative flex flex-col md:flex-row md:items-center justify-between gap-6">
              <div className="max-w-xl">
                <div className="inline-flex items-center gap-1.5 text-xs font-medium text-[#5EEAD4] mb-2">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Ready for live judge walkthrough
                </div>
                <h3 className="text-2xl font-semibold tracking-tight">
                  Run the official ₹10,00,000 Tech &amp; Gaming campaign now
                </h3>
                <p className="mt-2 text-sm opacity-75 leading-relaxed">
                  Edit constraints in plain language, inspect v1 → v2 diffs live, and verify every rule in real time.
                </p>
              </div>
              <Link
                to="/app/campaigns/new"
                className="inline-flex items-center gap-2 h-11 px-6 rounded-xl bg-canvas text-ink text-sm font-semibold hover:opacity-95 transition-opacity shrink-0 shadow-sm"
              >
                Start Campaign Wizard
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-border py-7">
        <div className="max-w-[1200px] mx-auto px-5 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-ink-muted">
          <div className="flex items-center gap-2">
            <BrandMark className="h-5 w-5" />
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
