import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Sparkles,
  ShieldCheck,
  RotateCcw,
  SlidersHorizontal,
  Lock,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type { RiskTolerance } from "@/lib/types";
import { cn, formatINR } from "@/lib/format";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  PageHeader,
  Select,
  Textarea,
} from "@/components/ui";

const PRESET = {
  name: "Budget Gaming Headset Launch",
  brand: "Budget gaming headset",
  goal: "Launch awareness",
  audience_and_topics: "Students; gaming, technology reviews",
  avoid_content: "Violent or adult content",
  brief_text:
    "Launch an affordable wired gaming headset for college students. Prioritize credible tech & gaming reviewers while avoiding adult or overly violent content.",
  budget_inr: 1_000_000,
  risk_tolerance: "balanced" as RiskTolerance,
};

const RISK_OPTIONS = [
  { id: "conservative", label: "Conservative", desc: "Heavy risk penalty + P10 downside weight" },
  { id: "balanced", label: "Balanced", desc: "Balances P50 views, fit & trust" },
  { id: "growth", label: "Growth", desc: "Prioritizes maximum upside reach" },
] as const;

export function CampaignWizardPage() {
  const navigate = useNavigate();
  const [step, setStep] = useState(1);

  const [name, setName] = useState(PRESET.name);
  const [brand, setBrand] = useState(PRESET.brand);
  const [goal, setGoal] = useState(PRESET.goal);
  const [audience, setAudience] = useState(PRESET.audience_and_topics);
  const [avoid, setAvoid] = useState(PRESET.avoid_content);
  const [briefText, setBriefText] = useState(PRESET.brief_text);

  const [budget, setBudget] = useState(PRESET.budget_inr);
  const [riskTolerance, setRiskTolerance] = useState<RiskTolerance>("balanced");
  const [excludeFlagged, setExcludeFlagged] = useState(false);
  const [maxMega, setMaxMega] = useState(2);
  const [minCreators, setMinCreators] = useState(4);
  const [maxPosts, setMaxPosts] = useState(3);
  const [categoryPref, setCategoryPref] = useState<"both" | "Gaming" | "Science & Technology">("both");

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const step1Valid = name.trim().length >= 2 && brand.trim().length >= 2 && goal.trim().length >= 2;
  const step2Valid =
    budget >= 48_000 &&
    minCreators >= 4 &&
    maxMega >= 0 &&
    maxMega <= 2 &&
    maxPosts >= 1 &&
    maxPosts <= 3;

  const perCreatorCap = Math.floor(Math.max(0, budget) * 0.35);

  const resetPreset = () => {
    setName(PRESET.name);
    setBrand(PRESET.brand);
    setGoal(PRESET.goal);
    setAudience(PRESET.audience_and_topics);
    setAvoid(PRESET.avoid_content);
    setBriefText(PRESET.brief_text);
    setBudget(PRESET.budget_inr);
    setRiskTolerance("balanced");
    setExcludeFlagged(false);
    setMaxMega(2);
    setMinCreators(4);
    setMaxPosts(3);
    setCategoryPref("both");
    setError(null);
  };

  const handleSubmit = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const campaign = await api.createCampaign({
        name: name.trim(),
        brand: brand.trim(),
        goal: goal.trim(),
        audience_and_topics: audience.trim(),
        avoid_content: avoid.trim(),
        brief_text: briefText.trim(),
        budget_inr: budget,
        risk_tolerance: riskTolerance,
        min_creators: minCreators,
        max_mega_creators: maxMega,
        max_posts_per_creator: maxPosts,
        max_budget_share: 0.35,
      });
      const plan = await api.generatePlan(campaign.id, {
        exclude_flagged_anomalies: excludeFlagged,
        preferred_categories: categoryPref === "both" ? [] : [categoryPref],
        risk_tolerance: riskTolerance,
      });
      navigate(`/app/plans/${plan.id}`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
          ? err.message
          : "Could not generate campaign plan."
      );
    } finally {
      setSubmitting(false);
    }
  };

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
            <SlidersHorizontal className="h-3.5 w-3.5" />
            HiGHS MILP Campaign Setup
          </>
        }
        title="Campaign Creation Wizard"
        description="Pre-filled with the official EnCode 2027 Tech & Gaming sample brief. Every generated revision starts pending explicit human approval."
        actions={
          <Button variant="secondary" size="sm" onClick={resetPreset}>
            <RotateCcw className="h-3.5 w-3.5" />
            Reset Official Preset
          </Button>
        }
      />

      {/* Stepper */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { n: 1, title: "Brief & Guardrails", sub: "Goal, audience & avoid rules" },
          { n: 2, title: "Budget & Rules", sub: "INR ceiling, risk & caps" },
          { n: 3, title: "Review & Optimize", sub: "Verify & solve revision v1" },
        ].map((s) => {
          const active = step === s.n;
          const done = step > s.n;
          return (
            <button
              key={s.n}
              type="button"
              onClick={() => (s.n < step || (s.n === 2 && step1Valid) || (s.n === 3 && step1Valid && step2Valid)) && setStep(s.n)}
              className={cn(
                "relative overflow-hidden p-3.5 rounded-xl border text-left transition-all",
                active
                  ? "border-border-strong bg-surface shadow-sm"
                  : done
                  ? "border-trust/30 bg-trust-soft/45 hover:bg-trust-soft/70"
                  : "border-border bg-surface/50 opacity-75"
              )}
            >
              <div
                className={cn(
                  "absolute inset-x-0 top-0 h-[2px]",
                  active ? "bg-ink" : done ? "bg-trust" : "bg-transparent"
                )}
              />
              <div className="flex items-center justify-between gap-2">
                <span className="text-[10.5px] font-mono uppercase tracking-wider text-ink-muted">
                  Step 0{s.n}
                </span>
                {done && <CheckCircle2 className="h-3.5 w-3.5 text-trust shrink-0" />}
              </div>
              <div className="text-[13px] font-semibold text-ink mt-1">{s.title}</div>
              <div className="text-[11px] text-ink-muted hidden sm:block mt-0.5">{s.sub}</div>
            </button>
          );
        })}
      </div>

      {/* Main Split: Active Step + Live Constraint Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <motion.div
          key={step}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.2 }}
          className="lg:col-span-8"
        >
          <Card>
            {step === 1 && (
              <>
                <CardHeader className="border-b border-border/70">
                  <div>
                    <CardTitle>Campaign Brief &amp; Brand Guardrails</CardTitle>
                    <CardDescription>
                      Used for Campaign Auditor v2 brief-fit scoring and avoid-content filtering.
                    </CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="pt-5 space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-ink mb-1.5">Campaign Name *</label>
                      <Input value={name} onChange={(e) => setName(e.target.value)} />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-ink mb-1.5">Product / Brand *</label>
                      <Input value={brand} onChange={(e) => setBrand(e.target.value)} />
                    </div>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-medium text-ink mb-1.5">Primary Goal *</label>
                      <Input value={goal} onChange={(e) => setGoal(e.target.value)} />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-ink mb-1.5">Avoid Content Guardrail</label>
                      <Input value={avoid} onChange={(e) => setAvoid(e.target.value)} />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-ink mb-1.5">Audience &amp; Topics</label>
                    <Input value={audience} onChange={(e) => setAudience(e.target.value)} />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-ink mb-1.5">Plain-Language Brief</label>
                    <Textarea rows={4} value={briefText} onChange={(e) => setBriefText(e.target.value)} />
                  </div>
                </CardContent>
              </>
            )}

            {step === 2 && (
              <>
                <CardHeader className="border-b border-border/70">
                  <div>
                    <CardTitle>Budget, Risk Tolerance &amp; Official Limits</CardTitle>
                    <CardDescription>
                      Official EnCode 2027 constraints cannot be weakened below challenge rules.
                    </CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="pt-5 space-y-5">
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between">
                      <label className="text-xs font-medium text-ink">Fixed Campaign Budget (INR) *</label>
                      <span className="text-base font-mono tabular font-semibold text-trust">
                        {formatINR(budget)}
                      </span>
                    </div>
                    <Input
                      type="number"
                      min={10000}
                      max={100000000}
                      step={10000}
                      value={budget}
                      onChange={(e) => setBudget(Number(e.target.value) || 0)}
                      className="font-mono tabular"
                    />
                    <input
                      type="range"
                      min={50000}
                      max={2500000}
                      step={10000}
                      value={Math.min(2500000, Math.max(50000, budget))}
                      onChange={(e) => setBudget(Number(e.target.value))}
                      className="w-full accent-[#0D766E] cursor-pointer"
                      aria-label="Campaign budget slider"
                    />
                    <div className="flex flex-wrap gap-1.5">
                      {[250_000, 500_000, 800_000, 1_000_000, 1_500_000, 2_000_000].map((v) => (
                        <button
                          key={v}
                          type="button"
                          onClick={() => setBudget(v)}
                          className={cn(
                            "px-2.5 py-1 rounded-md border text-[11px] font-mono tabular transition-colors",
                            budget === v
                              ? "border-ink bg-ink text-canvas"
                              : "border-border bg-canvas text-ink-muted hover:text-ink hover:border-border-strong"
                          )}
                        >
                          {formatINR(v, true)}
                        </button>
                      ))}
                    </div>
                    {budget < 48_000 && (
                      <p className="text-xs text-rose">
                        Minimum feasible budget on YouNiverse Bands 2–5 is ₹48,000 (4 × ₹12,000).
                      </p>
                    )}
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-ink mb-2">Risk Tolerance</label>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                      {RISK_OPTIONS.map((r) => (
                        <button
                          key={r.id}
                          type="button"
                          onClick={() => setRiskTolerance(r.id)}
                          className={cn(
                            "p-3 rounded-xl border text-left transition-all",
                            riskTolerance === r.id
                              ? "border-trust bg-trust-soft/65 shadow-sm"
                              : "border-border bg-surface hover:bg-surface-subtle/50"
                          )}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-ink">{r.label}</span>
                            {riskTolerance === r.id && (
                              <span className="h-1.5 w-1.5 rounded-full bg-trust" />
                            )}
                          </div>
                          <div className="text-[11px] text-ink-muted mt-1 leading-snug">{r.desc}</div>
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div>
                      <label className="block text-[11px] font-medium text-ink-muted mb-1">Min Creators (≥4)</label>
                      <Input
                        type="number"
                        min={4}
                        max={50}
                        value={minCreators}
                        onChange={(e) => setMinCreators(Number(e.target.value))}
                        className="font-mono tabular"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-medium text-ink-muted mb-1">Max Mega (≤2)</label>
                      <Input
                        type="number"
                        min={0}
                        max={2}
                        value={maxMega}
                        onChange={(e) => setMaxMega(Number(e.target.value))}
                        className="font-mono tabular"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-medium text-ink-muted mb-1">Max Posts (≤3)</label>
                      <Input
                        type="number"
                        min={1}
                        max={3}
                        value={maxPosts}
                        onChange={(e) => setMaxPosts(Number(e.target.value))}
                        className="font-mono tabular"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-medium text-ink-muted mb-1">Category Focus</label>
                      <Select
                        value={categoryPref}
                        onChange={(e) => setCategoryPref(e.target.value as "both" | "Gaming" | "Science & Technology")}
                        className="w-full text-xs"
                      >
                        <option value="both">Gaming + Tech</option>
                        <option value="Gaming">Gaming Only</option>
                        <option value="Science & Technology">Tech Only</option>
                      </Select>
                    </div>
                  </div>

                  <label className="flex items-start gap-2.5 p-3 rounded-lg border border-border bg-canvas/60 text-xs text-ink cursor-pointer hover:border-border-strong transition-colors">
                    <input
                      type="checkbox"
                      checked={excludeFlagged}
                      onChange={(e) => setExcludeFlagged(e.target.checked)}
                      className="mt-0.5 rounded border-border accent-[#0D766E]"
                    />
                    <span>
                      <strong>Hard-exclude flagged anomalies</strong> instead of applying a Campaign Auditor risk penalty in the optimizer objective.
                    </span>
                  </label>
                </CardContent>
              </>
            )}

            {step === 3 && (
              <>
                <CardHeader className="border-b border-border/70">
                  <div>
                    <CardTitle>Review &amp; Generate Optimized Plan</CardTitle>
                    <CardDescription>
                      Creates a persisted campaign and solves exact HiGHS MILP revision v1 (pending approval).
                    </CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="pt-5 space-y-4">
                  <div className="rounded-xl border border-border bg-canvas/70 divide-y divide-border text-xs">
                    <div className="p-3.5 grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">Campaign</div>
                        <div className="font-semibold text-ink mt-0.5">{name}</div>
                      </div>
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">Brand &amp; Goal</div>
                        <div className="text-ink mt-0.5">{brand} · {goal}</div>
                      </div>
                    </div>
                    <div className="p-3.5 grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">Budget Ceiling</div>
                        <div className="font-mono tabular text-sm font-semibold text-trust mt-0.5">{formatINR(budget)}</div>
                      </div>
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">35% Per-Creator Cap</div>
                        <div className="font-mono tabular text-sm font-semibold text-ink mt-0.5">{formatINR(perCreatorCap)}</div>
                      </div>
                    </div>
                    <div className="p-3.5 grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">Strategy &amp; Category</div>
                        <div className="text-ink mt-0.5 capitalize">
                          {riskTolerance} · {categoryPref === "both" ? "Gaming + Tech" : categoryPref}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">Hard Rules</div>
                        <div className="font-mono text-ink mt-0.5">
                          ≥{minCreators} creators · ≤{maxMega} mega · ≤{maxPosts} posts
                        </div>
                      </div>
                    </div>
                    {avoid && (
                      <div className="p-3.5">
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-semibold">Avoid Guardrail</div>
                        <div className="text-ink mt-0.5">{avoid}</div>
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <Badge tone="trust"><ShieldCheck className="h-3 w-3" /> Pending Approval Only</Badge>
                    <Badge tone="forecast"><CheckCircle2 className="h-3 w-3" /> Real Phase 3B/3C Models</Badge>
                    <Badge tone="neutral">HiGHS Exact Solver</Badge>
                    {excludeFlagged && <Badge tone="amber">Flagged Hard-Excluded</Badge>}
                  </div>

                  {error && (
                    <div className="p-3 rounded-lg bg-rose-soft border border-rose/25 text-rose text-xs leading-snug">
                      {error}
                    </div>
                  )}
                </CardContent>
              </>
            )}

            {/* Footer Navigation */}
            <div className="px-5 py-4 border-t border-border bg-surface-subtle/30 flex items-center justify-between">
              <Button
                variant="secondary"
                disabled={step === 1 || submitting}
                onClick={() => setStep((s) => s - 1)}
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back
              </Button>

              {step < 3 ? (
                <Button
                  variant="primary"
                  disabled={(step === 1 && !step1Valid) || (step === 2 && !step2Valid)}
                  onClick={() => setStep((s) => s + 1)}
                >
                  Continue
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              ) : (
                <Button variant="trust" loading={submitting} onClick={() => void handleSubmit()}>
                  <Sparkles className="h-4 w-4" />
                  Generate AI Plan (v1)
                </Button>
              )}
            </div>
          </Card>
        </motion.div>

        {/* Live Spec Sidebar */}
        <div className="lg:col-span-4 space-y-4 lg:sticky lg:top-[72px]">
          <Card className="overflow-hidden">
            <div className="h-[2px] w-full bg-trust" />
            <CardHeader className="pb-2">
              <div>
                <CardTitle>Live Plan Specification</CardTitle>
                <CardDescription>Updates as you configure the brief.</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="p-3 rounded-lg border border-border bg-canvas/70 flex items-baseline justify-between">
                <span className="text-ink-muted">Budget</span>
                <span className="font-mono tabular text-lg font-semibold text-ink">
                  {formatINR(budget, true)}
                </span>
              </div>
              <div className="space-y-2 font-mono tabular">
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Max single creator (35%)</span>
                  <span className="font-semibold text-ink">{formatINR(perCreatorCap, true)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Risk posture</span>
                  <span className="font-semibold text-trust capitalize">{riskTolerance}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Min creators</span>
                  <span className="font-semibold text-ink">≥ {minCreators}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Max mega creators</span>
                  <span className="font-semibold text-ink">≤ {maxMega}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Posts per creator</span>
                  <span className="font-semibold text-ink">≤ {maxPosts}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Anomalies</span>
                  <span className={cn("font-semibold", excludeFlagged ? "text-amber" : "text-ink")}>
                    {excludeFlagged ? "Excluded" : "Penalized"}
                  </span>
                </div>
              </div>
              <div className="pt-3 border-t border-border/70 flex items-start gap-2 text-[11px] text-ink-muted leading-snug">
                <Lock className="h-3.5 w-3.5 text-trust shrink-0 mt-0.5" />
                <span>
                  Solving creates an immutable revision in SQLite requiring explicit manager sign-off. Zero real payments are executed.
                </span>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </motion.div>
  );
}
