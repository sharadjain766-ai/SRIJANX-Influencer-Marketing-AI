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
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from "recharts";
import { api } from "@/lib/api";
import type { Campaign, CreatorsListResponse, HealthResponse, TrendsResponse } from "@/lib/types";
import { formatINR, formatDate, bandLabel } from "@/lib/format";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  CHART_TOOLTIP_STYLE,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatTile,
} from "@/components/ui";

export function DashboardPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [trends, setTrends] = useState<TrendsResponse | null>(null);
  const [creators, setCreators] = useState<CreatorsListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, c, t, cr] = await Promise.all([
        api.health(),
        api.listCampaigns(),
        api.trends({ limit: 80 }),
        api.creators({ limit: 624 }),
      ]);
      setHealth(h);
      setCampaigns(c);
      setTrends(t);
      setCreators(cr);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach backend API.");
    } finally {
      setLoading(false);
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
        onRetry={load}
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
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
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
        title="Campaign Command Center"
        description="Monitor active influencer budgets, brief-fit supply, anomaly signals, and 4-week topic momentum from a single auditable view."
        actions={
          <>
            <Link to="/app/plans/latest">
              <Button variant="secondary" size="md">
                <Sparkles className="h-3.5 w-3.5 text-trust" />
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

      {/* KPI Deck */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile
          label="Active Campaigns"
          value={String(campaigns.length)}
          hint={`${approvedCount} approved · ${campaigns.length - approvedCount} pending or draft`}
          icon={<Wallet className="h-4 w-4" />}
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
        />
        <StatTile
          label="Auditor Signals"
          value={String(flaggedCount)}
          hint={`${conflictCount} strong-fit conflicts · ${avoidCount} avoid-blocked`}
          icon={<ShieldAlert className="h-4 w-4" />}
          tone="amber"
        />
      </div>

      {/* Asymmetric Primary Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Campaigns Ledger */}
        <Card className="lg:col-span-8">
          <CardHeader className="border-b border-border/70">
            <div>
              <CardTitle>Recent Campaigns</CardTitle>
              <CardDescription>
                Every new or edited revision starts pending explicit human approval.
              </CardDescription>
            </div>
            <Link to="/app/history" className="text-xs font-medium text-forecast hover:underline shrink-0">
              Full history →
            </Link>
          </CardHeader>
          <CardContent className="p-0">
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
              <div className="divide-y divide-border">
                {campaigns.slice(0, 6).map((c) => {
                  const isApproved = c.latest_plan_status === "approved";
                  const target = c.latest_plan_id ? `/app/plans/${c.latest_plan_id}` : "/app/campaigns/new";
                  return (
                    <Link
                      key={c.id}
                      to={target}
                      className="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 group hover:bg-surface-subtle/45 transition-colors"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-[13.5px] font-semibold text-ink truncate group-hover:text-forecast transition-colors">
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
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted group-hover:text-forecast transition-colors shrink-0">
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

        {/* Trend Scout Velocity Card */}
        <Card className="lg:col-span-4 flex flex-col">
          <CardHeader className="border-b border-border/70">
            <div>
              <CardTitle>Rising Topics</CardTitle>
              <CardDescription>Damped ETS v2 (φ=0.25) · 4w forecast</CardDescription>
            </div>
            <TrendingUp className="h-4 w-4 text-forecast shrink-0" />
          </CardHeader>
          <CardContent className="pt-3.5 space-y-3 flex-1 flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center gap-1.5 text-[10.5px] font-mono tabular">
                <Badge tone="trust">{trendCounts.rising} rising</Badge>
                <Badge tone="neutral">{trendCounts.steady} steady</Badge>
                <Badge tone="amber">{trendCounts.cooling} cooling</Badge>
              </div>
              {risingTrends.length === 0 ? (
                <p className="text-xs text-ink-muted">No topics above +12% threshold at anchor.</p>
              ) : (
                risingTrends.map((t) => {
                  const barW = Math.min(100, Math.max(12, ((t.pred_growth_ratio - 1) / 0.5) * 100));
                  return (
                    <div key={t.topic} className="space-y-1">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-medium text-ink capitalize truncate">{t.topic}</span>
                        <span
                          className="font-mono tabular font-semibold text-trust shrink-0"
                          title={`80% band: ${t.low_80_ratio.toFixed(2)}× – ${t.high_80_ratio.toFixed(2)}×`}
                        >
                          {t.pred_growth_ratio.toFixed(2)}×
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-1.5 rounded-full bg-surface-subtle overflow-hidden">
                          <div className="h-full rounded-full bg-trust transition-all duration-500" style={{ width: `${barW}%` }} />
                        </div>
                        <span className="text-[10px] font-mono tabular text-ink-subtle shrink-0">
                          {t.last_4w_posts}p
                        </span>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
            <Link to="/app/creators" className="block pt-2 border-t border-border/60 text-xs font-medium text-forecast hover:underline">
              Browse matching creators →
            </Link>
          </CardContent>
        </Card>
      </div>

      {/* Secondary Grid: Supply Chart + Risk Composition */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-8">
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
                    cursor={{ fill: "rgb(var(--surface-subtle) / 0.55)" }}
                    contentStyle={CHART_TOOLTIP_STYLE}
                  />
                  <Legend
                    iconType="circle"
                    iconSize={8}
                    wrapperStyle={{ fontSize: "11.5px", paddingTop: "8px", color: "rgb(var(--ink-muted))" }}
                  />
                  <Bar dataKey="creators" name="Total Eligible" fill="rgb(var(--forecast))" radius={[5, 5, 0, 0]} maxBarSize={38} />
                  <Bar dataKey="clean" name="Clean Pool" fill="rgb(var(--trust))" radius={[5, 5, 0, 0]} maxBarSize={38} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card className="lg:col-span-4 flex flex-col">
          <CardHeader>
            <div>
              <CardTitle>Pool Health Breakdown</CardTitle>
              <CardDescription>Auditor v2 classification across {allCreators.length} creators</CardDescription>
            </div>
          </CardHeader>
          <CardContent className="space-y-4 flex-1 flex flex-col justify-between">
            <div className="space-y-3.5">
              {/* Segmented pool bar */}
              <div className="h-3 w-full rounded-full overflow-hidden flex gap-0.5 bg-surface-subtle">
                <div className="bg-trust h-full transition-all duration-500" style={{ width: `${(cleanCount / totalCreators) * 100}%` }} />
                <div className="bg-amber h-full transition-all duration-500" style={{ width: `${(flaggedCount / totalCreators) * 100}%` }} />
                <div className="bg-rose h-full transition-all duration-500" style={{ width: `${(avoidCount / totalCreators) * 100}%` }} />
              </div>

              <div className="space-y-2.5 text-xs">
                {[
                  { label: "Clean & Eligible", count: cleanCount, color: "bg-trust" },
                  { label: "Anomaly Flagged", count: flaggedCount, color: "bg-amber" },
                  { label: "Avoid-Content Blocked", count: avoidCount, color: "bg-rose" },
                  { label: "Strong Fit + Anomaly Conflicts", count: conflictCount, color: "bg-forecast" },
                ].map((row) => (
                  <div key={row.label} className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-2 text-ink-muted min-w-0">
                      <span className={`h-2 w-2 rounded-sm shrink-0 ${row.color}`} />
                      <span className="truncate">{row.label}</span>
                    </span>
                    <span className="font-mono tabular shrink-0 flex items-center gap-2">
                      <span className="text-[10.5px] text-ink-subtle">
                        {((row.count / totalCreators) * 100).toFixed(0)}%
                      </span>
                      <span className="font-semibold text-ink w-7 text-right">{row.count}</span>
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="pt-3 border-t border-border/70 text-[11px] text-ink-muted flex items-center justify-between">
              <span className="font-mono">Anchor: {health?.anchor_date}</span>
              <Link to="/app/eval" className="text-forecast font-medium hover:underline">
                Evaluation Lab →
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    </motion.div>
  );
}
