import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  History,
  PlusCircle,
  Wallet,
  Layers,
} from "lucide-react";
import { api } from "@/lib/api";
import type { Campaign, PlanSummaryItem } from "@/lib/types";
import { cn, formatCompactNumber, formatDateTime, formatINR } from "@/lib/format";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatTile,
} from "@/components/ui";

export function CampaignHistoryPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [plansByCampaign, setPlansByCampaign] = useState<Record<number, PlanSummaryItem[]>>({});
  const [expanded, setExpanded] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const camps = await api.listCampaigns();
      setCampaigns(camps);
      const map: Record<number, PlanSummaryItem[]> = {};
      await Promise.all(
        camps.map(async (c) => {
          map[c.id] = await api.listCampaignPlans(c.id);
        })
      );
      setPlansByCampaign(map);
      if (camps.length > 0) setExpanded(camps[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load campaign history.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  if (loading) return <LoadingState label="Loading campaign history & revisions..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const totalRevisions = Object.values(plansByCampaign).reduce((acc, list) => acc + list.length, 0);
  const approvedCampaigns = campaigns.filter((c) => c.latest_plan_status === "approved").length;
  const cumulativeBudget = campaigns.reduce((acc, c) => acc + c.budget_inr, 0);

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
            <History className="h-3.5 w-3.5" />
            Immutable SQLite Revision Ledger
          </>
        }
        title="Campaign History"
        description="Audit trail of every persisted campaign, immutable plan revision, edit instruction, and exact human approval."
        actions={
          <Link to="/app/campaigns/new">
            <Button variant="primary">
              <PlusCircle className="h-4 w-4" />
              New Campaign
            </Button>
          </Link>
        }
      />

      {campaigns.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatTile
            label="Campaigns"
            value={String(campaigns.length)}
            hint="Persisted briefs"
            icon={<History className="h-4 w-4" />}
          />
          <StatTile
            label="Total Revisions"
            value={String(totalRevisions)}
            hint="Immutable solved plans"
            icon={<Layers className="h-4 w-4" />}
            tone="forecast"
          />
          <StatTile
            label="Approved"
            value={String(approvedCampaigns)}
            hint={`${campaigns.length - approvedCampaigns} pending or draft`}
            icon={<CheckCircle2 className="h-4 w-4" />}
            tone="trust"
          />
          <StatTile
            label="Cumulative Budget"
            value={formatINR(cumulativeBudget, true)}
            hint="Across all campaigns"
            icon={<Wallet className="h-4 w-4" />}
          />
        </div>
      )}

      {campaigns.length === 0 ? (
        <EmptyState
          title="No persisted campaigns yet"
          description="Create a campaign in the wizard to start tracking versioned plans and approval records in SQLite."
          action={
            <Link to="/app/campaigns/new">
              <Button variant="primary">
                <PlusCircle className="h-4 w-4" />
                Create Campaign
              </Button>
            </Link>
          }
        />
      ) : (
        <div className="space-y-3">
          {campaigns.map((c) => {
            const revs = plansByCampaign[c.id] ?? [];
            const isOpen = expanded === c.id;
            const isApproved = c.latest_plan_status === "approved";
            return (
              <Card key={c.id} className="overflow-hidden">
                <button
                  type="button"
                  onClick={() => setExpanded(isOpen ? null : c.id)}
                  className="w-full px-5 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-left hover:bg-surface-subtle/40 transition-colors"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      {isOpen ? (
                        <ChevronUp className="h-4 w-4 text-ink-subtle shrink-0" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-ink-subtle shrink-0" />
                      )}
                      <span className="text-[14px] font-semibold text-ink truncate">{c.name}</span>
                      <Badge tone={isApproved ? "trust" : c.latest_plan_status ? "amber" : "neutral"}>
                        {isApproved
                          ? `Approved v${c.latest_revision}`
                          : c.latest_plan_status === "pending_approval"
                          ? `Pending v${c.latest_revision}`
                          : "Draft"}
                      </Badge>
                    </div>
                    <div className="mt-1 pl-6 text-xs text-ink-muted flex flex-wrap items-center gap-3">
                      <span className="font-mono tabular text-ink font-semibold">{formatINR(c.budget_inr)}</span>
                      <span>{c.brand}</span>
                      <span className="capitalize">{c.risk_tolerance} risk</span>
                      <span>{revs.length} revision{revs.length === 1 ? "" : "s"}</span>
                      <span>{formatDateTime(c.created_at)}</span>
                    </div>
                  </div>
                  <span className="text-xs font-medium text-forecast shrink-0 pl-6 sm:pl-0">
                    {isOpen ? "Hide revisions" : "Show revisions"}
                  </span>
                </button>

                <AnimatePresence initial={false}>
                  {isOpen && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ duration: 0.2 }}
                      className="overflow-hidden border-t border-border bg-canvas/55"
                    >
                      <div className="px-5 py-4">
                        {revs.length === 0 ? (
                          <p className="text-xs text-ink-muted">No plans generated yet for this campaign.</p>
                        ) : (
                          <div className="relative pl-5 space-y-3 before:absolute before:left-[7px] before:top-2 before:bottom-2 before:w-px before:bg-border-strong/70">
                            {revs.map((r) => {
                              const revApproved = r.status === "approved";
                              return (
                                <div
                                  key={r.id}
                                  className="relative rounded-xl border border-border bg-surface p-3.5 flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs hover:border-border-strong transition-colors"
                                >
                                  <span
                                    className={cn(
                                      "absolute -left-[18px] top-4 h-2.5 w-2.5 rounded-full ring-2 ring-canvas",
                                      revApproved ? "bg-trust" : "bg-amber"
                                    )}
                                  />
                                  <div className="space-y-1 min-w-0">
                                    <div className="flex items-center gap-2 flex-wrap">
                                      <span className="font-mono tabular font-semibold text-ink">
                                        Revision v{r.revision}
                                      </span>
                                      <Badge tone={revApproved ? "trust" : "amber"}>
                                        {revApproved ? (
                                          <CheckCircle2 className="h-3 w-3" />
                                        ) : (
                                          <Clock className="h-3 w-3" />
                                        )}
                                        {revApproved
                                          ? `Approved by ${r.approved_by}`
                                          : "Pending Approval"}
                                      </Badge>
                                      <span className="text-[11px] text-ink-subtle">
                                        {formatDateTime(r.created_at)}
                                      </span>
                                    </div>
                                    <div className="text-ink-muted flex flex-wrap gap-3 font-mono tabular text-[11.5px]">
                                      <span>Spend: <strong className="text-ink">{formatINR(r.total_spend_inr)}</strong></span>
                                      <span>{r.creator_count} creators / {r.total_posts} posts</span>
                                      <span>P50: <strong className="text-forecast">{formatCompactNumber(r.expected_views_p50)}</strong></span>
                                    </div>
                                    {r.edit_instruction && (
                                      <div className="text-[11px] text-ink-muted italic truncate max-w-xl">
                                        Edit: "{r.edit_instruction}"
                                      </div>
                                    )}
                                  </div>

                                  <Link
                                    to={`/app/plans/${r.id}`}
                                    className="inline-flex items-center gap-1 font-medium text-forecast hover:underline shrink-0"
                                  >
                                    Inspect v{r.revision}
                                    <ArrowRight className="h-3.5 w-3.5" />
                                  </Link>
                                </div>
                              );
                            })}
                          </div>
                        )}
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </Card>
            );
          })}
        </div>
      )}
    </motion.div>
  );
}
