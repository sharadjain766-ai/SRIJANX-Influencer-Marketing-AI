import { Fragment, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { motion, AnimatePresence } from "framer-motion";
import {
  CheckCircle2,
  Clock,
  ShieldAlert,
  TrendingUp,
  ChevronDown,
  ChevronUp,
  Send,
  AlertTriangle,
  ArrowRightLeft,
  Info,
  X,
  PlusCircle,
  Lock,
  Sparkles,
  Search,
  Wallet,
  Eye,
  Users,
  Gauge,
  History,
  UserMinus,
  BarChart3,
} from "lucide-react";
import {
  ResponsiveContainer,
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  ZAxis,
  Tooltip,
  CartesianGrid,
  Cell,
  BarChart,
  Bar,
  PieChart,
  Pie,
  ReferenceLine,
} from "recharts";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/lib/toast";
import type { PlanRecommendation, PlanResponse, PlanSummaryItem } from "@/lib/types";
import {
  bandLabel,
  cn,
  formatCompactNumber,
  formatDateTime,
  formatINR,
} from "@/lib/format";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  CHART_PALETTE,
  CHART_TOOLTIP_STYLE,
  CreatorAvatar,
  EmptyState,
  ErrorState,
  InfoTooltip,
  Input,
  LoadingState,
  Select,
  StatTile,
  Textarea,
} from "@/components/ui";
import { RangeWhisker } from "@/components/RangeWhisker";

const QUICK_EDITS = [
  "Exclude flagged creators",
  "Switch to conservative, budget 8 lakh",
  "No mega creators",
  "Gaming only",
  "Tech only",
  "Aggressive growth plan",
];

const BAND_COLORS: Record<string, string> = {
  band_5: CHART_PALETTE.violet,
  band_4: CHART_PALETTE.indigo,
  band_3: CHART_PALETTE.blue,
  band_2: CHART_PALETTE.teal,
};

export function PlanWorkspacePage() {
  const { planId } = useParams<{ planId: string }>();
  const navigate = useNavigate();
  const { toast } = useToast();

  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [revisions, setRevisions] = useState<PlanSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [emptyNoPlans, setEmptyNoPlans] = useState(false);

  const [expandedCid, setExpandedCid] = useState<string | null>(null);
  const [barMetric, setBarMetric] = useState<"cost" | "views" | "cpm">("cost");
  const [recQuery, setRecQuery] = useState("");
  const [recFilter, setRecFilter] = useState<"all" | "clean" | "flagged">("all");
  const [recSort, setRecSort] = useState<"cost" | "views" | "fit" | "trust">("cost");
  const [editText, setEditText] = useState("");
  const [editing, setEditing] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  const [approveOpen, setApproveOpen] = useState(false);
  const [approverName, setApproverName] = useState("");
  const [approverNote, setApproverNote] = useState("");
  const [confirmNoPay, setConfirmNoPay] = useState(false);
  const [approving, setApproving] = useState(false);
  const [approveError, setApproveError] = useState<string | null>(null);

  const loadPlan = async (targetParam?: string) => {
    setLoading(true);
    setError(null);
    setEmptyNoPlans(false);
    try {
      let resolvedId: number | null = null;
      if (!targetParam || targetParam === "latest") {
        const camps = await api.listCampaigns();
        const withPlan = camps.find((c) => c.latest_plan_id !== null);
        if (!withPlan || !withPlan.latest_plan_id) {
          setEmptyNoPlans(true);
          setPlan(null);
          setRevisions([]);
          setLoading(false);
          return;
        }
        resolvedId = withPlan.latest_plan_id;
      } else {
        resolvedId = Number(targetParam);
        if (!Number.isFinite(resolvedId)) {
          throw new Error(`Invalid plan ID: ${targetParam}`);
        }
      }
      const p = await api.getPlan(resolvedId);
      const revList = await api.listCampaignPlans(p.campaign_id);
      setPlan(p);
      setRevisions(revList);
      setExpandedCid(p.plan.recommendations[0]?.channel_id ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load plan.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadPlan(planId);
  }, [planId]);

  useEffect(() => {
    if (!approveOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setApproveOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [approveOpen]);

  const filteredRecommendations = useMemo(() => {
    if (!plan) return [];
    const q = recQuery.trim().toLowerCase();
    const list = plan.plan.recommendations.filter((r) => {
      if (recFilter === "flagged" && !r.anomaly_flagged) return false;
      if (recFilter === "clean" && r.anomaly_flagged) return false;
      if (q && !r.name_cc.toLowerCase().includes(q) && !r.category_cc.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
    return [...list].sort((a, b) => {
      if (recSort === "views") return b.expected_views_per_post_p50 - a.expected_views_per_post_p50;
      if (recSort === "fit") return b.fit_score - a.fit_score;
      if (recSort === "trust") return b.trust_score - a.trust_score;
      return b.total_cost_inr - a.total_cost_inr;
    });
  }, [plan, recQuery, recFilter, recSort]);

  const domainMaxViews = useMemo(() => {
    if (!plan) return 1;
    return Math.max(
      ...plan.plan.recommendations.map((r) =>
        Math.max(r.expected_views_per_post_p90, r.usual_views_per_post)
      ),
      1
    );
  }, [plan]);

  const bandDonutData = useMemo(() => {
    if (!plan) return [];
    const totals: Record<string, { spend: number; count: number }> = {};
    for (const r of plan.plan.recommendations) {
      if (!totals[r.price_band]) totals[r.price_band] = { spend: 0, count: 0 };
      totals[r.price_band].spend += r.total_cost_inr;
      totals[r.price_band].count += 1;
    }
    return ["band_5", "band_4", "band_3", "band_2"]
      .filter((b) => totals[b])
      .map((b) => ({
        band: b,
        name: bandLabel(b).split(" ")[0],
        value: totals[b].spend,
        count: totals[b].count,
        color: BAND_COLORS[b] ?? CHART_PALETTE.indigo,
        pct: (totals[b].spend / Math.max(1, plan.budget_inr)) * 100,
      }));
  }, [plan]);

  const handleEdit = async (instructionOverride?: string) => {
    if (!plan) return;
    const text = (instructionOverride ?? editText).trim();
    if (text.length < 2) return;
    setEditing(true);
    setEditError(null);
    try {
      const next = await api.editPlan(plan.id, { instruction: text });
      setEditText("");
      toast({
        tone: "success",
        title: `Revision v${next.revision} generated`,
        description: `${next.creator_count} creators · ${formatINR(next.total_spend_inr, true)} spend · Pending approval.`,
      });
      navigate(`/app/plans/${next.id}`);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
          ? err.message
          : "Edit failed.";
      setEditError(msg);
      toast({ tone: "error", title: "Could not apply edit", description: msg });
    } finally {
      setEditing(false);
    }
  };

  const handleExcludeCreator = async (creator: PlanRecommendation) => {
    if (!plan) return;
    setEditing(true);
    setEditError(null);
    try {
      const existing = plan.plan.constraints_used.exclude_creator_ids ?? [];
      const nextExcludes = Array.from(new Set([...existing, creator.channel_id]));
      const next = await api.editPlan(plan.id, {
        instruction: `Exclude ${creator.name_cc}`,
        exclude_creator_ids: nextExcludes,
      });
      toast({
        tone: "info",
        title: `Excluded ${creator.name_cc}`,
        description: `Created revision v${next.revision} without ${creator.name_cc}.`,
      });
      navigate(`/app/plans/${next.id}`);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
          ? err.message
          : "Could not exclude creator.";
      setEditError(msg);
      toast({ tone: "error", title: "Exclude failed", description: msg });
    } finally {
      setEditing(false);
    }
  };

  const handleApprove = async () => {
    if (!plan) return;
    setApproving(true);
    setApproveError(null);
    try {
      const updated = await api.approvePlan(plan.id, {
        approved_by: approverName.trim(),
        expected_revision: plan.revision,
        manager_note: approverNote.trim(),
        confirm_no_real_payment: confirmNoPay,
      });
      setPlan(updated);
      const revList = await api.listCampaignPlans(updated.campaign_id);
      setRevisions(revList);
      setApproveOpen(false);
      setApproverNote("");
      setConfirmNoPay(false);
      toast({
        tone: "success",
        title: `Revision v${updated.revision} approved`,
        description: `Signed off by ${updated.approval?.approved_by}. Zero real payments executed.`,
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Approval failed.";
      setApproveError(msg);
      toast({ tone: "error", title: "Approval failed", description: msg });
    } finally {
      setApproving(false);
    }
  };

  if (loading) return <LoadingState label="Loading AI Plan Workspace..." />;
  if (error) return <ErrorState message={error} onRetry={() => loadPlan(planId)} />;

  if (emptyNoPlans || !plan) {
    return (
      <EmptyState
        title="No generated campaign plans yet"
        description="Launch the Campaign Wizard to enter your brief and budget. Spend It Right will score all 624 creators and solve the exact HiGHS MILP plan."
        action={
          <Link to="/app/campaigns/new">
            <Button variant="primary">
              <PlusCircle className="h-4 w-4" />
              Create Campaign &amp; Generate Plan
            </Button>
          </Link>
        }
      />
    );
  }

  const p = plan.plan;
  const s = p.summary;
  const unc = p.portfolio_uncertainty;
  const audit = p.constraint_audit;
  const capINR = audit.limits.max_spend_per_creator_inr;
  const isApproved = plan.status === "approved";

  // Portfolio visual scale relative to naive upper sum
  const portMax = Math.max(unc.naive_quantile_sum_avoided.p90, unc.expected_views_p90, 1);
  const pPct = (v: number) => Math.max(0, Math.min(100, (v / portMax) * 100));

  const scatterData = p.recommendations.map((r) => ({
    name: r.name_cc,
    risk: Number((r.anomaly_score * 100).toFixed(1)),
    views: Math.round(r.expected_views_total_p50),
    cost: r.total_cost_inr,
    flagged: r.anomaly_flagged,
  }));

  const allocData = p.recommendations
    .slice()
    .sort((a, b) =>
      barMetric === "cost"
        ? b.total_cost_inr - a.total_cost_inr
        : barMetric === "views"
        ? b.expected_views_total_p50 - a.expected_views_total_p50
        : a.cpm_inr_p50 - b.cpm_inr_p50
    )
    .slice(0, 10)
    .map((r) => ({
      name: r.name_cc.length > 14 ? `${r.name_cc.slice(0, 13)}…` : r.name_cc,
      value:
        barMetric === "cost"
          ? r.total_cost_inr
          : barMetric === "views"
          ? Math.round(r.expected_views_total_p50)
          : Number(r.cpm_inr_p50.toFixed(1)),
      flagged: r.anomaly_flagged,
    }));

  const uniqueMatchedTopics = Array.from(
    new Set(p.recommendations.flatMap((r) => r.matched_trend_topics))
  );
  const avgFit =
    p.recommendations.reduce((sum, r) => sum + r.fit_score, 0) /
    Math.max(1, p.recommendations.length);
  const avgTrust =
    p.recommendations.reduce((sum, r) => sum + r.trust_score, 0) /
    Math.max(1, p.recommendations.length);

  return (
    <motion.div
      initial={{ opacity: 0.92, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-5"
    >
      {/* Command Header */}
      <div className="flex flex-col xl:flex-row xl:items-end justify-between gap-4 pb-4 border-b border-border/80">
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-2">
            <span className="text-xs font-semibold text-indigo">
              {p.campaign.brand} · {p.campaign.goal}
            </span>
            <Badge tone={isApproved ? "trust" : "amber"}>
              {isApproved ? (
                <>
                  <CheckCircle2 className="h-3 w-3" /> Approved · v{plan.revision}
                </>
              ) : (
                <>
                  <Clock className="h-3 w-3" /> Pending Approval · v{plan.revision}
                </>
              )}
            </Badge>
            <Badge tone="indigo">{s.solver_status}</Badge>
            <Badge tone="violet" className="capitalize">{p.constraints_used.risk_tolerance} risk</Badge>
          </div>
          <h1 className="text-2xl sm:text-[28px] font-bold font-display tracking-tight text-ink truncate">
            {p.campaign.name}
          </h1>
          {plan.edit_instruction && (
            <p className="mt-1 text-xs text-ink-muted">
              Revision instruction: <span className="text-ink font-semibold">"{plan.edit_instruction}"</span>
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <div className="flex items-center gap-1 p-1 rounded-xl border border-border bg-surface shadow-sm">
            {revisions.map((rev) => (
              <button
                key={rev.id}
                onClick={() => navigate(`/app/plans/${rev.id}`)}
                className={cn(
                  "px-2.5 py-1 rounded-lg text-xs font-mono tabular font-semibold transition-all",
                  rev.id === plan.id
                    ? "brand-gradient text-white shadow-sm"
                    : "text-ink-muted hover:text-ink hover:bg-surface-subtle"
                )}
              >
                v{rev.revision}
                {rev.status === "approved" && " ✓"}
              </button>
            ))}
          </div>

          {!isApproved ? (
            <Button variant="trust" size="md" onClick={() => setApproveOpen(true)}>
              <Lock className="h-3.5 w-3.5" />
              Approve Revision v{plan.revision}
            </Button>
          ) : (
            <div className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-trust-soft border border-trust/25 text-xs text-trust font-semibold">
              <CheckCircle2 className="h-4 w-4" />
              Approved by {plan.approval?.approved_by}
            </div>
          )}
        </div>
      </div>

      {/* Gradient KPI Deck */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile
          label="Budget Allocated"
          value={formatINR(s.total_spend_inr, true)}
          hint={`${s.budget_utilization_pct.toFixed(1)}% utilized · ${formatINR(s.remaining_budget_inr, true)} left`}
          icon={<Wallet className="h-4 w-4" />}
          tone="indigo"
        />
        <StatTile
          label="Expected Views (P50)"
          value={formatCompactNumber(unc.expected_views_p50)}
          hint={`80% MC: ${formatCompactNumber(unc.expected_views_p10)} – ${formatCompactNumber(unc.expected_views_p90)}`}
          icon={<Eye className="h-4 w-4" />}
          tone="forecast"
          tooltip="Median total portfolio views estimated via 2,000 correlated log-space Monte Carlo draws."
        />
        <StatTile
          label="Blended CPM (P50)"
          value={`₹${s.portfolio_blended_cpm_inr_p50.toFixed(0)}`}
          hint="Cost per 1,000 expected median views"
          icon={<Gauge className="h-4 w-4" />}
          tone="trust"
          tooltip="Total campaign spend divided by expected portfolio P50 views in thousands. Lower is more cost-efficient."
        />
        <StatTile
          label="Creators & Posts"
          value={`${s.creator_count} / ${s.total_posts}p`}
          hint={`${s.flagged_selected_count} flagged · ${p.agent_disagreements.length} conflicts`}
          icon={<Users className="h-4 w-4" />}
          tone="violet"
        />
      </div>

      {/* Official Constraint Audit Bar + Utilization Meter */}
      <Card className="px-5 py-3.5 bg-gradient-to-r from-trust-soft/55 via-surface to-indigo-soft/40 border-trust/25 space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <span className="inline-flex items-center gap-2 text-xs font-bold text-trust">
            <CheckCircle2 className="h-4 w-4" />
            {audit.all_passed ? "All 6 Official Challenge Checks Verified" : "Constraint Violation Detected"}
          </span>
          <div className="flex flex-wrap gap-1.5 font-mono tabular">
            {[
              { label: `Creators ${audit.actuals.creator_count}≥${audit.limits.min_creators}`, ok: audit.checks.min_creators_met },
              { label: `Mega ${audit.actuals.mega_creator_count}≤${audit.limits.max_mega_creators}`, ok: audit.checks.max_mega_creators_met },
              { label: `Posts≤${audit.limits.max_posts_per_creator}`, ok: audit.checks.max_posts_per_creator_met },
              { label: `Share ${(audit.actuals.max_creator_budget_share * 100).toFixed(0)}%≤35%`, ok: audit.checks.max_budget_share_met },
              { label: "Budget Exact", ok: audit.checks.total_budget_met },
              { label: "Rate Card", ok: audit.checks.official_rate_card_verified },
            ].map((item) => (
              <Badge key={item.label} tone={item.ok ? "trust" : "rose"}>
                {item.ok ? "✓" : "✗"} {item.label}
              </Badge>
            ))}
          </div>
        </div>
        <div className="flex items-center gap-3 text-[11px]">
          <span className="text-ink-muted font-medium shrink-0">Budget Utilization</span>
          <div className="flex-1 h-2 rounded-full bg-surface-subtle overflow-hidden">
            <div
              className="h-full rounded-full bg-gradient-to-r from-forecast via-indigo to-trust transition-all duration-500"
              style={{ width: `${Math.min(100, s.budget_utilization_pct)}%` }}
            />
          </div>
          <span className="font-mono tabular font-bold text-ink shrink-0">
            {formatINR(s.total_spend_inr, true)} / {formatINR(plan.budget_inr, true)} ({s.budget_utilization_pct.toFixed(1)}%)
          </span>
        </div>
      </Card>

      {/* AI Agent Insights Strip (derived live from plan recommendations) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="rounded-2xl border border-forecast/25 bg-gradient-to-br from-forecast-soft/65 to-surface p-3.5 flex items-start gap-3">
          <span className="h-8 w-8 rounded-xl bg-gradient-to-br from-forecast to-indigo text-white flex items-center justify-center shrink-0 shadow-sm">
            <TrendingUp className="h-4 w-4" />
          </span>
          <div className="min-w-0 text-xs">
            <div className="font-bold text-forecast uppercase tracking-wider text-[10px]">Trend Scout Insight</div>
            <div className="text-ink font-semibold mt-0.5 truncate">
              {uniqueMatchedTopics.length > 0
                ? `${uniqueMatchedTopics.length} active topic matches`
                : "General audience mix"}
            </div>
            <div className="text-ink-muted text-[11px] truncate mt-0.5">
              {uniqueMatchedTopics.length > 0
                ? uniqueMatchedTopics.slice(0, 3).join(", ")
                : "Broad Tech & Gaming coverage"}
            </div>
          </div>
        </div>
        <div className="rounded-2xl border border-trust/25 bg-gradient-to-br from-trust-soft/65 to-surface p-3.5 flex items-start gap-3">
          <span className="h-8 w-8 rounded-xl bg-gradient-to-br from-trust to-emerald-500 text-white flex items-center justify-center shrink-0 shadow-sm">
            <BarChart3 className="h-4 w-4" />
          </span>
          <div className="min-w-0 text-xs">
            <div className="font-bold text-trust uppercase tracking-wider text-[10px]">Influencer Intel Insight</div>
            <div className="text-ink font-semibold mt-0.5">
              {s.eligible_pool_size} eligible → {s.creator_count} optimal picks
            </div>
            <div className="text-ink-muted text-[11px] mt-0.5">
              Avg brief fit <strong className="text-ink font-mono">{avgFit.toFixed(0)}/100</strong> · Blended ₹{s.portfolio_blended_cpm_inr_p50.toFixed(0)} CPM
            </div>
          </div>
        </div>
        <div className="rounded-2xl border border-amber/25 bg-gradient-to-br from-amber-soft/65 to-surface p-3.5 flex items-start gap-3">
          <span className="h-8 w-8 rounded-xl bg-gradient-to-br from-amber to-orange-500 text-white flex items-center justify-center shrink-0 shadow-sm">
            <ShieldAlert className="h-4 w-4" />
          </span>
          <div className="min-w-0 text-xs">
            <div className="font-bold text-amber uppercase tracking-wider text-[10px]">Campaign Auditor Insight</div>
            <div className="text-ink font-semibold mt-0.5">
              Avg trust {avgTrust.toFixed(0)}/100 · {s.flagged_selected_count} flagged kept
            </div>
            <div className="text-ink-muted text-[11px] mt-0.5">
              {p.agent_disagreements.length} disagreement{p.agent_disagreements.length === 1 ? "" : "s"} transparently surfaced
            </div>
          </div>
        </div>
      </div>

      {/* Revision Diff Banner */}
      <AnimatePresence>
        {plan.diff_from_previous && (
          <motion.div
            initial={{ opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
          >
            <Card className="border-indigo/30 bg-gradient-to-r from-indigo-soft/50 via-surface to-violet-soft/40 overflow-hidden">
              <div className="px-5 py-3 border-b border-indigo/15 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs font-bold text-ink">
                  <ArrowRightLeft className="h-4 w-4 text-indigo" />
                  <span>Revision Diff vs. Previous Plan</span>
                  {plan.parent_plan_id && (
                    <button
                      type="button"
                      onClick={() => navigate(`/app/plans/${plan.parent_plan_id}`)}
                      className="ml-1 text-[11px] font-semibold text-indigo hover:underline"
                    >
                      Open previous →
                    </button>
                  )}
                </div>
                <div className="flex items-center gap-2 font-mono tabular">
                  <Badge tone={plan.diff_from_previous.spend_delta_inr <= 0 ? "trust" : "neutral"}>
                    Spend {plan.diff_from_previous.spend_delta_inr >= 0 ? "+" : ""}
                    {formatINR(plan.diff_from_previous.spend_delta_inr, true)}
                  </Badge>
                  <Badge tone={plan.diff_from_previous.expected_views_p50_delta >= 0 ? "trust" : "amber"}>
                    P50 {plan.diff_from_previous.expected_views_p50_delta >= 0 ? "+" : ""}
                    {formatCompactNumber(plan.diff_from_previous.expected_views_p50_delta)}
                  </Badge>
                  {plan.diff_from_previous.risk_profile_changed && (
                    <Badge tone="amber">Risk profile changed</Badge>
                  )}
                </div>
              </div>
              <div className="px-5 py-3 grid grid-cols-1 md:grid-cols-3 gap-4 text-[11.5px]">
                <div>
                  <div className="font-bold text-trust mb-1">
                    Added ({plan.diff_from_previous.added_creators.length})
                  </div>
                  {plan.diff_from_previous.added_creators.length === 0 ? (
                    <span className="text-ink-muted">None</span>
                  ) : (
                    <ul className="space-y-0.5 font-mono tabular">
                      {plan.diff_from_previous.added_creators.map((c) => (
                        <li key={c.channel_id} className="text-ink truncate">
                          + {c.name_cc} ({c.post_count}p · {formatINR(c.cost_inr, true)})
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <div className="font-bold text-rose mb-1">
                    Removed ({plan.diff_from_previous.removed_creators.length})
                  </div>
                  {plan.diff_from_previous.removed_creators.length === 0 ? (
                    <span className="text-ink-muted">None</span>
                  ) : (
                    <ul className="space-y-0.5 font-mono tabular">
                      {plan.diff_from_previous.removed_creators.map((c) => (
                        <li key={c.channel_id} className="text-ink-muted truncate">
                          − {c.name_cc} ({c.post_count}p · {formatINR(c.cost_inr, true)})
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <div className="font-bold text-indigo mb-1">
                    Post Adjustments ({plan.diff_from_previous.post_count_changes.length})
                  </div>
                  {plan.diff_from_previous.post_count_changes.length === 0 ? (
                    <span className="text-ink-muted">None</span>
                  ) : (
                    <ul className="space-y-0.5 font-mono tabular">
                      {plan.diff_from_previous.post_count_changes.map((c) => (
                        <li key={c.channel_id} className="text-ink truncate">
                          ~ {c.name_cc}: {c.old_posts}→{c.new_posts}p
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Split Workspace */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* Left: Charts + Recommendations + Conflicts */}
        <div className="xl:col-span-8 space-y-5 min-w-0">
          {/* Row 1: Budget Allocation Donut + Portfolio Prediction Interval */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
            <Card className="md:col-span-6">
              <CardHeader className="pb-1">
                <div>
                  <CardTitle>Budget Allocation by Tier</CardTitle>
                  <CardDescription>Share of {formatINR(plan.budget_inr, true)} across official rate bands</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-center pt-2">
                <div className="sm:col-span-6 h-44 relative">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={bandDonutData}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={44}
                        outerRadius={66}
                        paddingAngle={3}
                        stroke="none"
                      >
                        {bandDonutData.map((d) => (
                          <Cell key={d.band} fill={d.color} />
                        ))}
                      </Pie>
                      <Tooltip
                        formatter={(val: number) => [formatINR(val), "Spend"]}
                        contentStyle={CHART_TOOLTIP_STYLE}
                      />
                    </PieChart>
                  </ResponsiveContainer>
                  <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                    <span className="text-[10px] font-semibold uppercase text-ink-subtle">Bands</span>
                    <span className="text-lg font-bold font-mono text-ink">{bandDonutData.length}</span>
                  </div>
                </div>
                <div className="sm:col-span-6 space-y-2 text-xs">
                  {bandDonutData.map((d) => (
                    <div key={d.band} className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-2 min-w-0">
                        <span className="h-2.5 w-2.5 rounded-sm shrink-0" style={{ backgroundColor: d.color }} />
                        <span className="font-medium text-ink truncate">
                          {d.name} ({d.count})
                        </span>
                      </span>
                      <span className="font-mono tabular text-[11px] font-semibold text-ink shrink-0">
                        {formatINR(d.value, true)}
                      </span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card className="md:col-span-6 flex flex-col justify-between">
              <CardHeader className="pb-1">
                <div>
                  <CardTitle>
                    Portfolio Prediction Interval
                    <InfoTooltip text="Shows the realistic 80% range (P10 to P90) across all selected creators using correlated Monte Carlo draws, avoiding naive quantile summation." />
                  </CardTitle>
                  <CardDescription>Correlated 80% MC range vs. naive sum</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-4 pt-2">
                <div className="p-3.5 rounded-xl border border-indigo/20 bg-gradient-to-br from-forecast-soft/55 via-surface to-violet-soft/40 space-y-2.5">
                  <div className="relative h-8 flex items-center">
                    <div className="w-full h-2 rounded-full bg-surface-subtle" />
                    {/* Naive sum ghost bar */}
                    <div
                      className="absolute h-2 rounded-full border border-dashed border-ink-subtle/70"
                      style={{
                        left: `${pPct(unc.naive_quantile_sum_avoided.p10)}%`,
                        width: `${Math.max(2, pPct(unc.naive_quantile_sum_avoided.p90) - pPct(unc.naive_quantile_sum_avoided.p10))}%`,
                      }}
                      title="Naive P10–P90 sum (avoided)"
                    />
                    {/* Correlated MC band */}
                    <div
                      className="absolute h-4 rounded-full bg-gradient-to-r from-forecast/30 via-indigo/35 to-violet/30 border border-indigo/50"
                      style={{
                        left: `${pPct(unc.expected_views_p10)}%`,
                        width: `${Math.max(4, pPct(unc.expected_views_p90) - pPct(unc.expected_views_p10))}%`,
                      }}
                    />
                    {/* Sum of individual P50s tick */}
                    <div
                      className="absolute h-6 w-[2px] bg-ink/60"
                      style={{ left: `${pPct(unc.sum_of_individual_p50)}%` }}
                      title={`Sum of individual P50s: ${formatCompactNumber(unc.sum_of_individual_p50)}`}
                    />
                    {/* Portfolio P50 dot */}
                    <div
                      className="absolute h-4 w-4 -translate-x-1/2 rounded-full brand-gradient ring-2 ring-surface shadow-md"
                      style={{ left: `${pPct(unc.expected_views_p50)}%` }}
                    />
                  </div>
                  <div className="flex justify-between text-[11px] font-mono tabular">
                    <span className="text-ink-muted">P10: <strong className="text-ink">{formatCompactNumber(unc.expected_views_p10)}</strong></span>
                    <span className="text-indigo font-bold">P50: {formatCompactNumber(unc.expected_views_p50)}</span>
                    <span className="text-ink-muted">P90: <strong className="text-ink">{formatCompactNumber(unc.expected_views_p90)}</strong></span>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2.5 text-[11px] font-mono tabular">
                  <div className="px-3 py-2 rounded-lg bg-canvas border border-border">
                    <div className="font-sans text-ink-subtle">Sum of Ind. P50s</div>
                    <div className="font-bold text-ink mt-0.5">{formatCompactNumber(unc.sum_of_individual_p50)}</div>
                  </div>
                  <div className="px-3 py-2 rounded-lg bg-canvas border border-border">
                    <div className="font-sans text-ink-subtle">Naive Sum Avoided</div>
                    <div className="font-semibold text-ink-muted line-through mt-0.5">
                      {formatCompactNumber(unc.naive_quantile_sum_avoided.p10)}–{formatCompactNumber(unc.naive_quantile_sum_avoided.p90)}
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Row 2: Influencer Comparison Bar + Risk vs Views Scatter */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Card>
              <CardHeader className="pb-1">
                <div>
                  <CardTitle>Influencer Comparison</CardTitle>
                  <CardDescription>
                    {barMetric === "cost" ? (
                      <>Hard 35% cap: <span className="font-mono font-semibold text-rose">{formatINR(capINR)}</span></>
                    ) : barMetric === "views" ? (
                      "Expected total P50 views across allocated posts"
                    ) : (
                      "Lowest cost per 1,000 P50 views (lower is better)"
                    )}
                  </CardDescription>
                </div>
                <div className="flex rounded-lg border border-border bg-canvas p-0.5 text-[10.5px] font-semibold shrink-0">
                  <button
                    type="button"
                    onClick={() => setBarMetric("cost")}
                    className={cn(
                      "px-2 py-1 rounded-md transition-all",
                      barMetric === "cost" ? "brand-gradient text-white shadow-sm" : "text-ink-muted hover:text-ink"
                    )}
                  >
                    Spend
                  </button>
                  <button
                    type="button"
                    onClick={() => setBarMetric("views")}
                    className={cn(
                      "px-2 py-1 rounded-md transition-all",
                      barMetric === "views" ? "brand-gradient text-white shadow-sm" : "text-ink-muted hover:text-ink"
                    )}
                  >
                    Views
                  </button>
                  <button
                    type="button"
                    onClick={() => setBarMetric("cpm")}
                    className={cn(
                      "px-2 py-1 rounded-md transition-all",
                      barMetric === "cpm" ? "brand-gradient text-white shadow-sm" : "text-ink-muted hover:text-ink"
                    )}
                  >
                    CPM
                  </button>
                </div>
              </CardHeader>
              <CardContent>
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={allocData} layout="vertical" margin={{ top: 4, right: 14, left: 2, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" horizontal={false} />
                      <XAxis
                        type="number"
                        domain={
                          barMetric === "cost"
                            ? [0, Math.max(capINR, ...allocData.map((d) => d.value))]
                            : [0, "dataMax"]
                        }
                        tickFormatter={(v) =>
                          barMetric === "cost"
                            ? formatINR(v, true)
                            : barMetric === "views"
                            ? formatCompactNumber(v)
                            : `₹${v}`
                        }
                        tick={{ fill: "rgb(var(--ink-muted))", fontSize: 10 }}
                      />
                      <YAxis type="category" dataKey="name" width={88} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 10 }} />
                      {barMetric === "cost" && (
                        <ReferenceLine x={capINR} stroke={CHART_PALETTE.rose} strokeDasharray="4 3" />
                      )}
                      <Tooltip
                        cursor={{ fill: "rgb(var(--indigo) / 0.06)" }}
                        formatter={(val: number) =>
                          barMetric === "cost"
                            ? [formatINR(val), "Spend"]
                            : barMetric === "views"
                            ? [formatCompactNumber(val), "Total P50 Views"]
                            : [`₹${val.toFixed(1)}`, "CPM (per 1K views)"]
                        }
                        contentStyle={CHART_TOOLTIP_STYLE}
                      />
                      <Bar dataKey="value" radius={[0, 5, 5, 0]} maxBarSize={15}>
                        {allocData.map((d, idx) => (
                          <Cell
                            key={idx}
                            fill={
                              d.flagged
                                ? CHART_PALETTE.amber
                                : barMetric === "cost"
                                ? CHART_PALETTE.indigo
                                : barMetric === "views"
                                ? CHART_PALETTE.teal
                                : CHART_PALETTE.cyan
                            }
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-1">
                <div>
                  <CardTitle>
                    Risk vs. Expected Views
                    <InfoTooltip text="Bubble size reflects spend allocated. Amber bubbles are flagged by Campaign Auditor v2; teal bubbles passed cleanly." />
                  </CardTitle>
                  <CardDescription>Amber = flagged · Teal = clean · Size = spend</CardDescription>
                </div>
              </CardHeader>
              <CardContent>
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <ScatterChart margin={{ top: 10, right: 14, bottom: 6, left: -12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" />
                      <XAxis type="number" dataKey="risk" name="Risk" unit="%" domain={[0, "dataMax + 10"]} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 10.5 }} />
                      <YAxis type="number" dataKey="views" name="Views" tickFormatter={(v) => formatCompactNumber(v)} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 10.5 }} />
                      <ZAxis type="number" dataKey="cost" range={[70, 380]} name="Spend" />
                      <Tooltip
                        formatter={(val: number, name: string) =>
                          name === "Views" ? formatCompactNumber(val) : name === "Spend" ? formatINR(val) : `${val}%`
                        }
                        labelFormatter={(_l, payload) => payload?.[0]?.payload?.name ?? ""}
                        contentStyle={CHART_TOOLTIP_STYLE}
                      />
                      <Scatter data={scatterData}>
                        {scatterData.map((d, idx) => (
                          <Cell key={idx} fill={d.flagged ? CHART_PALETTE.amber : CHART_PALETTE.teal} fillOpacity={0.85} />
                        ))}
                      </Scatter>
                    </ScatterChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Recommendations Ledger */}
          <Card className="overflow-hidden">
            <CardHeader className="border-b border-border/70 flex-col sm:flex-row sm:items-center gap-3">
              <div>
                <CardTitle>
                  Recommended Creators ({filteredRecommendations.length}
                  {filteredRecommendations.length !== p.recommendations.length ? ` of ${p.recommendations.length}` : ""})
                </CardTitle>
                <CardDescription>
                  Click any row for AI rationale, utility breakdown, sample 2019 titles, and risk flags.
                </CardDescription>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0 w-full sm:w-auto">
                <div className="relative flex-1 sm:flex-none sm:w-44">
                  <Search className="h-3.5 w-3.5 text-ink-subtle absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <Input
                    value={recQuery}
                    onChange={(e) => setRecQuery(e.target.value)}
                    placeholder="Filter creator..."
                    className="h-8 pl-8 text-xs"
                  />
                </div>
                <Select
                  value={recFilter}
                  onChange={(e) => setRecFilter(e.target.value as "all" | "clean" | "flagged")}
                  className="h-8 text-xs px-2.5"
                >
                  <option value="all">All Status</option>
                  <option value="clean">Clean Only</option>
                  <option value="flagged">Flagged Only</option>
                </Select>
                <Select
                  value={recSort}
                  onChange={(e) => setRecSort(e.target.value as "cost" | "views" | "fit" | "trust")}
                  className="h-8 text-xs px-2.5"
                >
                  <option value="cost">Sort: Spend</option>
                  <option value="views">Sort: P50 Views</option>
                  <option value="fit">Sort: Fit Score</option>
                  <option value="trust">Sort: Trust</option>
                </Select>
              </div>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-border bg-surface-subtle/50 text-[10px] uppercase tracking-[0.06em] text-ink-muted">
                    <th className="py-2.5 pl-4 pr-2 font-bold">Creator</th>
                    <th className="py-2.5 px-1.5 font-bold text-center">Posts</th>
                    <th className="py-2.5 px-2 font-bold text-right">Spend</th>
                    <th className="py-2.5 px-2 font-bold">Forecast / Post</th>
                    <th className="py-2.5 px-2 font-bold text-right">Fit</th>
                    <th className="py-2.5 pl-2 pr-4 font-bold text-right">Trust</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/80">
                  {filteredRecommendations.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-xs text-ink-muted">
                        No creators in this revision match your filter.{" "}
                        <button
                          type="button"
                          onClick={() => {
                            setRecQuery("");
                            setRecFilter("all");
                          }}
                          className="text-indigo font-semibold hover:underline"
                        >
                          Reset filters
                        </button>
                      </td>
                    </tr>
                  ) : (
                    filteredRecommendations.map((r: PlanRecommendation) => {
                      const isOpen = expandedCid === r.channel_id;
                      return (
                        <Fragment key={r.channel_id}>
                          <tr
                            onClick={() => setExpandedCid(isOpen ? null : r.channel_id)}
                            className={cn(
                              "cursor-pointer transition-colors",
                              isOpen ? "bg-indigo-soft/40" : "hover:bg-surface-subtle/45"
                            )}
                          >
                            <td className="py-2.5 pl-4 pr-2">
                              <div className="flex items-center gap-2">
                                <CreatorAvatar
                                  name={r.name_cc}
                                  flagged={r.anomaly_flagged}
                                  className="h-7 w-7 text-[10px] rounded-lg"
                                />
                                <div className="min-w-0">
                                  <div className="flex items-center gap-1">
                                    <span className="font-semibold text-ink truncate max-w-[112px]">
                                      {r.name_cc}
                                    </span>
                                    {isOpen ? (
                                      <ChevronUp className="h-3 w-3 text-indigo shrink-0" />
                                    ) : (
                                      <ChevronDown className="h-3 w-3 text-ink-subtle shrink-0" />
                                    )}
                                  </div>
                                  <div className="text-[10px] text-ink-muted flex items-center gap-1">
                                    <span>{bandLabel(r.price_band).split(" ")[0]}</span>
                                    <span>·</span>
                                    <span className="truncate">
                                      {r.category_cc === "Science & Technology" ? "Tech" : "Gaming"}
                                    </span>
                                  </div>
                                </div>
                              </div>
                            </td>

                            <td className="py-2.5 px-1.5 text-center whitespace-nowrap">
                              <span
                                className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md bg-indigo-soft/75 text-indigo font-mono tabular text-[10.5px] font-bold"
                                title={`${r.post_count} of ${audit.limits.max_posts_per_creator} max posts`}
                              >
                                {r.post_count}p
                              </span>
                            </td>

                            <td className="py-2.5 px-2 text-right font-mono tabular whitespace-nowrap">
                              <div className="font-bold text-ink text-[11.5px]">{formatINR(r.total_cost_inr, true)}</div>
                              <div className="text-[10px] text-ink-muted">{r.budget_share_pct.toFixed(1)}%</div>
                            </td>

                            <td className="py-2.5 px-2 w-[150px] min-w-[132px]">
                              <RangeWhisker
                                p10={r.expected_views_per_post_p10}
                                p50={r.expected_views_per_post_p50}
                                p90={r.expected_views_per_post_p90}
                                usual={r.usual_views_per_post}
                                domainMax={domainMaxViews}
                                compact
                              />
                            </td>

                            <td className="py-2.5 px-2 whitespace-nowrap text-right">
                              <span
                                className={cn(
                                  "inline-flex items-center justify-center px-1.5 py-0.5 rounded-md font-mono tabular text-[10.5px] font-bold border min-w-[34px]",
                                  r.fit_tier === "strong"
                                    ? "bg-trust-soft text-trust border-trust/25"
                                    : "bg-forecast-soft text-forecast border-forecast/25"
                                )}
                              >
                                {Math.round(r.fit_score)}
                              </span>
                            </td>

                            <td className="py-2.5 pl-2 pr-4 whitespace-nowrap text-right">
                              <span
                                className={cn(
                                  "inline-flex items-center justify-center px-1.5 py-0.5 rounded-md font-mono tabular text-[10.5px] font-bold border min-w-[34px]",
                                  r.anomaly_flagged
                                    ? "bg-amber-soft text-amber border-amber/30"
                                    : "bg-trust-soft text-trust border-trust/25"
                                )}
                                title={r.anomaly_flagged ? "Flagged by Campaign Auditor v2" : "Passed Campaign Auditor cleanly"}
                              >
                                {Math.round(r.trust_score)}
                              </span>
                            </td>
                          </tr>

                          {isOpen && (
                            <tr className="bg-canvas/80">
                              <td colSpan={6} className="px-5 py-4 border-t border-indigo/15">
                                <motion.div
                                  initial={{ opacity: 0, y: -4 }}
                                  animate={{ opacity: 1, y: 0 }}
                                  transition={{ duration: 0.16 }}
                                  className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs"
                                >
                                  <div>
                                    <div className="text-[10px] font-bold uppercase tracking-wider text-indigo mb-1.5">
                                      Why AI Selected This Creator
                                    </div>
                                    <ul className="space-y-1 text-ink leading-snug">
                                      {r.selection_reasons.map((rs, idx) => (
                                        <li key={idx} className="flex gap-1.5">
                                          <span className="text-trust font-bold">•</span>
                                          <span>{rs}</span>
                                        </li>
                                      ))}
                                    </ul>
                                  </div>
                                  <div>
                                    <div className="text-[10px] font-bold uppercase tracking-wider text-indigo mb-1.5">
                                      Optimizer Utility Breakdown
                                    </div>
                                    <div className="rounded-xl border border-border bg-surface p-3 space-y-1 font-mono tabular text-[11px]">
                                      <div className="flex justify-between"><span className="text-ink-muted">Risk-adj views</span><span className="text-ink font-semibold">{formatCompactNumber(r.utility_breakdown.base_risk_adj_views)}</span></div>
                                      <div className="flex justify-between"><span className="text-ink-muted">Fit mult</span><span className="text-ink font-semibold">{r.utility_breakdown.fit_multiplier.toFixed(2)}×</span></div>
                                      <div className="flex justify-between"><span className="text-ink-muted">Trend mult</span><span className="text-ink font-semibold">{r.utility_breakdown.trend_multiplier.toFixed(2)}×</span></div>
                                      <div className="flex justify-between"><span className="text-ink-muted">Trust mult</span><span className="text-ink font-semibold">{r.utility_breakdown.trust_multiplier.toFixed(2)}×</span></div>
                                      <div className="flex justify-between pt-1.5 border-t border-border"><span className="text-ink-muted">Blended CPM</span><span className="font-bold text-trust">₹{r.cpm_inr_p50.toFixed(2)}</span></div>
                                    </div>
                                    {r.anomaly_flags.length > 0 && (
                                      <div className="mt-2 p-2.5 rounded-xl bg-amber-soft/75 border border-amber/25 text-amber text-[10.5px] leading-snug font-medium">
                                        {r.anomaly_flags.join(" · ")}
                                      </div>
                                    )}
                                  </div>
                                  <div>
                                    <div className="text-[10px] font-bold uppercase tracking-wider text-indigo mb-1.5">
                                      Sample Public Titles (2019)
                                    </div>
                                    <ul className="space-y-1.5 text-ink-muted text-[11px] leading-snug">
                                      {r.recent_sample_titles.map((t, idx) => (
                                        <li key={idx} className="break-words line-clamp-2">"{t}"</li>
                                      ))}
                                    </ul>
                                    {r.matched_trend_topics.length > 0 && (
                                      <div className="mt-2.5 flex flex-wrap gap-1">
                                        {r.matched_trend_topics.map((tp) => (
                                          <Badge key={tp} tone="indigo">
                                            <TrendingUp className="h-2.5 w-2.5" /> {tp}
                                          </Badge>
                                        ))}
                                      </div>
                                    )}
                                    <div className="mt-3 pt-2.5 border-t border-border/70">
                                      <Button
                                        variant="danger"
                                        size="sm"
                                        loading={editing}
                                        onClick={(e) => {
                                          e.stopPropagation();
                                          void handleExcludeCreator(r);
                                        }}
                                      >
                                        <UserMinus className="h-3.5 w-3.5" />
                                        Exclude in next revision
                                      </Button>
                                    </div>
                                  </div>
                                </motion.div>
                              </td>
                            </tr>
                          )}
                        </Fragment>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Conflicts & Rejections */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Card>
              <CardHeader className="border-b border-border/70">
                <div>
                  <CardTitle>Agent Disagreements ({p.agent_disagreements.length})</CardTitle>
                  <CardDescription>Audited conflicts between ML specialists</CardDescription>
                </div>
                <AlertTriangle className="h-4 w-4 text-amber shrink-0" />
              </CardHeader>
              <CardContent className="pt-3.5 space-y-2.5">
                {p.agent_disagreements.length === 0 ? (
                  <p className="text-xs text-trust font-semibold">No active conflicts in this revision.</p>
                ) : (
                  p.agent_disagreements.map((c, idx) => (
                    <div key={`${c.channel_id}-${idx}`} className="p-3 rounded-xl border border-amber/25 bg-amber-soft/45 text-xs space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <CreatorAvatar name={c.creator_name} flagged className="h-6 w-6 text-[9.5px] rounded-md" />
                          <span className="font-semibold text-ink truncate">{c.creator_name}</span>
                        </div>
                        <Badge tone="amber">{c.conflict_type.replace(/_/g, " ")}</Badge>
                      </div>
                      <p className="text-ink-muted leading-snug text-[11.5px]">{c.summary}</p>
                      <p className="text-ink font-semibold leading-snug text-[11.5px]">→ {c.resolution}</p>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b border-border/70">
                <div>
                  <CardTitle>Top Rejected Alternatives</CardTitle>
                  <CardDescription>Strong candidates left out by MILP</CardDescription>
                </div>
              </CardHeader>
              <CardContent className="pt-3.5 space-y-2">
                {p.rejected_alternatives.slice(0, 5).map((rej) => (
                  <div key={rej.channel_id} className="p-3 rounded-xl border border-border bg-canvas/65 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-ink truncate">{rej.name_cc}</span>
                      <span className="font-mono tabular text-[11px] font-semibold text-ink-muted shrink-0">
                        {formatINR(rej.price_per_post_inr, true)}/p
                      </span>
                    </div>
                    <p className="mt-0.5 text-[11px] text-ink-muted leading-snug">{rej.rejection_reason}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>

        {/* Right Sticky Copilot Column */}
        <div className="xl:col-span-4 space-y-4 xl:sticky xl:top-[80px]">
          <Card className="overflow-hidden border-indigo/30 shadow-card-hover">
            <div className="h-1 w-full bg-gradient-to-r from-forecast via-indigo to-teal-400" />
            <CardHeader className="pb-2">
              <div>
                <div className="flex items-center gap-1.5">
                  <span className="h-6 w-6 rounded-lg brand-gradient text-white flex items-center justify-center shadow-sm">
                    <Sparkles className="h-3.5 w-3.5" />
                  </span>
                  <CardTitle>AI Plan Copilot (v{plan.revision} → v{plan.revision + 1})</CardTitle>
                </div>
                <CardDescription className="mt-1">
                  Plain-language edit parser → re-solves HiGHS MILP → creates new pending revision. Zero invented numbers.
                </CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex flex-wrap gap-1.5">
                {QUICK_EDITS.map((q) => (
                  <button
                    key={q}
                    disabled={editing}
                    onClick={() => void handleEdit(q)}
                    className="px-2.5 py-1 rounded-lg border border-indigo/15 bg-indigo-soft/55 text-[11px] font-medium text-indigo hover:bg-indigo hover:text-white transition-colors"
                  >
                    {q}
                  </button>
                ))}
              </div>

              <Textarea
                rows={3}
                placeholder='e.g. "Exclude flagged creators, switch to conservative, budget 7.5 lakh"'
                value={editText}
                onChange={(e) => setEditText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
                    void handleEdit();
                  }
                }}
              />

              {editError && (
                <div className="p-2.5 rounded-xl bg-rose-soft border border-rose/25 text-rose text-xs leading-snug font-medium">
                  {editError}
                </div>
              )}

              <Button
                variant="primary"
                className="w-full"
                loading={editing}
                disabled={editText.trim().length < 2}
                onClick={() => void handleEdit()}
              >
                <Send className="h-3.5 w-3.5" />
                Regenerate Plan Revision
              </Button>
              <div className="text-[10px] text-ink-subtle text-center font-mono">
                Press Ctrl/⌘ + Enter to submit
              </div>

              {p.edit_interpretation && (
                <div className="p-3 rounded-xl bg-surface-subtle border border-border text-[11px] space-y-1">
                  <div className="font-bold text-ink">Last edit interpreted as:</div>
                  {p.edit_interpretation.interpretation_notes.map((n, i) => (
                    <div key={i} className="text-ink-muted">• {n}</div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center gap-2">
                <History className="h-4 w-4 text-indigo" />
                <CardTitle>Revision History ({revisions.length})</CardTitle>
              </div>
              <CardDescription>Click any revision to inspect or compare.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 max-h-60 overflow-y-auto pr-2">
              {revisions
                .slice()
                .reverse()
                .map((rev) => {
                  const active = rev.id === plan.id;
                  const revApproved = rev.status === "approved";
                  return (
                    <button
                      key={rev.id}
                      type="button"
                      onClick={() => navigate(`/app/plans/${rev.id}`)}
                      className={cn(
                        "w-full text-left p-2.5 rounded-xl border text-[11.5px] transition-all",
                        active
                          ? "border-indigo/40 bg-indigo-soft/55 shadow-sm"
                          : "border-border bg-canvas/65 hover:border-indigo/25"
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono tabular font-bold text-indigo">v{rev.revision}</span>
                        <Badge tone={revApproved ? "trust" : "amber"}>
                          {revApproved ? "Approved" : "Pending"}
                        </Badge>
                      </div>
                      <div className="mt-1 flex items-center justify-between font-mono tabular text-[10.5px] text-ink-muted">
                        <span>{formatINR(rev.total_spend_inr, true)} · {rev.creator_count}c</span>
                        <span>P50 {formatCompactNumber(rev.expected_views_p50)}</span>
                      </div>
                      {rev.edit_instruction && (
                        <div className="mt-1 text-[10.5px] text-ink-subtle italic truncate">
                          "{rev.edit_instruction}"
                        </div>
                      )}
                    </button>
                  );
                })}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center gap-2">
                <Info className="h-4 w-4 text-forecast" />
                <CardTitle>Uncertainty Disclosures</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="space-y-2 text-[11.5px] text-ink-muted">
              <div className="flex justify-between font-mono tabular">
                <span>Sum of individual P50s</span>
                <strong className="text-ink">{formatCompactNumber(unc.sum_of_individual_p50)}</strong>
              </div>
              <div className="flex justify-between font-mono tabular">
                <span>Naive P10–P90 sum (avoided)</span>
                <span className="line-through">
                  {formatCompactNumber(unc.naive_quantile_sum_avoided.p10)}–{formatCompactNumber(unc.naive_quantile_sum_avoided.p90)}
                </span>
              </div>
              <p className="text-[10.5px] text-ink-subtle pt-1 leading-relaxed">
                {unc.n_draws.toLocaleString()} log-space MC draws with assumed ρ_within={unc.rho_within_creator}, ρ_cross={unc.rho_cross_creator} (modeling assumptions, not empirically calibrated).
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-violet" />
                <CardTitle>Trade-offs &amp; Flip Conditions</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="space-y-1.5 text-[11.5px] text-ink-muted">
              {p.trade_offs_and_flip_conditions.map((f, i) => (
                <div key={i} className="leading-snug">• {f}</div>
              ))}
              {plan.approval && (
                <div className="mt-3 p-3 rounded-xl bg-trust-soft border border-trust/25 text-trust text-[11px] leading-snug">
                  Approved rev v{plan.approval.approved_revision} by <strong>{plan.approval.approved_by}</strong> on{" "}
                  {formatDateTime(plan.approval.approved_at)}. Zero payment executed.
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Approval Modal */}
      <AnimatePresence>
        {approveOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-ink/45 backdrop-blur-[2px]"
              onClick={() => setApproveOpen(false)}
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.96, y: 8 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.96, y: 8 }}
              className="relative w-full max-w-md rounded-2xl border border-indigo/25 bg-surface p-6 shadow-elevated space-y-4 overflow-hidden"
            >
              <div className="absolute inset-x-0 top-0 h-1 brand-gradient-teal" />
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold font-display text-ink">
                    Approve Plan Revision v{plan.revision}
                  </h3>
                  <p className="text-xs text-ink-muted mt-0.5">
                    Applies strictly to revision v{plan.revision}. Later edits require new approval.
                  </p>
                </div>
                <button onClick={() => setApproveOpen(false)} className="p-1.5 rounded-lg text-ink-muted hover:bg-surface-subtle">
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="grid grid-cols-3 gap-2 rounded-xl border border-border bg-canvas p-3 text-center font-mono tabular">
                <div>
                  <div className="text-[10px] text-ink-subtle font-sans">Spend</div>
                  <div className="text-xs font-bold text-indigo">{formatINR(s.total_spend_inr, true)}</div>
                </div>
                <div>
                  <div className="text-[10px] text-ink-subtle font-sans">Creators</div>
                  <div className="text-xs font-bold text-ink">{s.creator_count} / {s.total_posts}p</div>
                </div>
                <div>
                  <div className="text-[10px] text-ink-subtle font-sans">P50 Views</div>
                  <div className="text-xs font-bold text-trust">{formatCompactNumber(unc.expected_views_p50)}</div>
                </div>
              </div>

              <div className="space-y-3">
                <div>
                  <label className="block text-xs font-semibold text-ink mb-1">Manager Name *</label>
                  <Input placeholder="e.g. Sharad Jain" value={approverName} onChange={(e) => setApproverName(e.target.value)} />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-ink mb-1">Audit Note (optional)</label>
                  <Textarea rows={2} placeholder="Sign-off note..." value={approverNote} onChange={(e) => setApproverNote(e.target.value)} />
                </div>
                <label className="flex items-start gap-2.5 p-3 rounded-xl bg-amber-soft/75 border border-amber/25 text-xs text-amber cursor-pointer">
                  <input type="checkbox" checked={confirmNoPay} onChange={(e) => setConfirmNoPay(e.target.checked)} className="mt-0.5 rounded accent-[#D97706]" />
                  <span>
                    I confirm this approves revision <strong>v{plan.revision}</strong> for planning only and executes <strong>zero real payments</strong>.
                  </span>
                </label>
              </div>

              {approveError && (
                <div className="p-2.5 rounded-xl bg-rose-soft border border-rose/25 text-rose text-xs font-medium">{approveError}</div>
              )}

              <div className="flex justify-end gap-2 pt-1">
                <Button variant="secondary" onClick={() => setApproveOpen(false)}>Cancel</Button>
                <Button variant="trust" loading={approving} disabled={approverName.trim().length < 2 || !confirmNoPay} onClick={() => void handleApprove()}>
                  <CheckCircle2 className="h-4 w-4" />
                  Confirm Approval v{plan.revision}
                </Button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
