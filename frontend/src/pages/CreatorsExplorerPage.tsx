import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Search, ShieldAlert, TrendingUp, Users, X, SlidersHorizontal } from "lucide-react";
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

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [priceBand, setPriceBand] = useState("");
  const [fitTier, setFitTier] = useState("");
  const [riskLevel, setRiskLevel] = useState("");
  const [sortBy, setSortBy] = useState<"default" | "views" | "fit" | "trust" | "price">("default");
  const [selected, setSelected] = useState<CreatorProfile | null>(null);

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
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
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
        description="Inspect real creators scored by Influencer Intel v2, Trend Scout v2, and Campaign Auditor v2. Click any row for rationale, risk signals, and sample 2019 video titles."
        badges={
          <>
            <Badge tone="neutral">{total} matching</Badge>
            <Badge tone="trust">{strongInView} strong fit (shown)</Badge>
            {flaggedInView > 0 && <Badge tone="amber">{flaggedInView} flagged (shown)</Badge>}
          </>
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
            <option value="views">Sort: P50 Views</option>
            <option value="fit">Sort: Fit Score</option>
            <option value="trust">Sort: Trust Score</option>
            <option value="price">Sort: Fee / Post</option>
          </Select>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
          <span className="inline-flex items-center gap-1.5">
            <SlidersHorizontal className="h-3.5 w-3.5 text-ink-subtle" />
            Showing <strong className="text-ink font-mono tabular">{items.length}</strong> of{" "}
            <strong className="text-ink font-mono tabular">{total}</strong> creators
          </span>
          {hasFilters && (
            <button
              type="button"
              onClick={clearFilters}
              className="text-forecast hover:underline font-medium"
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
          <Card className={selected ? "xl:col-span-8 overflow-hidden" : "xl:col-span-12 overflow-hidden"}>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-border bg-surface-subtle/45 text-[10.5px] uppercase tracking-[0.06em] text-ink-muted">
                    <th className="py-2.5 pl-5 pr-3 font-semibold">Creator</th>
                    <th className="py-2.5 px-3 font-semibold">Band / Fee</th>
                    <th className="py-2.5 px-3 font-semibold">Intel v2 (P10–P50–P90)</th>
                    <th className="py-2.5 px-3 font-semibold text-right">Fit</th>
                    <th className="py-2.5 pl-3 pr-5 font-semibold text-right">Trust</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {sortedItems.map((c) => {
                    const isSelected = selected?.channel_id === c.channel_id;
                    return (
                      <tr
                        key={c.channel_id}
                        onClick={() => setSelected(c)}
                        className={cn(
                          "cursor-pointer transition-colors",
                          isSelected ? "bg-forecast-soft/50" : "hover:bg-surface-subtle/45"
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
                                {c.is_unseen_holdout && <Badge tone="forecast">Holdout</Badge>}
                                {c.avoid_flag && <Badge tone="rose">Avoid</Badge>}
                              </div>
                            </div>
                          </div>
                        </td>
                        <td className="py-3 px-3">
                          <div className="font-mono tabular text-ink font-semibold">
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

          <AnimatePresence>
            {selected && (
              <motion.div
                key={selected.channel_id}
                initial={{ opacity: 0, x: 10 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 10 }}
                transition={{ duration: 0.18 }}
                className="xl:col-span-4 xl:sticky xl:top-[72px]"
              >
                <Card className="overflow-hidden border-border-strong">
                  <div className="h-[2px] w-full bg-forecast" />
                  <CardHeader className="border-b border-border/70">
                    <div className="flex items-center gap-3 min-w-0">
                      <CreatorAvatar
                        name={selected.name_cc}
                        flagged={selected.anomaly_flagged || selected.avoid_flag}
                        className="h-10 w-10 text-xs"
                      />
                      <div className="min-w-0">
                        <CardTitle className="truncate text-sm">{selected.name_cc}</CardTitle>
                        <CardDescription className="font-mono text-[10px] truncate">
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
                      <div className="p-2.5 rounded-lg bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">Official Fee</div>
                        <div className="text-sm font-semibold text-ink mt-0.5">
                          {formatINR(selected.price_per_post_inr)}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">Usual Views (10p)</div>
                        <div className="text-sm font-semibold text-ink mt-0.5">
                          {formatCompactNumber(selected.usual_views)}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-forecast-soft/75 border border-forecast/25">
                        <div className="text-[10px] font-sans text-forecast">Intel v2 P50</div>
                        <div className="text-sm font-semibold text-forecast mt-0.5">
                          {formatCompactNumber(selected.pred_views_p50)}
                        </div>
                      </div>
                      <div className="p-2.5 rounded-lg bg-canvas border border-border">
                        <div className="text-[10px] font-sans text-ink-muted">History Span</div>
                        <div className="text-sm font-semibold text-ink mt-0.5">
                          {selected.videos_extracted} vids
                        </div>
                      </div>
                    </div>

                    <div className="p-3 rounded-lg bg-canvas border border-border space-y-1.5">
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-ink-subtle">
                        Forecast Distribution (P10–P50–P90)
                      </div>
                      <RangeWhisker
                        p10={selected.pred_views_p10}
                        p50={selected.pred_views_p50}
                        p90={selected.pred_views_p90}
                        usual={selected.usual_views}
                        domainMax={Math.max(selected.pred_views_p90, selected.usual_views, 1)}
                      />
                    </div>

                    <div>
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-ink-subtle mb-1.5">
                        Brief Fit Assessment ({selected.fit_score}/100 · {selected.fit_tier})
                      </div>
                      <ul className="space-y-1 text-ink-muted leading-snug">
                        {selected.fit_reasons.map((r, i) => (
                          <li key={i} className="flex gap-1.5">
                            <span className="text-trust">•</span>
                            <span>{r}</span>
                          </li>
                        ))}
                      </ul>
                    </div>

                    <div>
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-ink-subtle mb-1.5 flex items-center gap-1">
                        <ShieldAlert className="h-3 w-3" /> Auditor Risk ({selected.risk_level} · trust {selected.trust_score}/100)
                      </div>
                      {selected.anomaly_flags.length === 0 ? (
                        <p className="text-trust font-medium">No anomaly flags triggered.</p>
                      ) : (
                        <div className="p-2.5 rounded-lg bg-amber-soft/65 border border-amber/25 space-y-1 text-amber text-[11px]">
                          {selected.anomaly_flags.map((f, i) => (
                            <div key={i}>• {f}</div>
                          ))}
                        </div>
                      )}
                    </div>

                    {selected.matched_trend_topics.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {selected.matched_trend_topics.map((tp) => (
                          <Badge key={tp} tone="forecast">
                            <TrendingUp className="h-2.5 w-2.5" /> {tp}
                          </Badge>
                        ))}
                      </div>
                    )}

                    <div>
                      <div className="text-[10px] font-semibold uppercase tracking-wider text-ink-subtle mb-1.5">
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
        </div>
      )}
    </motion.div>
  );
}
