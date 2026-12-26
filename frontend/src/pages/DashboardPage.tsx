import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  PlusCircle,
  Sparkles,
  TrendingUp,
  ShieldAlert,
  Users,
  Wallet,
  CheckCircle2,
  Clock,
  Activity,
  RefreshCw,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { api } from "@/lib/api";
import { useToast } from "@/lib/toast";
import type {
  Campaign,
  CreatorsListResponse,
  EvaluationSummaryResponse,
  HealthResponse,
  TrendsResponse,
} from "@/lib/types";
import { formatINR, formatDate, bandLabel } from "@/lib/format";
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
  EmptyState,
  ErrorState,
  InfoTooltip,
  LoadingState,
  PageHeader,
  StatTile,
} from "@/components/ui";

export function DashboardPage() {
  const { toast } = useToast();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [trends, setTrends] = useState<TrendsResponse | null>(null);
  const [creators, setCreators] = useState<CreatorsListResponse | null>(null);
  const [evalSummary, setEvalSummary] = useState<EvaluationSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async (isManualRefresh = false) => {
    if (isManualRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError(null);
    try {
      const [h, c, t, cr, ev] = await Promise.all([
        api.health(),
        api.listCampaigns(),
        api.trends({ limit: 80 }),
        api.creators({ limit: 624 }),
        api.evaluationSummary().catch(() => null),
      ]);
      setHealth(h);
      setCampaigns(c);
      setTrends(t);
      setCreators(cr);
      setEvalSummary(ev);
      if (isManualRefresh) {
        toast({
          tone: "success",
          title: "Snapshot refreshed",
          description: `${c.length} campaigns · ${h.creators_loaded} creators synced.`,
          durationMs: 2500,
        });
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to reach backend API.";
      setError(msg);
      if (isManualRefresh) {
        toast({ tone: "error", title: "Refresh failed", description: msg });
      }
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState label="Syncing live FastAPI snapshot..." />;
  if (error) {
    return (
      <ErrorState
        title="Backend API Unreachable"
        message={`${error} Make sure FastAPI is running on http://127.0.0.1:8000.`}
        onRetry={() => void load()}
      />
    );
  }

  const allCreators = creators?.items ?? [];
  const totalCreators = allCreators.length || 1;
  const strongFitCount = allCreators.filter((c) => c.fit_tier === "strong").length;
  const flaggedCount = allCreators.filter((c) => c.anomaly_flagged).length;
  const avoidCount = allCreators.filter((c) => c.avoid_flag).length;
  const cleanCount = allCreators.filter((c) => !c.anomaly_flagged && !c.avoid_flag).length;
  const conflictCount = allCreators.filter((c) => c.fit_tier === "strong" && c.anomaly_flagged).length;

  const bandCounts = ["band_2", "band_3", "band_4", "band_5"].map((band) => ({
    name: bandLabel(band).split(" ")[0],
    creators: allCreators.filter((c) => c.price_band === band).length,
    clean: allCreators.filter((c) => c.price_band === band && !c.anomaly_flagged && !c.avoid_flag).length,
  }));

  const poolDonut = [
    { name: "Clean & Eligible", value: cleanCount, color: CHART_PALETTE.teal },
    { name: "Anomaly Flagged", value: flaggedCount, color: CHART_PALETTE.amber },
    { name: "Avoid-Blocked", value: avoidCount, color: CHART_PALETTE.rose },
  ].filter((d) => d.value > 0);

  const campaignBudgetBars = campaigns.slice(0, 6).map((c) => ({
    name: c.name.length > 16 ? `${c.name.slice(0, 15)}…` : c.name,
    budget: c.budget_inr,
    approved: c.latest_plan_status === "approved",
  }));

  // Real chronological Trend Scout Spearman curve from frozen Phase 3C report
  const trendModels = evalSummary?.phase3c_trend_and_auditor?.trend_scout_v2?.models_comparison;
  const etsDates: any[] = trendModels?.damped_ets_v2?.per_plan_date ?? [];
  const ridgeV2Dates: any[] = trendModels?.damped_ridge_v2?.per_plan_date ?? [];
  const ridgeV1Dates: any[] = trendModels?.damped_ridge_v1_p2?.per_plan_date ?? [];
  const trendLineData = etsDates.map((d, i) => ({
    date: String(d.plan_date).slice(5),
    ets: d.spearman,
    ridgeV2: ridgeV2Dates[i]?.spearman ?? null,
    ridgeP2: ridgeV1Dates[i]?.spearman ?? null,
  }));

  const allTrends = trends?.items ?? [];
  const risingTrends = allTrends.filter((t) => t.trend_label === "rising").slice(0, 6);
  const trendCounts = {
    rising: allTrends.filter((t) => t.trend_label === "rising").length,
    steady: allTrends.filter((t) => t.trend_label === "steady").length,
    cooling: allTrends.filter((t) => t.trend_label === "cooling").length,
  };
  const topBudget = campaigns.reduce((sum, c) => sum + c.budget_inr, 0);
  const approvedCount = campaigns.filter((c) => c.latest_plan_status === "approved").length;

  return (
    <motion.div
      initial={{ opacity: 0.92, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-6"
    >
      {/* Executive Header */}
      <PageHeader
        eyebrow={
          <>
            <Activity className="h-3.5 w-3.5" />
            Live snapshot · {health?.creators_loaded ?? 0} creators · {health?.trends_loaded ?? 0} frozen topics
          </>
        }
        title="Welcome back — Command Center"
        description="Monitor active influencer budgets, brief-fit supply, anomaly signals, and out-of-time Trend Scout momentum in one clear view."
        actions={
          <>
            <Button
              variant="ghost"
              size="md"
              onClick={() => void load(true)}
              loading={refreshing}
              title="Refresh live backend data"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Refresh</span>
            </Button>
            <Link to="/app/plans/latest">
              <Button variant="secondary" size="md">
                <Sparkles className="h-3.5 w-3.5 text-indigo" />
                Plan Workspace
              </Button>
            </Link>
            <Link to="/app/campaigns/new">
              <Button variant="primary" size="md">
                <PlusCircle className="h-3.5 w-3.5" />
                New Campaign
              </Button>
            </Link>
          </>
        }
      />

      {/* Gradient KPI Deck */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile
          label="Active Campaigns"
          value={String(campaigns.length)}
          hint={`${approvedCount} approved · ${campaigns.length - approvedCount} pending or draft`}
          icon={<Wallet className="h-4 w-4" />}
          tone="indigo"
        />
        <StatTile
          label="Planned Budget"
          value={formatINR(topBudget, true)}
          hint="Cumulative persisted campaign budgets"
          icon={<Sparkles className="h-4 w-4" />}
          tone="trust"
        />
        <StatTile
          label="Strong Brief Fit"
          value={String(strongFitCount)}
          hint={`${((strongFitCount / totalCreators) * 100).toFixed(0)}% of eligible creator pool`}
          icon={<Users className="h-4 w-4" />}
          tone="forecast"
          tooltip="Creators whose channel category, topics, and recent video titles strongly align with the brand brief."
        />
        <StatTile
          label="Auditor Signals"
          value={String(flaggedCount)}
          hint={`${conflictCount} strong-fit conflicts · ${avoidCount} avoid-blocked`}
          icon={<ShieldAlert className="h-4 w-4" />}
          tone="amber"
          tooltip="Creators flagged for statistical anomalies such as extreme view spikes, sudden drops, dormancy bursts, or repetitive title spam."
        />
      </div>

      {/* Primary Row: Recent Campaigns + Pool Health Donut */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-8 flex flex-col">
          <CardHeader className="border-b border-border/70">
            <div>
              <CardTitle>Recent Campaigns</CardTitle>
              <CardDescription>
                Every new or edited plan revision starts pending explicit human approval.
              </CardDescription>
            </div>
            <Link to="/app/history" className="text-xs font-semibold text-indigo hover:underline shrink-0">
              Full history →
            </Link>
          </CardHeader>
          <CardContent className="p-0 flex-1">
            {campaigns.length === 0 ? (
              <div className="p-5">
                <EmptyState
                  title="No campaigns created yet"
                  description="Start with the official ₹10,00,000 Budget Gaming Headset preset to generate your first MILP-optimized plan."
                  action={
                    <Link to="/app/campaigns/new">
                      <Button variant="primary" size="sm">
                        <PlusCircle className="h-3.5 w-3.5" />
                        Create First Campaign
                      </Button>
                    </Link>
                  }
                />
              </div>
            ) : (
              <div className="divide-y divide-border/80">
                {campaigns.slice(0, 6).map((c) => {
                  const isApproved = c.latest_plan_status === "approved";
                  const target = c.latest_plan_id ? `/app/plans/${c.latest_plan_id}` : "/app/campaigns/new";
                  return (
                    <Link
                      key={c.id}
                      to={target}
                      className="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 group hover:bg-indigo-soft/25 transition-colors"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-[13.5px] font-semibold text-ink truncate group-hover:text-indigo transition-colors">
                            {c.name}
                          </span>
                          {c.latest_plan_status ? (
                            <Badge tone={isApproved ? "trust" : "amber"}>
                              {isApproved ? <CheckCircle2 className="h-3 w-3" /> : <Clock className="h-3 w-3" />}
                              {isApproved ? `Approved v${c.latest_revision}` : `Pending v${c.latest_revision}`}
                            </Badge>
                          ) : (
                            <Badge>Draft</Badge>
                          )}
                        </div>
                        <div className="mt-1 flex items-center gap-3 text-xs text-ink-muted flex-wrap">
                          <span className="font-mono tabular font-semibold text-ink">
                            {formatINR(c.budget_inr)}
                          </span>
                          <span>{c.brand}</span>
                          <span className="capitalize">{c.risk_tolerance} risk</span>
                          <span>{formatDate(c.created_at)}</span>
                        </div>
                      </div>
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-indigo/80 group-hover:text-indigo transition-colors shrink-0">
                        {c.latest_plan_id ? "Open Workspace" : "Generate"}
                        <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
                      </span>
                    </Link>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Pool Health Donut Chart */}
        <Card className="lg:col-span-4 flex flex-col">
          <CardHeader className="border-b border-border/70 pb-3">
            <div>
              <CardTitle>
                Pool Health Breakdown
                <InfoTooltip text="Campaign Auditor v2 classification across eligible YouNiverse creators, kept decoupled from brief fit." />
              </CardTitle>
              <CardDescription>{allCreators.length} eligible creators audited</CardDescription>
            </div>
          </CardHeader>
          <CardContent className="pt-4 flex-1 flex flex-col justify-between gap-3">
            <div className="h-44 relative">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={poolDonut}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={48}
                    outerRadius={70}
                    paddingAngle={3}
                    stroke="none"
                  >
                    {poolDonut.map((d) => (
                      <Cell key={d.name} fill={d.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(val: number) => `${val} creators (${((val / totalCreators) * 100).toFixed(1)}%)`}
                    contentStyle={CHART_TOOLTIP_STYLE}
                  />
                </PieChart>
              </ResponsiveContainer>
              <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-ink-subtle">Pool</span>
                <span className="text-xl font-bold font-mono text-ink">{allCreators.length}</span>
              </div>
            </div>

            <div className="space-y-2 text-xs">
              {[
                { label: "Clean & Eligible", count: cleanCount, color: CHART_PALETTE.teal },
                { label: "Anomaly Flagged", count: flaggedCount, color: CHART_PALETTE.amber },
                { label: "Avoid-Content Blocked", count: avoidCount, color: CHART_PALETTE.rose },
                { label: "Strong Fit + Anomaly Conflicts", count: conflictCount, color: CHART_PALETTE.indigo },
              ].map((row) => (
                <div key={row.label} className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-2 text-ink-muted min-w-0">
                    <span className="h-2.5 w-2.5 rounded-sm shrink-0" style={{ backgroundColor: row.color }} />
                    <span className="truncate">{row.label}</span>
                  </span>
                  <span className="font-mono tabular shrink-0 flex items-center gap-2">
                    <span className="text-[10.5px] text-ink-subtle">
                      {((row.count / totalCreators) * 100).toFixed(0)}%
                    </span>
                    <span className="font-bold text-ink w-7 text-right">{row.count}</span>
                  </span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts Row: Trend Scout Line Chart + Supply Bar Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-6">
          <CardHeader>
            <div>
              <CardTitle>
                Trend Scout Performance Trend
                <InfoTooltip text="Rank correlation (Spearman, higher is better) between predicted and actual 4-week topic growth across 5 chronological test dates." />
              </CardTitle>
              <CardDescription>
                Out-of-time Spearman correlation across 5 test windows (2019-08-05 to 2019-09-02).
              </CardDescription>
            </div>
            <TrendingUp className="h-4 w-4 text-violet shrink-0" />
          </CardHeader>
          <CardContent>
            {trendLineData.length === 0 ? (
              <EmptyState
                title="Evaluation trend unavailable"
                description="Backend evaluation summary report is not currently loaded."
              />
            ) : (
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trendLineData} margin={{ top: 8, right: 16, left: -14, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" vertical={false} />
                    <XAxis dataKey="date" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                    <YAxis domain={[0, 0.45]} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                    <Legend
                      iconType="circle"
                      iconSize={8}
                      wrapperStyle={{ fontSize: "11.5px", paddingTop: "8px" }}
                    />
                    <Line
                      type="monotone"
                      dataKey="ets"
                      name="Damped ETS v2 (Active)"
                      stroke={CHART_PALETTE.indigo}
                      strokeWidth={2.75}
                      dot={{ r: 4, fill: CHART_PALETTE.indigo }}
                      activeDot={{ r: 6 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="ridgeV2"
                      name="Damped Ridge v2"
                      stroke={CHART_PALETTE.teal}
                      strokeWidth={2}
                      dot={{ r: 3 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="ridgeP2"
                      name="P2 Ridge v1"
                      stroke={CHART_PALETTE.amber}
                      strokeWidth={1.75}
                      strokeDasharray="4 4"
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-6">
          <CardHeader>
            <div>
              <CardTitle>Creator Supply by Official Price Band</CardTitle>
              <CardDescription>
                Total eligible vs. clean (non-flagged, non-avoid). Band 1 (&lt;10K) is absent in YouNiverse.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={bandCounts} margin={{ top: 8, right: 12, left: -14, bottom: 0 }} barGap={6}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 12 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: "rgb(var(--indigo) / 0.06)" }}
                    contentStyle={CHART_TOOLTIP_STYLE}
                  />
                  <Legend
                    iconType="circle"
                    iconSize={8}
                    wrapperStyle={{ fontSize: "11.5px", paddingTop: "8px" }}
                  />
                  <Bar dataKey="creators" name="Total Eligible" fill={CHART_PALETTE.blue} radius={[6, 6, 0, 0]} maxBarSize={36} />
                  <Bar dataKey="clean" name="Clean Pool" fill={CHART_PALETTE.teal} radius={[6, 6, 0, 0]} maxBarSize={36} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Bottom Row: Campaign Budget Bars + Rising Topics */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-7">
          <CardHeader>
            <div>
              <CardTitle>Budget Allocation by Campaign</CardTitle>
              <CardDescription>Persisted INR budgets across recent campaigns (teal = approved).</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            {campaignBudgetBars.length === 0 ? (
              <div className="h-52 flex items-center justify-center rounded-xl border border-dashed border-border bg-canvas/50 text-xs text-ink-muted">
                Create a campaign to visualize budget comparisons here.
              </div>
            ) : (
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={campaignBudgetBars} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" vertical={false} />
                    <XAxis dataKey="name" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                    <YAxis tickFormatter={(v) => formatINR(v, true)} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip
                      cursor={{ fill: "rgb(var(--indigo) / 0.06)" }}
                      formatter={(val: number) => [formatINR(val), "Budget"]}
                      contentStyle={CHART_TOOLTIP_STYLE}
                    />
                    <Bar dataKey="budget" radius={[7, 7, 0, 0]} maxBarSize={44}>
                      {campaignBudgetBars.map((d, i) => (
                        <Cell key={i} fill={d.approved ? CHART_PALETTE.teal : CHART_PALETTE.indigo} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-5 flex flex-col">
          <CardHeader className="border-b border-border/70 pb-3">
            <div>
              <CardTitle>Rising Topics</CardTitle>
              <CardDescription>Damped ETS v2 (φ=0.25) · 4-week growth forecast</CardDescription>
            </div>
            <div className="flex items-center gap-1 text-[10px] font-mono tabular">
              <Badge tone="trust">{trendCounts.rising}↑</Badge>
              <Badge tone="neutral">{trendCounts.steady}→</Badge>
              <Badge tone="amber">{trendCounts.cooling}↓</Badge>
            </div>
          </CardHeader>
          <CardContent className="pt-3.5 space-y-3 flex-1 flex flex-col justify-between">
            <div className="space-y-2.5">
              {risingTrends.length === 0 ? (
                <p className="text-xs text-ink-muted">No topics above +12% threshold at anchor.</p>
              ) : (
                risingTrends.map((t) => {
                  const barW = Math.min(100, Math.max(14, ((t.pred_growth_ratio - 1) / 0.5) * 100));
                  return (
                    <div key={t.topic} className="space-y-1">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-ink capitalize truncate">{t.topic}</span>
                        <span className="flex items-center gap-1.5 font-mono tabular shrink-0">
                          <span className="text-[10px] text-ink-subtle">
                            {t.low_80_ratio.toFixed(2)}–{t.high_80_ratio.toFixed(2)}×
                          </span>
                          <span className="font-bold text-trust">
                            {t.pred_growth_ratio.toFixed(2)}×
                          </span>
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-2 rounded-full bg-surface-subtle overflow-hidden">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-trust to-forecast transition-all duration-500"
                            style={{ width: `${barW}%` }}
                          />
                        </div>
                        <span className="text-[10.5px] font-mono tabular text-ink-subtle shrink-0">
                          {t.last_4w_posts}p
                        </span>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
            <div className="pt-3 border-t border-border/60 flex items-center justify-between text-xs">
              <span className="font-mono text-ink-subtle text-[11px]">Anchor: {health?.anchor_date}</span>
              <Link to="/app/creators" className="text-indigo font-semibold hover:underline">
                Explore matching creators →
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </motion.div>
  );
}
