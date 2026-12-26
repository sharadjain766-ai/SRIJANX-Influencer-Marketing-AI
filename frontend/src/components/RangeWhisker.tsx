import { formatCompactNumber, cn } from "@/lib/format";

/**
 * Refined P10–P50–P90 prediction whisker vs. creator's usual 10-post median.
 */
export function RangeWhisker({
  p10,
  p50,
  p90,
  usual,
  domainMax,
}: {
  p10: number;
  p50: number;
  p90: number;
  usual: number;
  domainMax?: number;
}) {
  const maxVal = Math.max(domainMax ?? 0, p90, usual, 1);
  const pct = (v: number) => Math.max(0, Math.min(100, (v / maxVal) * 100));

  const left = pct(p10);
  const right = pct(p90);
  const mid = pct(p50);
  const uPos = pct(usual);
  const deltaPct = usual > 0 ? ((p50 - usual) / usual) * 100 : 0;
  const positive = deltaPct >= 0;

  return (
    <div className="min-w-[175px] max-w-[260px]">
      <div className="relative h-5 flex items-center">
        <div className="w-full h-[3px] rounded-full bg-surface-subtle" />
        {/* 80% uncertainty band */}
        <div
          className="absolute h-[7px] rounded-full bg-forecast/20 border border-forecast/45"
          style={{ left: `${left}%`, width: `${Math.max(2.5, right - left)}%` }}
          title={`80% Range: ${formatCompactNumber(p10)} – ${formatCompactNumber(p90)}`}
        />
        {/* Usual 10-post median tick */}
        <div
          className="absolute h-3.5 w-[1.5px] rounded-full bg-ink/55"
          style={{ left: `${uPos}%` }}
          title={`Usual (10-post median): ${formatCompactNumber(usual)}`}
        />
        {/* P50 dot */}
        <div
          className="absolute h-2.5 w-2.5 -translate-x-1/2 rounded-full bg-forecast ring-2 ring-surface shadow-sm"
          style={{ left: `${mid}%` }}
          title={`P50 Forecast: ${formatCompactNumber(p50)}`}
        />
      </div>
      <div className="flex items-center justify-between gap-2 text-[10px] font-mono tabular leading-none mt-0.5">
        <span className="text-ink-subtle">{formatCompactNumber(p10)}</span>
        <span className="flex items-center gap-1">
          <span className="font-semibold text-ink">{formatCompactNumber(p50)}</span>
          <span
            className={cn(
              "px-1 py-[1px] rounded text-[9px] font-medium",
              positive ? "bg-trust-soft text-trust" : "bg-amber-soft text-amber"
            )}
          >
            {positive ? "+" : ""}
            {deltaPct.toFixed(0)}%
          </span>
        </span>
        <span className="text-ink-subtle">{formatCompactNumber(p90)}</span>
      </div>
    </div>
  );
}
