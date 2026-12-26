import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  FlaskConical,
  ShieldAlert,
  CheckCircle2,
  Info,
  TrendingUp,
  Target,
  Activity,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  Cell,
  Legend,
} from "recharts";
import { api } from "@/lib/api";
import type { EvaluationSummaryResponse } from "@/lib/types";
import { cn } from "@/lib/format";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  CHART_PALETTE,
  CHART_TOOLTIP_STYLE,
  ErrorState,
  InfoTooltip,
  LoadingState,
  PageHeader,
  StatTile,
} from "@/components/ui";

export function EvaluationLabPage() {
  const [data, setData] = useState<EvaluationSummaryResponse | null>(null);
  const [intelMetric, setIntelMetric] = useState<"mae" | "spearman">("mae");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.evaluationSummary());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load evaluation reports.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState label="Loading frozen evaluation reports..." />;
  if (error || !data?.phase3b_intel_v2 || !data?.phase3c_trend_and_auditor) {
    return (
      <ErrorState
        message={error ?? "Evaluation reports missing from backend."}
        onRetry={load}
      />
    );
  }

  const p3b = data.phase3b_intel_v2;
  const p3c = data.phase3c_trend_and_auditor;
  const intelP2 = p3b.test_metrics_comparison.phase2_baselines_read_only;
  const intelV2 = p3b.test_metrics_comparison.phase3_intel_v2;
  const primary = intelV2.lgbm_split_cqr_symmetric_primary;
  const bsOverall = p3b.bootstrap_95_cis_primary.overall;
  const bsSeen = p3b.bootstrap_95_cis_primary.seen;
  const bsUnseen = p3b.bootstrap_95_cis_primary.unseen;

  const intelChartData =
    intelMetric === "mae"
      ? [
          { name: "Always Usual", value: intelP2.always_usual.mae, winner: false },
          { name: "Creator Median", value: intelP2.creator_hist_median.mae, winner: false },
          { name: "P2 Ridge (Vol)", value: intelP2.ridge_vol_conformal_primary.mae, winner: false },
          { name: "P3B LightGBM v2", value: primary.mae, winner: true },
        ]
      : [
          { name: "Creator Median", value: intelP2.creator_hist_median.spearman ?? 0, winner: false },
          { name: "P2 Ridge (Vol)", value: intelP2.ridge_vol_conformal_primary.spearman ?? 0, winner: false },
          { name: "P3B LightGBM v2", value: primary.spearman ?? 0, winner: true },
        ];

  const bandSlices = p3b.subgroup_slices_primary_symmetric_cqr.by_price_band;
  const bandCovData = Object.entries(bandSlices).map(([k, v]: [string, any]) => {
    const cov = Number((v.coverage_80 * 100).toFixed(1));
    return {
      band: k.replace("_", " ").toUpperCase(),
      coverage: cov,
      mae: v.mae,
      inTarget: cov >= 75 && cov <= 85,
    };
  });

  const ablations: any[] = p3b.model_selection_on_tune_es.feature_ablations;
  const trendModels = p3c.trend_scout_v2.models_comparison;
  const audComp = p3c.campaign_auditor_v2.comparison;
  const topFeatures: any[] = p3b.feature_importances_gain_p50_top20.slice(0, 10);
  const maxFeatureShare = Math.max(...topFeatures.map((f) => f.share), 0.001);

  // Real chronological Trend Scout Spearman curve
  const etsDates: any[] = trendModels.damped_ets_v2?.per_plan_date ?? [];
  const trendLineData = etsDates.map((d, i) => ({
    date: String(d.plan_date).slice(5),
    ets: d.spearman,
    blend: trendModels.blend_ridge_lgbm_v2?.per_plan_date?.[i]?.spearman ?? null,
    ridgeV2: trendModels.damped_ridge_v2?.per_plan_date?.[i]?.spearman ?? null,
    ridgeP2: trendModels.damped_ridge_v1_p2?.per_plan_date?.[i]?.spearman ?? null,
  }));

  // Week 5 Top 10 Emerging Topics: Predicted vs Actual growth ratio
  const week5Topics: any[] = p3c.trend_scout_v2.top_10_emerging_topics_week5 ?? [];
  const week5ChartData = week5Topics.slice(0, 8).map((t) => ({
    topic: t.topic,
    predicted: t.pred_growth_ratio,
    actual: t.actual_growth_ratio,
  }));

  // Auditor v1 vs v2 grouped comparison
  const audV1 = audComp.phase2_auditor_v1;
  const audV2 = audComp.auditor_v2_rules_only;
  const auditorChartData = [
    { metric: "Precision", v1: audV1.mean_precision, v2: audV2.mean_precision },
    { metric: "Recall", v1: audV1.mean_recall, v2: audV2.mean_recall },
    { metric: "F1 Score", v1: audV1.mean_f1, v2: audV2.mean_f1 },
    { metric: "ROC-AUC", v1: audV1.mean_roc_auc, v2: audV2.mean_roc_auc },
  ];

  return (
    <motion.div
      initial={{ opacity: 0.92, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-6"
    >
      <PageHeader
        eyebrow={
          <>
            <FlaskConical className="h-3.5 w-3.5" />
            Verified Out-of-Time Benchmarks
          </>
        }
        title="Evaluation Lab"
        description="Honest read-only metrics from committed Phase 2, 3B, and 3C JSON reports. Zero test data was used for model tuning or conformal calibration."
        badges={
          <>
            <Badge tone="trust">Frozen Test Set · N = 12,265</Badge>
            <Badge tone="violet">Read-Only Reports</Badge>
          </>
        }
      />

      {/* Gradient Headline KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile
          label="Intel v2 MAE"
          value={primary.mae.toFixed(4)}
          hint={`95% CI [${bsOverall.mae_95ci.ci_low}, ${bsOverall.mae_95ci.ci_high}]`}
          icon={<Target className="h-4 w-4" />}
          tone="trust"
          tooltip="Mean Absolute Error in log-view ratio space. Lower is more accurate."
        />
        <StatTile
          label="Intel v2 Spearman"
          value={`+${primary.spearman.toFixed(4)}`}
          hint={`vs +${intelP2.ridge_vol_conformal_primary.spearman.toFixed(4)} P2 Ridge`}
          icon={<TrendingUp className="h-4 w-4" />}
          tone="indigo"
          tooltip="Rank correlation between predicted and actual post lift. Higher is better."
        />
        <StatTile
          label="Overall 80% Coverage"
          value={`${(primary.coverage_80 * 100).toFixed(2)}%`}
          hint={`Seen ${(bsSeen.coverage_80_95ci.estimate * 100).toFixed(1)}% · Unseen ${(bsUnseen.coverage_80_95ci.estimate * 100).toFixed(1)}%`}
          icon={<CheckCircle2 className="h-4 w-4" />}
          tone="forecast"
          tooltip="Fraction of actual test posts that landed inside the predicted P10–P90 interval (ideal target: 80%, acceptable band: 75%–85%)."
        />
        <StatTile
          label="Trend ETS v2 Spearman"
          value={`+${trendModels.damped_ets_v2.mean_spearman.toFixed(4)}`}
          hint={`vs +${trendModels.damped_ridge_v1_p2.mean_spearman.toFixed(4)} P2 Ridge`}
          icon={<Activity className="h-4 w-4" />}
          tone="violet"
          tooltip="Mean out-of-time rank correlation across 80 frozen topics and 5 chronological test plan dates."
        />
      </div>

      {/* Quick Section Jump Pills */}
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="text-ink-subtle font-medium mr-1">Jump to:</span>
        {[
          { href: "#eval-intel", label: "Influencer Intel" },
          { href: "#eval-trend", label: "Trend Scout" },
          { href: "#eval-auditor", label: "Campaign Auditor" },
          { href: "#eval-ablation", label: "Feature Ablation" },
          { href: "#eval-limits", label: "Limitations" },
        ].map((item) => (
          <a
            key={item.href}
            href={item.href}
            className="px-3 py-1.5 rounded-xl border border-border bg-surface text-ink-muted hover:text-indigo hover:border-indigo/30 font-semibold transition-colors shadow-sm"
          >
            {item.label}
          </a>
        ))}
      </div>

      {/* Model Performance Executive Summary */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5 text-xs">
        <div className="rounded-2xl border border-trust/25 bg-gradient-to-br from-trust-soft/55 to-surface p-4 space-y-1">
          <div className="text-[10px] font-bold uppercase tracking-wider text-trust">Influencer Intel v2</div>
          <div className="text-sm font-bold text-ink">Split-CQR Quantile LightGBM</div>
          <p className="text-ink-muted leading-relaxed">
            Beats Always-Usual and P2 Ridge on MAE (<strong className="text-ink font-mono">{primary.mae.toFixed(4)}</strong>) and Spearman (<strong className="text-ink font-mono">+{primary.spearman.toFixed(4)}</strong>) with <strong className="text-ink font-mono">{(primary.coverage_80 * 100).toFixed(1)}%</strong> overall 80% coverage.
          </p>
        </div>
        <div className="rounded-2xl border border-indigo/25 bg-gradient-to-br from-indigo-soft/55 to-surface p-4 space-y-1">
          <div className="text-[10px] font-bold uppercase tracking-wider text-indigo">Trend Scout v2</div>
          <div className="text-sm font-bold text-ink">Damped ETS (φ = 0.25)</div>
          <p className="text-ink-muted leading-relaxed">
            Strict 7-day lag across 80 frozen topics. Outperforms P2 Ridge across 5 chronological test windows (<strong className="text-ink font-mono">+{trendModels.damped_ets_v2.mean_spearman.toFixed(4)}</strong> mean Spearman).
          </p>
        </div>
        <div className="rounded-2xl border border-violet/25 bg-gradient-to-br from-violet-soft/55 to-surface p-4 space-y-1">
          <div className="text-[10px] font-bold uppercase tracking-wider text-violet">Campaign Auditor v2</div>
          <div className="text-sm font-bold text-ink">Decoupled Anomaly Rules</div>
          <p className="text-ink-muted leading-relaxed">
            Keeps anomaly risk separate from brief fit so conflicts stay visible. Mean ROC-AUC <strong className="text-ink font-mono">{audV2.mean_roc_auc.toFixed(3)}</strong> on 20 synthetic planted-anomaly draws.
          </p>
        </div>
      </div>

      {/* Row 1: Influencer Intel Model Comparison + 80% Coverage */}
      <div id="eval-intel" className="grid grid-cols-1 lg:grid-cols-2 gap-5 scroll-mt-20">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>
                Influencer Intel Comparison
                <InfoTooltip text="Toggle between MAE (lower is better) and Spearman rank correlation (higher is better) on the frozen test set." />
              </CardTitle>
              <CardDescription>
                Paired Δ MAE vs. Always Usual:{" "}
                <span className="font-mono font-semibold text-trust">
                  {bsOverall.delta_mae_vs_always_usual_95ci.estimate} [{bsOverall.delta_mae_vs_always_usual_95ci.ci_low}, {bsOverall.delta_mae_vs_always_usual_95ci.ci_high}]
                </span>
              </CardDescription>
            </div>
            <div className="flex rounded-lg border border-border bg-canvas p-0.5 text-[10.5px] font-semibold shrink-0">
              <button
                type="button"
                onClick={() => setIntelMetric("mae")}
                className={cn(
                  "px-2.5 py-1 rounded-md transition-all",
                  intelMetric === "mae" ? "brand-gradient text-white shadow-sm" : "text-ink-muted hover:text-ink"
                )}
              >
                MAE ↓
              </button>
              <button
                type="button"
                onClick={() => setIntelMetric("spearman")}
                className={cn(
                  "px-2.5 py-1 rounded-md transition-all",
                  intelMetric === "spearman" ? "brand-gradient text-white shadow-sm" : "text-ink-muted hover:text-ink"
                )}
              >
                Spearman ↑
              </button>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={intelChartData} margin={{ top: 8, right: 12, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis
                    domain={intelMetric === "mae" ? [0.65, 0.8] : [0, 0.45]}
                    tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: "rgb(var(--indigo) / 0.06)" }}
                    contentStyle={CHART_TOOLTIP_STYLE}
                  />
                  <Bar
                    dataKey="value"
                    name={intelMetric === "mae" ? "Test MAE" : "Test Spearman"}
                    radius={[7, 7, 0, 0]}
                    maxBarSize={52}
                  >
                    {intelChartData.map((d) => (
                      <Cell
                        key={d.name}
                        fill={
                          d.winner
                            ? intelMetric === "mae"
                              ? CHART_PALETTE.teal
                              : CHART_PALETTE.indigo
                            : "rgb(var(--border-strong))"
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
          <CardHeader>
            <div>
              <CardTitle>
                80% Interval Coverage by Price Band
                <InfoTooltip text="Split Conformalized Quantile Regression (Split-CQR) calibrates P10–P90 bands using a held-out calibration window so coverage stays near 80%." />
              </CardTitle>
              <CardDescription>
                Target band: 75%–85% (dashed lines). Blue = inside target; amber = outside target.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={bandCovData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" vertical={false} />
                  <XAxis dataKey="band" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis domain={[60, 95]} unit="%" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <ReferenceLine y={75} stroke={CHART_PALETTE.amber} strokeDasharray="4 3" />
                  <ReferenceLine y={85} stroke={CHART_PALETTE.amber} strokeDasharray="4 3" />
                  <Tooltip
                    cursor={{ fill: "rgb(var(--indigo) / 0.06)" }}
                    formatter={(v: number) => `${v}%`}
                    contentStyle={CHART_TOOLTIP_STYLE}
                  />
                  <Bar dataKey="coverage" name="80% Coverage" radius={[7, 7, 0, 0]} maxBarSize={52}>
                    {bandCovData.map((d) => (
                      <Cell
                        key={d.band}
                        fill={d.inTarget ? CHART_PALETTE.blue : CHART_PALETTE.amber}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Row 2: Trend Scout Chronological Line Chart + Week 5 Forecast vs Actual */}
      <div id="eval-trend" className="grid grid-cols-1 lg:grid-cols-2 gap-5 scroll-mt-20">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Trend Scout Spearman Over 5 Test Dates</CardTitle>
              <CardDescription>Out-of-time stability across chronological weekly windows (2019).</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendLineData} margin={{ top: 8, right: 16, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" vertical={false} />
                  <XAxis dataKey="date" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 0.45]} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "11px", paddingTop: "6px" }} />
                  <Line type="monotone" dataKey="ets" name="Damped ETS v2" stroke={CHART_PALETTE.indigo} strokeWidth={2.75} dot={{ r: 4 }} />
                  <Line type="monotone" dataKey="blend" name="Blend Ridge+LGBM" stroke={CHART_PALETTE.violet} strokeWidth={2} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="ridgeV2" name="Damped Ridge v2" stroke={CHART_PALETTE.teal} strokeWidth={2} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="ridgeP2" name="P2 Ridge v1" stroke={CHART_PALETTE.amber} strokeWidth={1.75} strokeDasharray="4 4" dot={{ r: 2.5 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Week 5 Emerging Topics: Forecast vs. Actual</CardTitle>
              <CardDescription>Top predicted 4-week growth ratios compared with realized outcomes.</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={week5ChartData} layout="vertical" margin={{ top: 4, right: 16, left: 4, bottom: 0 }} barGap={2}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" horizontal={false} />
                  <XAxis type="number" tickFormatter={(v) => `${v}×`} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 10.5 }} axisLine={false} tickLine={false} />
                  <YAxis
                    type="category"
                    dataKey="topic"
                    width={142}
                    tick={{ fill: "rgb(var(--ink-muted))", fontSize: 10.5 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    cursor={{ fill: "rgb(var(--indigo) / 0.06)" }}
                    formatter={(v: number) => `${v.toFixed(2)}×`}
                    contentStyle={CHART_TOOLTIP_STYLE}
                  />
                  <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "11px" }} />
                  <Bar dataKey="predicted" name="Predicted Ratio" fill={CHART_PALETTE.indigo} radius={[0, 4, 4, 0]} maxBarSize={11} />
                  <Bar dataKey="actual" name="Actual Ratio" fill={CHART_PALETTE.teal} radius={[0, 4, 4, 0]} maxBarSize={11} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Row 3: Campaign Auditor Chart + Top 10 Features */}
      <div id="eval-auditor" className="grid grid-cols-1 lg:grid-cols-2 gap-5 scroll-mt-20">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>
                Campaign Auditor v1 vs. v2
                <InfoTooltip text="Evaluated on 20 synthetic draws injecting known anomalies (spikes, drops, spam, dormancy bursts) into real creator histories." />
              </CardTitle>
              <CardDescription>Synthetic planted-anomaly benchmark (mean scores across 20 draws).</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={auditorChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }} barGap={6}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" vertical={false} />
                  <XAxis dataKey="metric" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11.5 }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0.5, 0.85]} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: "rgb(var(--indigo) / 0.06)" }}
                    formatter={(v: number) => v.toFixed(3)}
                    contentStyle={CHART_TOOLTIP_STYLE}
                  />
                  <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: "11px", paddingTop: "6px" }} />
                  <Bar dataKey="v1" name="Phase 2 Auditor v1" fill="rgb(var(--border-strong))" radius={[6, 6, 0, 0]} maxBarSize={32} />
                  <Bar dataKey="v2" name="Phase 3C Auditor v2" fill={CHART_PALETTE.violet} radius={[6, 6, 0, 0]} maxBarSize={32} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="border-b border-border/70">
            <div>
              <CardTitle>Top 10 P50 Features (Gain Importance)</CardTitle>
              <CardDescription>
                Zero banned columns (<code className="font-mono text-[11px] px-1 py-0.5 rounded bg-surface-subtle">follower_count</code>,{" "}
                <code className="font-mono text-[11px] px-1 py-0.5 rounded bg-surface-subtle">like_count</code>,{" "}
                <code className="font-mono text-[11px] px-1 py-0.5 rounded bg-surface-subtle">crawl_date</code>).
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent className="pt-4 space-y-2.5">
            {topFeatures.map((f, idx) => (
              <div key={f.feature} className="space-y-1">
                <div className="flex justify-between gap-2 text-xs font-mono tabular">
                  <span className="text-ink truncate">
                    <span className="text-ink-subtle mr-2">{String(idx + 1).padStart(2, "0")}</span>
                    {f.feature}
                  </span>
                  <span className="text-ink-muted font-semibold shrink-0">{(f.share * 100).toFixed(2)}%</span>
                </div>
                <div className="h-2 rounded-full bg-surface-subtle overflow-hidden">
                  <div
                    className={cn(
                      "h-full rounded-full transition-all duration-500",
                      idx < 3
                        ? "bg-gradient-to-r from-indigo to-violet"
                        : "bg-gradient-to-r from-forecast to-teal-400"
                    )}
                    style={{ width: `${Math.max(4, (f.share / maxFeatureShare) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Feature Ablation & Benchmark Tables */}
      <Card id="eval-ablation" className="overflow-hidden scroll-mt-20">
        <CardHeader className="border-b border-border/70">
          <div>
            <CardTitle>Feature Ablation Study (tune_es Only)</CardTitle>
            <CardDescription>Winner selected strictly on tune_es without touching frozen test data.</CardDescription>
          </div>
        </CardHeader>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-surface-subtle/50 text-[10.5px] uppercase tracking-[0.06em] text-ink-muted">
                <th className="py-2.5 pl-5 pr-2 font-bold">Variant</th>
                <th className="py-2.5 px-2 font-bold text-right">Feats</th>
                <th className="py-2.5 px-2 font-bold text-right">Pinball</th>
                <th className="py-2.5 px-2 font-bold text-right">MAE</th>
                <th className="py-2.5 pl-2 pr-5 font-bold text-right">Spearman</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/80 font-mono tabular">
              {ablations.map((a) => {
                const isWinner = a.ablation === p3b.model_selection_on_tune_es.selected_ablation;
                return (
                  <tr
                    key={a.ablation}
                    className={cn(isWinner ? "bg-trust-soft/55" : "hover:bg-surface-subtle/35")}
                  >
                    <td className="py-2.5 pl-5 pr-2 font-sans font-semibold text-ink">
                      <span className="inline-flex items-center gap-2">
                        {a.ablation}
                        {isWinner && (
                          <Badge tone="trust">
                            <CheckCircle2 className="h-2.5 w-2.5" /> Winner
                          </Badge>
                        )}
                      </span>
                    </td>
                    <td className="py-2.5 px-2 text-right">{a.num_features}</td>
                    <td className="py-2.5 px-2 text-right">{a.tune_es_mean_pinball.toFixed(5)}</td>
                    <td className="py-2.5 px-2 text-right">{a.tune_es_mae.toFixed(4)}</td>
                    <td className="py-2.5 pl-2 pr-5 text-right">+{a.tune_es_spearman.toFixed(4)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Honest Methodology & Limitations */}
      <Card id="eval-limits" className="scroll-mt-20">
        <CardHeader className="pb-2">
          <CardTitle>Honest Disclosures &amp; Known Limitations</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div className="p-4 rounded-xl bg-amber-soft/60 border border-amber/25 flex items-start gap-2.5 text-ink leading-relaxed">
            <ShieldAlert className="h-4 w-4 text-amber shrink-0 mt-0.5" />
            <span>
              <strong className="text-amber">Unseen-Creator Coverage Gap:</strong> Phase 3B unseen holdout (62 creators, 1,166 posts) achieved <strong>71.36%</strong> coverage vs. 75–85% target (20.5% below P10), and pure random holdout contains <strong>0 Band 5 mega-creators</strong>.
            </span>
          </div>
          <div className="p-4 rounded-xl bg-indigo-soft/50 border border-indigo/20 flex items-start gap-2.5 text-ink-muted leading-relaxed">
            <Info className="h-4 w-4 text-indigo shrink-0 mt-0.5" />
            <span>
              <strong className="text-ink">Historical Vintage:</strong> YouNiverse ends late 2019 (pre-Shorts), Band 1 (&lt;10K subs) is absent, and no private audience demographics exist. Results validate anti-leakage engineering and planning mechanics.
            </span>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
}
