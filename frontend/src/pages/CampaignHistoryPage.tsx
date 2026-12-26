import { useEffect, useMemo, useState } from "react";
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
  Search,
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
  Input,
  LoadingState,
  PageHeader,
  Select,
  StatTile,
} from "@/components/ui";

export function CampaignHistoryPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [plansByCampaign, setPlansByCampaign] = useState<Record<number, PlanSummaryItem[]>>({});
  const [expanded, setExpanded] = useState<number | null>(null);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | "approved" | "pending" | "draft">("all");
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

  const filteredCampaigns = useMemo(() => {
    const q = query.trim().toLowerCase();
    return campaigns.filter((c) => {
      if (statusFilter === "approved" && c.latest_plan_status !== "approved") return false;
      if (statusFilter === "pending" && c.latest_plan_status !== "pending_approval") return false;
      if (statusFilter === "draft" && c.latest_plan_status !== null) return false;
      if (q && !c.name.toLowerCase().includes(q) && !c.brand.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [campaigns, query, statusFilter]);

  if (loading) return <LoadingState label="Loading campaign history & revisions..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  const totalRevisions = Object.values(plansByCampaign).reduce((acc, list) => acc + list.length, 0);
  const approvedCampaigns = campaigns.filter((c) => c.latest_plan_status === "approved").length;
  const cumulativeBudget = campaigns.reduce((acc, c) => acc + c.budget_inr, 0);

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
            <History className="h-3.5 w-3.5" />
            Immutable SQLite Revision Ledger
          </>
        }
        title="Campaign History"
        description="Complete audit trail of every persisted campaign, immutable plan revision, plain-language edit instruction, and exact human approval."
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
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatTile
              label="Campaigns"
              value={String(campaigns.length)}
              hint="Persisted briefs"
              icon={<History className="h-4 w-4" />}
              tone="indigo"
            />
            <StatTile
              label="Total Revisions"
              value={String(totalRevisions)}
              hint="Immutable solved plans"
              icon={<Layers className="h-4 w-4" />}
              tone="violet"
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
              tone="forecast"
            />
          </div>

          <Card className="p-3.5 flex flex-col sm:flex-row sm:items-center gap-3">
            <div className="relative flex-1">
              <Search className="h-3.5 w-3.5 text-ink-subtle absolute left-3 top-1/2 -translate-y-1/2" />
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search campaigns by name or brand..."
                className="pl-8"
              />
            </div>
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as typeof statusFilter)}
              className="sm:w-44"
            >
              <option value="all">All Statuses</option>
              <option value="approved">Approved</option>
              <option value="pending">Pending Approval</option>
              <option value="draft">Draft</option>
            </Select>
          </Card>
        </>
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
      ) : filteredCampaigns.length === 0 ? (
        <EmptyState
          title="No matching campaigns"
          description="Adjust your search query or status filter to view persisted campaigns."
          action={
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setQuery("");
                setStatusFilter("all");
              }}
            >
              Reset Filters
            </Button>
          }
        />
      ) : (
        <div className="space-y-3">
          {filteredCampaigns.map((c) => {
            const revs = plansByCampaign[c.id] ?? [];
            const isOpen = expanded === c.id;
            const isApproved = c.latest_plan_status === "approved";
            return (
              <Card
                key={c.id}
                className={cn(
                  "overflow-hidden transition-all border-l-4",
                  isApproved
                    ? "border-l-trust"
                    : c.latest_plan_status
                    ? "border-l-amber"
                    : "border-l-border-strong",
                  isOpen && "border-indigo/30 shadow-card-hover"
                )}
              >
                <div className="w-full px-5 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-indigo-soft/20 transition-colors">
                  <button
                    type="button"
                    onClick={() => setExpanded(isOpen ? null : c.id)}
                    className="flex-1 min-w-0 text-left"
                  >
                    <div className="flex items-center gap-2 flex-wrap">
                      {isOpen ? (
                        <ChevronUp className="h-4 w-4 text-indigo shrink-0" />
                      ) : (
                        <ChevronDown className="h-4 w-4 text-ink-subtle shrink-0" />
                      )}
                      <span className="text-[14.5px] font-bold font-display text-ink truncate">
                        {c.name}
                      </span>
                      <Badge tone={isApproved ? "trust" : c.latest_plan_status ? "amber" : "neutral"}>
                        {isApproved ? (
                          <CheckCircle2 className="h-3 w-3" />
                        ) : c.latest_plan_status ? (
                          <Clock className="h-3 w-3" />
                        ) : null}
                        {isApproved
                          ? `Approved v${c.latest_revision}`
                          : c.latest_plan_status === "pending_approval"
                          ? `Pending v${c.latest_revision}`
                          : "Draft"}
                      </Badge>
                    </div>
                    <div className="mt-1.5 pl-6 text-xs text-ink-muted flex flex-wrap items-center gap-3">
                      <span className="font-mono tabular text-indigo font-bold">{formatINR(c.budget_inr)}</span>
                      <span className="font-medium text-ink">{c.brand}</span>
                      <span className="capitalize">{c.risk_tolerance} risk</span>
                      <Badge tone="indigo">{revs.length} rev{revs.length === 1 ? "" : "s"}</Badge>
                      <span>{formatDateTime(c.created_at)}</span>
                    </div>
                  </button>
                  <div className="flex items-center gap-2.5 shrink-0 pl-6 sm:pl-0">
                    {c.latest_plan_id && (
                      <Link
                        to={`/app/plans/${c.latest_plan_id}`}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-indigo-soft text-indigo text-xs font-semibold hover:bg-indigo hover:text-white transition-colors"
                      >
                        Open v{c.latest_revision}
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    )}
                    <button
                      type="button"
                      onClick={() => setExpanded(isOpen ? null : c.id)}
                      className="text-xs font-semibold text-ink-muted hover:text-indigo transition-colors"
                    >
                      {isOpen ? "Hide" : "Timeline"}
                    </button>
                  </div>
                </div>

                <AnimatePresence initial={false}>
                  {isOpen && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: "auto" }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ duration: 0.2 }}
                      className="overflow-hidden border-t border-border/80 bg-gradient-to-br from-canvas via-canvas to-indigo-soft/20"
                    >
                      <div className="px-5 py-4">
                        {revs.length === 0 ? (
                          <p className="text-xs text-ink-muted">No plans generated yet for this campaign.</p>
                        ) : (
                          <div className="relative pl-6 space-y-3 before:absolute before:left-[8px] before:top-2 before:bottom-2 before:w-[2px] before:rounded-full before:bg-gradient-to-b before:from-indigo/50 before:via-violet/40 before:to-trust/50">
                            {revs.map((r) => {
                              const revApproved = r.status === "approved";
                              return (
                                <div
                                  key={r.id}
                                  className="relative rounded-2xl border border-border bg-surface p-4 flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs shadow-sm hover:border-indigo/30 transition-colors"
                                >
                                  <span
                                    className={cn(
                                      "absolute -left-[22px] top-4 h-3.5 w-3.5 rounded-full ring-4 ring-canvas shadow-sm",
                                      revApproved ? "bg-trust" : "bg-amber"
                                    )}
                                  />
                                  <div className="space-y-1.5 min-w-0">
                                    <div className="flex items-center gap-2 flex-wrap">
                                      <span className="font-mono tabular font-bold text-indigo">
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
                                    <div className="text-ink-muted flex flex-wrap gap-4 font-mono tabular text-[11.5px]">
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
                                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-indigo-soft text-indigo font-semibold hover:bg-indigo hover:text-white transition-colors shrink-0"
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
