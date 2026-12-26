import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Search,
  ShieldAlert,
  TrendingUp,
  Users,
  X,
  SlidersHorizontal,
  LayoutGrid,
  List,
  Youtube,
  Video,
} from "lucide-react";
import { api } from "@/lib/api";
import type { CreatorProfile } from "@/lib/types";
import { bandLabel, cn, formatCompactNumber, formatINR } from "@/lib/format";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  CreatorAvatar,
  EmptyState,
  ErrorState,
  InfoTooltip,
  Input,
  LoadingState,
  MiniGauge,
  PageHeader,
  Select,
} from "@/components/ui";
import { RangeWhisker } from "@/components/RangeWhisker";

export function CreatorsExplorerPage() {
  const [items, setItems] = useState<CreatorProfile[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [priceBand, setPriceBand] = useState("");
  const [fitTier, setFitTier] = useState("");
  const [riskLevel, setRiskLevel] = useState("");
  const [sortBy, setSortBy] = useState<"default" | "views" | "fit" | "trust" | "price" | "cpm">("default");
  const [selected, setSelected] = useState<CreatorProfile | null>(null);

  useEffect(() => {
    if (!selected) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelected(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selected]);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.creators({
        search: search || undefined,
        category: category || undefined,
        price_band: priceBand || undefined,
        fit_tier: fitTier || undefined,
        risk_level: riskLevel || undefined,
        limit: 120,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load creators.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(() => void load(), 180);
    return () => clearTimeout(t);
  }, [search, category, priceBand, fitTier, riskLevel]);

  const sortedItems = useMemo(() => {
    if (sortBy === "default") return items;
    return [...items].sort((a, b) => {
      if (sortBy === "views") return b.pred_views_p50 - a.pred_views_p50;
      if (sortBy === "fit") return b.fit_score - a.fit_score;
      if (sortBy === "trust") return b.trust_score - a.trust_score;
      if (sortBy === "cpm") {
        const cpmA = a.price_per_post_inr / Math.max(1, a.pred_views_p50 / 1000);
        const cpmB = b.price_per_post_inr / Math.max(1, b.pred_views_p50 / 1000);
        return cpmA - cpmB;
      }
      return b.price_per_post_inr - a.price_per_post_inr;
    });
  }, [items, sortBy]);

  const maxViewsDomain = useMemo(
    () => Math.max(...items.slice(0, 50).map((c) => Math.max(c.pred_views_p90, c.usual_views)), 1),
    [items]
  );

  const hasFilters = Boolean(search || category || priceBand || fitTier || riskLevel);

  const clearFilters = () => {
    setSearch("");
    setCategory("");
    setPriceBand("");
    setFitTier("");
    setRiskLevel("");
  };

  const strongInView = items.filter((c) => c.fit_tier === "strong").length;
  const flaggedInView = items.filter((c) => c.anomaly_flagged).length;

  return (
    <motion.div
      initial={{ opacity: 0.92, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-5"
    >
      <PageHeader
        eyebrow={
          <>
            <Users className="h-3.5 w-3.5" />
            YouNiverse Tech &amp; Gaming Catalog
          </>
        }
        title="Influencer Explorer"
        description="Inspect real YouTube creators scored by Influencer Intel v2, Trend Scout v2, and Campaign Auditor v2. Polished initials avatars are used because the historical dataset contains no creator photos."
        badges={
          <>
            <Badge tone="indigo">{total} matching</Badge>
            <Badge tone="trust">{strongInView} strong fit (shown)</Badge>
            {flaggedInView > 0 && <Badge tone="amber">{flaggedInView} flagged (shown)</Badge>}
          </>
        }
        actions={
          <div className="flex items-center p-1 rounded-xl border border-border bg-surface shadow-sm">
            <button
              type="button"
              onClick={() => setViewMode("grid")}
              className={cn(
                "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all",
                viewMode === "grid"
                  ? "brand-gradient text-white shadow-sm"
                  : "text-ink-muted hover:text-ink"
              )}
              aria-label="Card grid view"
            >
              <LayoutGrid className="h-3.5 w-3.5" />
              Cards
            </button>
            <button
              type="button"
              onClick={() => setViewMode("table")}
              className={cn(
                "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all",
                viewMode === "table"
                  ? "brand-gradient text-white shadow-sm"
                  : "text-ink-muted hover:text-ink"
              )}
              aria-label="Table view"
            >
              <List className="h-3.5 w-3.5" />
              Table
            </button>
          </div>
        }
      />

      {/* Filter Bar */}
      <Card className="p-4 space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-2.5">
          <div className="lg:col-span-3 relative">
            <Search className="h-3.5 w-3.5 text-ink-subtle absolute left-3 top-1/2 -translate-y-1/2" />
            <Input
              placeholder="Search name or channel ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-8"
            />
          </div>
          <Select className="lg:col-span-2" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All Categories</option>
            <option value="Gaming">Gaming</option>
            <option value="Science & Technology">Science &amp; Tech</option>
          </Select>
          <Select className="lg:col-span-2" value={priceBand} onChange={(e) => setPriceBand(e.target.value)}>
            <option value="">All Bands (2–5)</option>
            <option value="band_2">Band 2 (₹12K)</option>
            <option value="band_3">Band 3 (₹40K)</option>
            <option value="band_4">Band 4 (₹1.2L)</option>
            <option value="band_5">Band 5 (₹3L)</option>
          </Select>
          <Select className="lg:col-span-2" value={fitTier} onChange={(e) => setFitTier(e.target.value)}>
            <option value="">All Fit Tiers</option>
            <option value="strong">Strong Fit</option>
            <option value="moderate">Moderate Fit</option>
            <option value="weak">Weak Fit</option>
            <option value="avoid_flagged">Avoid Flagged</option>
          </Select>
          <Select className="lg:col-span-1" value={riskLevel} onChange={(e) => setRiskLevel(e.target.value)}>
            <option value="">Risk</option>
            <option value="low">Low</option>
            <option value="moderate">Mod</option>
            <option value="high">High</option>
          </Select>
          <Select
            className="lg:col-span-2"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
          >
            <option value="default">Sort: Fit &amp; Views</option>
            <option value="cpm">Sort: Best CPM ↓</option>
            <option value="views">Sort: P50 Views</option>
            <option value="fit">Sort: Fit Score</option>
            <option value="trust">Sort: Trust Score</option>
            <option value="price">Sort: Fee / Post</option>
          </Select>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
          <span className="inline-flex items-center gap-1.5">
            <SlidersHorizontal className="h-3.5 w-3.5 text-indigo" />
            Showing <strong className="text-ink font-mono tabular">{items.length}</strong> of{" "}
            <strong className="text-ink font-mono tabular">{total}</strong> creators
          </span>
          {hasFilters && (
            <button
              type="button"
              onClick={clearFilters}
              className="text-indigo hover:underline font-semibold"
            >
              Clear all filters
            </button>
          )}
        </div>
      </Card>

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <LoadingState label="Filtering creator catalog..." />
      ) : sortedItems.length === 0 ? (
        <EmptyState
          title="No creators match your filters"
          description="Try widening the category, price band, fit tier, or risk criteria to view eligible YouNiverse creators."
          action={
            <Button variant="secondary" size="sm" onClick={clearFilters}>
              Clear Filters
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* Main Catalog Area */}
          <div className={selected ? "xl:col-span-8" : "xl:col-span-12"}>
            {viewMode === "grid" ? (
              <div
                className={cn(
                  "grid grid-cols-1 sm:grid-cols-2 gap-4",
                  selected ? "lg:grid-cols-2" : "lg:grid-cols-3"
                )}
              >
                {sortedItems.map((c) => {
                  const isSelected = selected?.channel_id === c.channel_id;
                  return (
                    <motion.button
                      key={c.channel_id}
                      type="button"
                      whileHover={{ y: -2 }}
                      transition={{ duration: 0.16 }}
                      onClick={() => setSelected(c)}
                      className={cn(
                        "group text-left rounded-2xl border bg-surface p-4 shadow-card hover:shadow-card-hover transition-all flex flex-col gap-3",
                        isSelected
                          ? "border-indigo ring-2 ring-indigo/20"
                          : "border-border hover:border-indigo/35"
                      )}
                    >
                      {/* Top Header */}
                      <div className="flex items-start justify-between gap-2.5 w-full">
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="relative shrink-0">
                            <CreatorAvatar
                              name={c.name_cc}
                              flagged={c.anomaly_flagged || c.avoid_flag}
                              className="h-11 w-11 text-sm rounded-2xl"
                            />
                            <span
                              className="absolute -bottom-1 -right-1 h-4 w-4 rounded-full bg-surface border border-border flex items-center justify-center shadow-sm"
                              title="YouTube Channel"
                            >
                              <Youtube className="h-2.5 w-2.5 text-rose" />
                            </span>
                          </div>
                          <div className="min-w-0">
                            <div className="text-[13.5px] font-bold font-display text-ink truncate group-hover:text-indigo transition-colors">
                              {c.name_cc}
                            </div>
                            <div className="text-[11px] text-ink-muted flex items-center gap-1.5 mt-0.5 flex-wrap">
                              <span>{c.category_cc === "Science & Technology" ? "Tech" : c.category_cc}</span>
                              <span>·</span>
                              <span className="font-mono tabular">{formatCompactNumber(c.subscribers_cc)} subs</span>
                            </div>
                          </div>
                        </div>
                        <div className="text-right shrink-0">
                          <div className="font-mono tabular text-xs font-bold text-indigo">
                            {formatINR(c.price_per_post_inr, true)}
                          </div>
                          <div className="text-[10px] text-ink-subtle">per post</div>
                        </div>
                      </div>

                      {/* Badges Row */}
                      <div className="flex flex-wrap gap-1.5">
                        <Badge tone="neutral">{bandLabel(c.price_band).split(" ")[0]}</Badge>
                        <Badge
                          tone={
                            c.avoid_flag
                              ? "rose"
                              : c.fit_tier === "strong"
                              ? "trust"
                              : c.fit_tier === "moderate"
                              ? "forecast"
                              : "neutral"
                          }
                        >
                          {c.avoid_flag ? "Avoid" : `${c.fit_tier} fit`}
                        </Badge>
                        {c.anomaly_flagged && <Badge tone="amber">Flagged</Badge>}
                        {c.is_unseen_holdout && <Badge tone="violet">Holdout</Badge>}
                      </div>

                      {/* Forecast Whisker */}
                      <div className="p-2.5 rounded-xl bg-canvas/75 border border-border/80 w-full space-y-1">
                        <div className="flex items-center justify-between text-[10px] text-ink-subtle">
                          <span className="font-semibold uppercase tracking-wider">Forecast / Post</span>
                          <span className="font-mono">Usual: {formatCompactNumber(c.usual_views)}</span>
                        </div>
                        <RangeWhisker
                          p10={c.pred_views_p10}
                          p50={c.pred_views_p50}
                          p90={c.pred_views_p90}
                          usual={c.usual_views}
                          domainMax={Math.max(c.pred_views_p90, c.usual_views, 1)}
                          compact
                        />
                      </div>

                      {/* Metrics Footer */}
                      <div className="grid grid-cols-2 gap-3 pt-1 mt-auto w-full text-[11px]">
                        <div className="flex items-center justify-between">
                          <span className="text-ink-muted font-medium">Fit</span>
                          <MiniGauge
                            value={c.fit_score}
                            tone={c.avoid_flag ? "rose" : c.fit_tier === "strong" ? "trust" : "forecast"}
                          />
                        </div>
                        <div className="flex items-center justify-between">
                          <span className="text-ink-muted font-medium">Trust</span>
                          <MiniGauge
                            value={c.trust_score}
                            tone={c.risk_level === "high" ? "rose" : c.anomaly_flagged ? "amber" : "trust"}
                          />
                        </div>
                      </div>
                    </motion.button>
                  );
                })}
              </div>
            ) : (
              <Card className="overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-border bg-surface-subtle/50 text-[10.5px] uppercase tracking-[0.06em] text-ink-muted">
                        <th className="py-2.5 pl-5 pr-3 font-bold">Creator</th>
                        <th className="py-2.5 px-3 font-bold">Band / Fee</th>
                        <th className="py-2.5 px-3 font-bold">
                          Intel v2 (P10–P50–P90)
                          <InfoTooltip text="Predicted views range for the next post: P10 (low), P50 (median), P90 (high)." className="ml-1" />
                        </th>
                        <th className="py-2.5 px-3 font-bold text-right">Fit</th>
                        <th className="py-2.5 pl-3 pr-5 font-bold text-right">Trust</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border/80">
                      {sortedItems.map((c) => {
                        const isSelected = selected?.channel_id === c.channel_id;
                        return (
                          <tr
                            key={c.channel_id}
                            onClick={() => setSelected(c)}
                            className={cn(
                              "cursor-pointer transition-colors",
                              isSelected ? "bg-indigo-soft/50" : "hover:bg-surface-subtle/45"
                            )}
                          >
                            <td className="py-3 pl-5 pr-3">
                              <div className="flex items-center gap-2.5">
                                <CreatorAvatar name={c.name_cc} flagged={c.anomaly_flagged || c.avoid_flag} />
                                <div className="min-w-0">
                                  <div className="font-semibold text-ink truncate max-w-[175px]">
                                    {c.name_cc}
                                  </div>
                                  <div className="text-[10.5px] text-ink-muted flex items-center gap-1.5 flex-wrap">
                                    <span>{c.category_cc === "Science & Technology" ? "Tech" : c.category_cc}</span>
                                    {c.is_unseen_holdout && <Badge tone="violet">Holdout</Badge>}
                                    {c.avoid_flag && <Badge tone="rose">Avoid</Badge>}
                                  </div>
                                </div>
                              </div>
                            </td>
                            <td className="py-3 px-3">
                              <div className="font-mono tabular text-ink font-bold">
                                {formatINR(c.price_per_post_inr, true)}/p
                              </div>
                              <div className="text-[10.5px] text-ink-muted">
                                {bandLabel(c.price_band).split(" ")[0]} · {formatCompactNumber(c.subscribers_cc)} subs
                              </div>
                            </td>
                            <td className="py-3 px-3">
                              <RangeWhisker
                                p10={c.pred_views_p10}
                                p50={c.pred_views_p50}
                                p90={c.pred_views_p90}
                                usual={c.usual_views}
                                domainMax={maxViewsDomain}
                              />
                            </td>
                            <td className="py-3 px-3">
                              <MiniGauge
                                value={c.fit_score}
                                tone={c.avoid_flag ? "rose" : c.fit_tier === "strong" ? "trust" : "forecast"}
                              />
                            </td>
                            <td className="py-3 pl-3 pr-5">
                              <MiniGauge
                                value={c.trust_score}
                                tone={c.risk_level === "high" ? "rose" : c.anomaly_flagged ? "amber" : "trust"}
                              />
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}
          </div>

          {/* Desktop Sticky Inspector Panel */}
          <AnimatePresence>
            {selected && (
              <motion.div
                key={selected.channel_id}
                initial={{ opacity: 0, x: 12 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 12 }}
                transition={{ duration: 0.18 }}
                className="hidden xl:block xl:col-span-4 xl:sticky xl:top-[80px]"
              >
                <Card className="overflow-hidden border-indigo/30 shadow-elevated">
                  <div className="h-1 w-full bg-gradient-to-r from-forecast via-indigo to-violet" />
                  <CardHeader className="border-b border-border/70">
                    <div className="flex items-center gap-3 min-w-0">
                      <CreatorAvatar
                        name={selected.name_cc}
                        flagged={selected.anomaly_flagged || selected.avoid_flag}
                        className="h-11 w-11 text-sm rounded-2xl"
                      />
                      <div className="min-w-0">
                        <CardTitle className="truncate text-sm">{selected.name_cc}</CardTitle>
                        <CardDescription className="font-mono text-[10px] truncate flex items-center gap-1">
                          <Youtube className="h-3 w-3 text-rose shrink-0" />
                          {selected.channel_id}
                        </CardDescription>
                      </div>
                    </div>
                    <Button variant="ghost" size="sm" onClick={() => setSelected(null)} aria-label="Close creator detail">
                      <X className="h-4 w-4" />
                    </Button>
                  </CardHeader>
                  <CardContent className="pt-4 space-y-4 text-xs">
                    <div className="grid grid-cols-2 gap-2.5 font-mono tabular">
                      <div className="p-3 rounded-xl bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">Official Fee</div>
                        <div className="text-sm font-bold text-indigo mt-0.5">
                          {formatINR(selected.price_per_post_inr)}
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">Usual Views (10p)</div>
                        <div className="text-sm font-bold text-ink mt-0.5">
                          {formatCompactNumber(selected.usual_views)}
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-forecast-soft/80 border border-forecast/25">
                        <div className="text-[10px] font-sans text-forecast font-semibold">Intel v2 P50</div>
                        <div className="text-sm font-bold text-forecast mt-0.5">
                          {formatCompactNumber(selected.pred_views_p50)}
                        </div>
                      </div>
                      <div className="p-3 rounded-xl bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">History Extracted</div>
                        <div className="text-sm font-bold text-ink mt-0.5 flex items-center gap-1">
                          <Video className="h-3.5 w-3.5 text-ink-subtle" />
                          {selected.videos_extracted} vids
                        </div>
                      </div>
                    </div>

                    <div className="p-3.5 rounded-xl bg-gradient-to-br from-indigo-soft/45 to-violet-soft/30 border border-indigo/15 space-y-2">
                      <div className="text-[10px] font-bold uppercase tracking-wider text-indigo">
                        Forecast Distribution (P10–P50–P90)
                      </div>
                      <RangeWhisker
                        p10={selected.pred_views_p10}
                        p50={selected.pred_views_p50}
                        p90={selected.pred_views_p90}
                        usual={selected.usual_views}
                        domainMax={Math.max(selected.pred_views_p90, selected.usual_views, 1)}
                        compact
                      />
                    </div>

                    <div>
                      <div className="text-[10px] font-bold uppercase tracking-wider text-ink-subtle mb-1.5">
                        Brief Fit Assessment ({selected.fit_score}/100 · {selected.fit_tier})
                      </div>
                      <ul className="space-y-1 text-ink-muted leading-snug">
                        {selected.fit_reasons.map((r, i) => (
                          <li key={i} className="flex gap-1.5">
                            <span className="text-trust font-bold">•</span>
                            <span>{r}</span>
                          </li>
                        ))}
                      </ul>
                    </div>

                    <div>
                      <div className="text-[10px] font-bold uppercase tracking-wider text-ink-subtle mb-1.5 flex items-center gap-1">
                        <ShieldAlert className="h-3 w-3" /> Auditor Risk ({selected.risk_level} · trust {selected.trust_score}/100)
                      </div>
                      {selected.anomaly_flags.length === 0 ? (
                        <p className="text-trust font-semibold">No anomaly flags triggered.</p>
                      ) : (
                        <div className="p-3 rounded-xl bg-amber-soft/75 border border-amber/25 space-y-1 text-amber text-[11px] font-medium">
                          {selected.anomaly_flags.map((f, i) => (
                            <div key={i}>• {f}</div>
                          ))}
                        </div>
                      )}
                    </div>

                    {selected.matched_trend_topics.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {selected.matched_trend_topics.map((tp) => (
                          <Badge key={tp} tone="indigo">
                            <TrendingUp className="h-2.5 w-2.5" /> {tp}
                          </Badge>
                        ))}
                      </div>
                    )}

                    <div>
                      <div className="text-[10px] font-bold uppercase tracking-wider text-ink-subtle mb-1.5">
                        Recent Public Titles (2019)
                      </div>
                      <ul className="space-y-1 text-ink-muted text-[11px]">
                        {selected.recent_sample_titles.map((t, i) => (
                          <li key={i} className="truncate">"{t}"</li>
                        ))}
                      </ul>
                    </div>
                  </CardContent>
                </Card>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Mobile / Tablet Slide-Over Detail Drawer */}
          <AnimatePresence>
            {selected && (
              <div className="xl:hidden fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Creator detail">
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="fixed inset-0 bg-ink/45 backdrop-blur-[2px]"
                  onClick={() => setSelected(null)}
                />
                <motion.div
                  initial={{ x: "100%" }}
                  animate={{ x: 0 }}
                  exit={{ x: "100%" }}
                  transition={{ type: "spring", stiffness: 360, damping: 36 }}
                  className="relative w-full max-w-md h-full bg-surface border-l border-border shadow-elevated overflow-y-auto"
                >
                  <div className="h-1 w-full bg-gradient-to-r from-forecast via-indigo to-violet" />
                  <div className="sticky top-0 z-10 bg-surface/95 backdrop-blur-sm border-b border-border px-5 py-4 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <CreatorAvatar
                        name={selected.name_cc}
                        flagged={selected.anomaly_flagged || selected.avoid_flag}
                        className="h-10 w-10 text-sm rounded-xl"
                      />
                      <div className="min-w-0">
                        <div className="text-sm font-bold font-display text-ink truncate">{selected.name_cc}</div>
                        <div className="text-[10.5px] font-mono text-ink-muted truncate">{selected.channel_id}</div>
                      </div>
                    </div>
                    <Button variant="ghost" size="sm" onClick={() => setSelected(null)} aria-label="Close creator detail">
                      <X className="h-4 w-4" />
                    </Button>
                  </div>
                  <div className="p-5 space-y-4 text-xs">
                    <div className="grid grid-cols-2 gap-2.5 font-mono tabular">
                      <div className="p-3 rounded-xl bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">Official Fee</div>
                        <div className="text-sm font-bold text-indigo mt-0.5">{formatINR(selected.price_per_post_inr)}</div>
                      </div>
                      <div className="p-3 rounded-xl bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">Usual Views</div>
                        <div className="text-sm font-bold text-ink mt-0.5">{formatCompactNumber(selected.usual_views)}</div>
                      </div>
                      <div className="p-3 rounded-xl bg-forecast-soft/80 border border-forecast/25">
                        <div className="text-[10px] font-sans text-forecast font-semibold">Intel v2 P50</div>
                        <div className="text-sm font-bold text-forecast mt-0.5">{formatCompactNumber(selected.pred_views_p50)}</div>
                      </div>
                      <div className="p-3 rounded-xl bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">Est. CPM (P50)</div>
                        <div className="text-sm font-bold text-trust mt-0.5">
                          ₹{(selected.price_per_post_inr / Math.max(1, selected.pred_views_p50 / 1000)).toFixed(0)}
                        </div>
                      </div>
                    </div>
                    <div className="p-3.5 rounded-xl bg-gradient-to-br from-indigo-soft/45 to-violet-soft/30 border border-indigo/15 space-y-2">
                      <div className="text-[10px] font-bold uppercase tracking-wider text-indigo">
                        Forecast Range (P10–P50–P90)
                      </div>
                      <RangeWhisker
                        p10={selected.pred_views_p10}
                        p50={selected.pred_views_p50}
                        p90={selected.pred_views_p90}
                        usual={selected.usual_views}
                        domainMax={Math.max(selected.pred_views_p90, selected.usual_views, 1)}
                        compact
                      />
                    </div>
                    <div>
                      <div className="text-[10px] font-bold uppercase tracking-wider text-ink-subtle mb-1.5">
                        Brief Fit ({selected.fit_score}/100 · {selected.fit_tier})
                      </div>
                      <ul className="space-y-1 text-ink-muted leading-snug">
                        {selected.fit_reasons.map((r, i) => (
                          <li key={i} className="flex gap-1.5">
                            <span className="text-trust font-bold">•</span>
                            <span>{r}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <div className="text-[10px] font-bold uppercase tracking-wider text-ink-subtle mb-1.5">
                        Auditor Risk ({selected.risk_level} · trust {selected.trust_score}/100)
                      </div>
                      {selected.anomaly_flags.length === 0 ? (
                        <p className="text-trust font-semibold">No anomaly flags triggered.</p>
                      ) : (
                        <div className="p-3 rounded-xl bg-amber-soft/75 border border-amber/25 space-y-1 text-amber text-[11px] font-medium">
                          {selected.anomaly_flags.map((f, i) => (
                            <div key={i}>• {f}</div>
                          ))}
                        </div>
                      )}
                    </div>
                    <div>
                      <div className="text-[10px] font-bold uppercase tracking-wider text-ink-subtle mb-1.5">
                        Recent Public Titles (2019)
                      </div>
                      <ul className="space-y-1 text-ink-muted text-[11px]">
                        {selected.recent_sample_titles.map((t, i) => (
                          <li key={i} className="truncate">"{t}"</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </motion.div>
              </div>
            )}
          </AnimatePresence>
        </div>
      )}
    </motion.div>
  );
}
