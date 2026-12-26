import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { FlaskConical, ShieldAlert, CheckCircle2, Info } from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  Cell,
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
  CHART_TOOLTIP_STYLE,
  ErrorState,
  LoadingState,
  PageHeader,
  StatTile,
} from "@/components/ui";

export function EvaluationLabPage() {
  const [data, setData] = useState<EvaluationSummaryResponse | null>(null);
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

  const maeChartData = [
    { name: "Always Usual", mae: intelP2.always_usual.mae, winner: false },
    { name: "Creator Median", mae: intelP2.creator_hist_median.mae, winner: false },
    { name: "P2 Ridge (Vol)", mae: intelP2.ridge_vol_conformal_primary.mae, winner: false },
    { name: "P3B LightGBM v2", mae: primary.mae, winner: true },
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

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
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
            <Badge tone="neutral">Read-Only Reports</Badge>
          </>
        }
      />

      {/* Headline KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatTile
          label="Intel v2 MAE"
          value={primary.mae.toFixed(4)}
          hint={`95% CI [${bsOverall.mae_95ci.ci_low}, ${bsOverall.mae_95ci.ci_high}]`}
          tone="trust"
        />
        <StatTile
          label="Intel v2 Spearman"
          value={`+${primary.spearman.toFixed(4)}`}
          hint={`vs +${intelP2.ridge_vol_conformal_primary.spearman.toFixed(4)} P2 Ridge`}
          tone="forecast"
        />
        <StatTile
          label="Overall 80% Coverage"
          value={`${(primary.coverage_80 * 100).toFixed(2)}%`}
          hint={`Seen ${(bsSeen.coverage_80_95ci.estimate * 100).toFixed(1)}% · Unseen ${(bsUnseen.coverage_80_95ci.estimate * 100).toFixed(1)}%`}
          tone="trust"
        />
        <StatTile
          label="Trend ETS v2 Spearman"
          value={`+${trendModels.damped_ets_v2.mean_spearman.toFixed(4)}`}
          hint={`vs +${trendModels.damped_ridge_v1_p2.mean_spearman.toFixed(4)} P2 Ridge`}
          tone="forecast"
        />
      </div>

      {/* Influencer Intel Comparison Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Influencer Intel MAE (Lower is Better)</CardTitle>
              <CardDescription>
                Paired Δ MAE vs. Always Usual:{" "}
                <span className="font-mono text-ink">
                  {bsOverall.delta_mae_vs_always_usual_95ci.estimate} [{bsOverall.delta_mae_vs_always_usual_95ci.ci_low}, {bsOverall.delta_mae_vs_always_usual_95ci.ci_high}]
                </span>
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={maeChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgb(var(--border))" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0.65, 0.8]} tick={{ fill: "rgb(var(--ink-muted))", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: "rgb(var(--surface-subtle) / 0.55)" }}
                    contentStyle={CHART_TOOLTIP_STYLE}
                    itemStyle={{ color: "rgb(var(--ink))" }}
                  />
                  <Bar dataKey="mae" name="Test MAE" radius={[6, 6, 0, 0]} maxBarSize={48}>
                    {maeChartData.map((d) => (
                      <Cell
                        key={d.name}
                        fill={d.winner ? "rgb(var(--trust))" : "rgb(var(--border-strong))"}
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
              <CardTitle>80% Interval Coverage by Price Band</CardTitle>
              <CardDescription>
                Target band: 75%–85% (dashed bounds). Green = inside target; amber = outside target.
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
                  <ReferenceLine y={75} stroke="rgb(var(--amber))" strokeDasharray="4 3" />
                  <ReferenceLine y={85} stroke="rgb(var(--amber))" strokeDasharray="4 3" />
                  <Tooltip
                    cursor={{ fill: "rgb(var(--surface-subtle) / 0.55)" }}
                    formatter={(v: number) => `${v}%`}
                    contentStyle={CHART_TOOLTIP_STYLE}
                    itemStyle={{ color: "rgb(var(--ink))" }}
                  />
                  <Bar dataKey="coverage" name="80% Coverage" radius={[6, 6, 0, 0]} maxBarSize={48}>
                    {bandCovData.map((d) => (
                      <Cell
                        key={d.band}
                        fill={d.inTarget ? "rgb(var(--forecast))" : "rgb(var(--amber))"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Feature Ablations & Top Gain Features */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="overflow-hidden">
          <CardHeader className="border-b border-border/70">
            <div>
              <CardTitle>Feature Ablation Study (tune_es Only)</CardTitle>
              <CardDescription>Winner selected strictly on tune_es without touching test data.</CardDescription>
            </div>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-surface-subtle/45 text-[10.5px] uppercase tracking-[0.06em] text-ink-muted">
                  <th className="py-2.5 pl-5 pr-2 font-semibold">Variant</th>
                  <th className="py-2.5 px-2 font-semibold text-right">Feats</th>
                  <th className="py-2.5 px-2 font-semibold text-right">Pinball</th>
                  <th className="py-2.5 px-2 font-semibold text-right">MAE</th>
                  <th className="py-2.5 pl-2 pr-5 font-semibold text-right">Spearman</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border font-mono tabular">
                {ablations.map((a) => {
                  const isWinner = a.ablation === p3b.model_selection_on_tune_es.selected_ablation;
                  return (
                    <tr
                      key={a.ablation}
                      className={cn(isWinner ? "bg-trust-soft/50" : "hover:bg-surface-subtle/35")}
                    >
                      <td className="py-2.5 pl-5 pr-2 font-sans font-medium text-ink">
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

        <Card>
          <CardHeader className="border-b border-border/70">
            <div>
              <CardTitle>Top 10 P50 Features (Gain Importance)</CardTitle>
              <CardDescription>Zero banned columns (`follower_count`, `like_count`, `crawl_date`).</CardDescription>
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
                  <span className="text-ink-muted shrink-0">{(f.share * 100).toFixed(2)}%</span>
                </div>
                <div className="h-1.5 rounded-full bg-surface-subtle overflow-hidden">
                  <div
                    className={cn(
                      "h-full rounded-full transition-all duration-500",
                      idx < 3 ? "bg-trust" : "bg-forecast"
                    )}
                    style={{ width: `${Math.max(4, (f.share / maxFeatureShare) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Trend Scout & Campaign Auditor Tables */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="overflow-hidden">
          <CardHeader className="border-b border-border/70">
            <div>
              <CardTitle>Trend Scout Comparison (80 Frozen Topics, 5 Dates)</CardTitle>
              <CardDescription>Damped ETS v2 outperformed linear and tree baselines.</CardDescription>
            </div>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-surface-subtle/45 text-[10.5px] uppercase tracking-[0.06em] text-ink-muted">
                  <th className="py-2.5 pl-5 pr-2 font-semibold">Model</th>
                  <th className="py-2.5 px-2 font-semibold text-right">Spearman</th>
                  <th className="py-2.5 px-2 font-semibold text-right">MAE</th>
                  <th className="py-2.5 pl-2 pr-5 font-semibold text-right">Top-10 Hit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border font-mono tabular">
                {Object.entries(trendModels).map(([k, v]: [string, any]) => (
                  <tr key={k} className={cn(k === "damped_ets_v2" ? "bg-trust-soft/50" : "hover:bg-surface-subtle/35")}>
                    <td className="py-2.5 pl-5 pr-2 font-sans font-medium text-ink">
                      {k}
                      {k === "damped_ets_v2" && <Badge tone="trust" className="ml-2">Active</Badge>}
                    </td>
                    <td className="py-2.5 px-2 text-right">
                      {v.mean_spearman === null ? "—" : v.mean_spearman.toFixed(4)}
                    </td>
                    <td className="py-2.5 px-2 text-right">{v.mean_mae_log_growth.toFixed(4)}</td>
                    <td className="py-2.5 pl-2 pr-5 text-right">{(v.mean_top10_hit_rate * 100).toFixed(0)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="overflow-hidden">
          <CardHeader className="border-b border-border/70">
            <div>
              <CardTitle>Campaign Auditor Benchmark (20 Synthetic Draws)</CardTitle>
              <CardDescription>Planted anomalies injected into real creator histories (synthetic benchmark).</CardDescription>
            </div>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-surface-subtle/45 text-[10.5px] uppercase tracking-[0.06em] text-ink-muted">
                  <th className="py-2.5 pl-5 pr-2 font-semibold">Model</th>
                  <th className="py-2.5 px-2 font-semibold text-right">Prec</th>
                  <th className="py-2.5 px-2 font-semibold text-right">F1</th>
                  <th className="py-2.5 px-2 font-semibold text-right">AUC</th>
                  <th className="py-2.5 pl-2 pr-5 font-semibold text-right">Real Flag</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border font-mono tabular">
                {Object.entries(audComp).map(([k, v]: [string, any]) => (
                  <tr key={k} className={cn(k === "auditor_v2_rules_only" ? "bg-trust-soft/50" : "hover:bg-surface-subtle/35")}>
                    <td className="py-2.5 pl-5 pr-2 font-sans font-medium text-ink">
                      {k}
                      {k === "auditor_v2_rules_only" && <Badge tone="trust" className="ml-2">Active</Badge>}
                    </td>
                    <td className="py-2.5 px-2 text-right">{v.mean_precision.toFixed(3)}</td>
                    <td className="py-2.5 px-2 text-right">{v.mean_f1.toFixed(3)}</td>
                    <td className="py-2.5 px-2 text-right">{v.mean_roc_auc.toFixed(3)}</td>
                    <td className="py-2.5 pl-2 pr-5 text-right">{(v.real_unperturbed_flag_rate * 100).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>

      {/* Honest Methodology & Limitations */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle>Honest Disclosures &amp; Known Limitations</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
          <div className="p-3.5 rounded-lg bg-amber-soft/55 border border-amber/25 flex items-start gap-2.5 text-ink leading-relaxed">
            <ShieldAlert className="h-4 w-4 text-amber shrink-0 mt-0.5" />
            <span>
              <strong className="text-amber">Unseen-Creator Coverage Gap:</strong> Phase 3B unseen holdout (62 creators, 1,166 posts) achieved <strong>71.36%</strong> coverage vs. 75–85% target (20.5% below P10), and pure random holdout contains <strong>0 Band 5 mega-creators</strong>.
            </span>
          </div>
          <div className="p-3.5 rounded-lg bg-surface-subtle border border-border flex items-start gap-2.5 text-ink-muted leading-relaxed">
            <Info className="h-4 w-4 text-forecast shrink-0 mt-0.5" />
            <span>
              <strong className="text-ink">Historical Vintage:</strong> YouNiverse ends late 2019 (pre-Shorts), Band 1 (&lt;10K subs) is absent, and no private audience demographics exist. Results validate anti-leakage engineering and planning mechanics.
            </span>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
}
