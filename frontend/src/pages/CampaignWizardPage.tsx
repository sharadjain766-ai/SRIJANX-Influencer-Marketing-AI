import { useEffect, useState } from "react";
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
  Target,
  Wallet,
  ClipboardCheck,
  Youtube,
  Shield,
  Scale,
  Rocket,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useToast } from "@/lib/toast";
import type { RateCardBand, RiskTolerance } from "@/lib/types";
import { cn, formatINR } from "@/lib/format";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  InfoTooltip,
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

const AUDIENCE_CHIPS = [
  "Students",
  "Gaming",
  "Technology reviews",
  "PC hardware",
  "Esports",
  "Budget tech",
  "Headsets",
  "Unboxing",
];

const RISK_OPTIONS = [
  {
    id: "conservative",
    label: "Conservative",
    desc: "Heavy risk penalty + P10 downside weight",
    icon: Shield,
    tone: "from-trust-soft to-surface border-trust/40",
    dot: "bg-trust",
  },
  {
    id: "balanced",
    label: "Balanced",
    desc: "Balances P50 views, fit & trust score",
    icon: Scale,
    tone: "from-indigo-soft to-surface border-indigo/40",
    dot: "bg-indigo",
  },
  {
    id: "growth",
    label: "Growth",
    desc: "Prioritizes maximum upside reach",
    icon: Rocket,
    tone: "from-violet-soft to-surface border-violet/40",
    dot: "bg-violet",
  },
] as const;

export function CampaignWizardPage() {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [step, setStep] = useState(1);
  const [rateBands, setRateBands] = useState<RateCardBand[]>([]);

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

  useEffect(() => {
    api
      .rateCard()
      .then((res) => setRateBands(res.bands))
      .catch(() => {
        // optional enhancement; wizard still works cleanly
      });
  }, []);

  const toggleAudienceChip = (chip: string) => {
    const lower = audience.toLowerCase();
    const chipLower = chip.toLowerCase();
    if (lower.includes(chipLower)) {
      const cleaned = audience
        .split(/[;,]/)
        .map((s) => s.trim())
        .filter((s) => s && s.toLowerCase() !== chipLower)
        .join(", ");
      setAudience(cleaned);
    } else {
      setAudience(audience.trim() ? `${audience.trim().replace(/[;,]+$/, "")}, ${chip}` : chip);
    }
  };

  const step1Valid = name.trim().length >= 2 && brand.trim().length >= 2 && goal.trim().length >= 2;
  const step2Valid =
    budget >= 48_000 &&
    minCreators >= 4 &&
    maxMega >= 0 &&
    maxMega <= 2 &&
    maxPosts >= 1 &&
    maxPosts <= 3;

  const perCreatorCap = Math.floor(Math.max(0, budget) * 0.35);
  const progressPct = step === 1 ? 33 : step === 2 ? 66 : 100;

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
    toast({
      tone: "info",
      title: "Official EnCode preset restored",
      description: "₹10,00,000 Budget Gaming Headset brief loaded.",
      durationMs: 2600,
    });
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
      toast({
        tone: "success",
        title: `Plan v${plan.revision} generated`,
        description: `${plan.creator_count} creators selected within ${formatINR(plan.budget_inr)}. Pending approval.`,
      });
      navigate(`/app/plans/${plan.id}`);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : err instanceof Error
          ? err.message
          : "Could not generate campaign plan.";
      setError(msg);
      toast({ tone: "error", title: "Could not generate plan", description: msg });
    } finally {
      setSubmitting(false);
    }
  };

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

      {/* Animated Progress Bar & Stepper */}
      <div className="space-y-3">
        <div className="h-1.5 w-full rounded-full bg-surface-subtle overflow-hidden">
          <motion.div
            initial={false}
            animate={{ width: `${progressPct}%` }}
            transition={{ type: "spring", stiffness: 260, damping: 30 }}
            className="h-full rounded-full bg-gradient-to-r from-forecast via-indigo to-trust"
          />
        </div>
        <div className="grid grid-cols-3 gap-3">
          {[
            { n: 1, icon: Target, title: "Brief & Guardrails", sub: "Goal, audience & avoid rules" },
            { n: 2, icon: Wallet, title: "Budget & Rules", sub: "INR ceiling, risk & caps" },
            { n: 3, icon: ClipboardCheck, title: "Review & Optimize", sub: "Verify & solve revision v1" },
          ].map((s) => {
            const Icon = s.icon;
            const active = step === s.n;
            const done = step > s.n;
            const canClick = s.n < step || (s.n === 2 && step1Valid) || (s.n === 3 && step1Valid && step2Valid);
            return (
              <button
                key={s.n}
                type="button"
                onClick={() => canClick && setStep(s.n)}
                className={cn(
                  "relative overflow-hidden p-3.5 rounded-2xl border text-left transition-all",
                  active
                    ? "border-indigo/35 bg-gradient-to-br from-indigo-soft/80 via-surface to-violet-soft/45 shadow-card"
                    : done
                    ? "border-trust/30 bg-trust-soft/50 hover:bg-trust-soft/75"
                    : "border-border bg-surface/65 opacity-75"
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      className={cn(
                        "h-7 w-7 rounded-lg flex items-center justify-center shrink-0",
                        active
                          ? "brand-gradient text-white shadow-sm"
                          : done
                          ? "bg-trust text-white"
                          : "bg-surface-subtle text-ink-subtle"
                      )}
                    >
                      {done ? <CheckCircle2 className="h-4 w-4" /> : <Icon className="h-3.5 w-3.5" />}
                    </span>
                    <span className="text-[10.5px] font-mono font-bold uppercase tracking-wider text-ink-muted">
                      Step 0{s.n}
                    </span>
                  </div>
                </div>
                <div className="text-[13.5px] font-bold font-display text-ink mt-2">{s.title}</div>
                <div className="text-[11px] text-ink-muted hidden sm:block mt-0.5">{s.sub}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Main Split: Active Step + Live Constraint Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <motion.div
          key={step}
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.22 }}
          className="lg:col-span-8"
        >
          <Card className="overflow-hidden">
            {step === 1 && (
              <>
                <CardHeader className="border-b border-border/70 bg-gradient-to-r from-indigo-soft/40 to-transparent">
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
                      <label className="block text-xs font-semibold text-ink mb-1.5">Campaign Name *</label>
                      <Input value={name} onChange={(e) => setName(e.target.value)} />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-ink mb-1.5">Product / Brand *</label>
                      <Input value={brand} onChange={(e) => setBrand(e.target.value)} />
                    </div>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-xs font-semibold text-ink mb-1.5">Primary Goal *</label>
                      <Input value={goal} onChange={(e) => setGoal(e.target.value)} />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-ink mb-1.5">Avoid Content Guardrail</label>
                      <Input value={avoid} onChange={(e) => setAvoid(e.target.value)} />
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink mb-1.5">Audience &amp; Topics</label>
                    <Input value={audience} onChange={(e) => setAudience(e.target.value)} />
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      {AUDIENCE_CHIPS.map((chip) => {
                        const selected = audience.toLowerCase().includes(chip.toLowerCase());
                        return (
                          <button
                            key={chip}
                            type="button"
                            onClick={() => toggleAudienceChip(chip)}
                            className={cn(
                              "px-2.5 py-1 rounded-lg border text-[11px] font-medium transition-all",
                              selected
                                ? "bg-indigo-soft text-indigo border-indigo/30 font-semibold"
                                : "bg-canvas text-ink-muted border-border hover:border-indigo/25 hover:text-ink"
                            )}
                          >
                            {selected ? "✓ " : "+ "}
                            {chip}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                  <div className="p-3.5 rounded-xl border border-border bg-canvas/70 flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className="h-8 w-8 rounded-lg bg-rose-soft border border-rose/20 flex items-center justify-center shrink-0">
                        <Youtube className="h-4 w-4 text-rose" />
                      </span>
                      <div className="min-w-0">
                        <div className="text-xs font-semibold text-ink">Active Platform: YouTube</div>
                        <div className="text-[11px] text-ink-muted truncate">
                          YouNiverse 2019 Tech &amp; Gaming creator catalog (624 eligible channels)
                        </div>
                      </div>
                    </div>
                    <Badge tone="trust">Connected</Badge>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink mb-1.5">Plain-Language Brief</label>
                    <Textarea rows={4} value={briefText} onChange={(e) => setBriefText(e.target.value)} />
                  </div>
                </CardContent>
              </>
            )}

            {step === 2 && (
              <>
                <CardHeader className="border-b border-border/70 bg-gradient-to-r from-forecast-soft/45 to-transparent">
                  <div>
                    <CardTitle>Budget, Risk Tolerance &amp; Official Limits</CardTitle>
                    <CardDescription>
                      Official EnCode 2027 constraints cannot be weakened below challenge rules.
                    </CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="pt-5 space-y-5">
                  <div className="p-4 rounded-2xl border border-indigo/20 bg-gradient-to-br from-indigo-soft/45 via-surface to-trust-soft/30 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <label className="text-xs font-semibold text-ink">Fixed Campaign Budget (INR) *</label>
                      <span className="text-lg font-mono tabular font-bold text-indigo">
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
                      className="w-full accent-[#4F46E5] cursor-pointer"
                      aria-label="Campaign budget slider"
                    />
                    <div className="flex justify-between text-[10px] font-mono tabular text-ink-subtle -mt-1.5 px-0.5">
                      <span>₹50K</span>
                      <span>₹5L</span>
                      <span>₹10L</span>
                      <span>₹15L</span>
                      <span>₹20L</span>
                      <span>₹25L</span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {[250_000, 500_000, 800_000, 1_000_000, 1_500_000, 2_000_000].map((v) => (
                        <button
                          key={v}
                          type="button"
                          onClick={() => setBudget(v)}
                          className={cn(
                            "px-3 py-1 rounded-lg border text-[11.5px] font-mono tabular font-semibold transition-all",
                            budget === v
                              ? "brand-gradient text-white border-transparent shadow-sm"
                              : "border-border bg-surface text-ink-muted hover:text-indigo hover:border-indigo/30"
                          )}
                        >
                          {formatINR(v, true)}
                        </button>
                      ))}
                    </div>
                    {budget < 48_000 && (
                      <p className="text-xs text-rose font-medium">
                        Minimum feasible budget on YouNiverse Bands 2–5 is ₹48,000 (4 × ₹12,000).
                      </p>
                    )}
                  </div>

                  <div>
                    <label className="flex items-center gap-1.5 text-xs font-semibold text-ink mb-2">
                      Risk Tolerance
                      <InfoTooltip text="Controls how heavily the optimizer penalizes anomaly-flagged creators and weights P10 downside views." />
                    </label>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      {RISK_OPTIONS.map((r) => {
                        const RiskIcon = r.icon;
                        const active = riskTolerance === r.id;
                        return (
                          <button
                            key={r.id}
                            type="button"
                            onClick={() => setRiskTolerance(r.id)}
                            className={cn(
                              "p-3.5 rounded-2xl border text-left transition-all",
                              active
                                ? cn("bg-gradient-to-br shadow-card", r.tone)
                                : "border-border bg-surface hover:bg-surface-subtle/50"
                            )}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-ink">
                                <RiskIcon className={cn("h-3.5 w-3.5", active ? "text-indigo" : "text-ink-subtle")} />
                                {r.label}
                              </span>
                              <span className={cn("h-2 w-2 rounded-full", active ? r.dot : "bg-border-strong")} />
                            </div>
                            <div className="text-[11px] text-ink-muted mt-1.5 leading-snug">{r.desc}</div>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div>
                      <label className="block text-[11px] font-semibold text-ink-muted mb-1">Min Creators (≥4)</label>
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
                      <label className="block text-[11px] font-semibold text-ink-muted mb-1">Max Mega (≤2)</label>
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
                      <label className="block text-[11px] font-semibold text-ink-muted mb-1">Max Posts (≤3)</label>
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
                      <label className="block text-[11px] font-semibold text-ink-muted mb-1">Category Focus</label>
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

                  <label className="flex items-start gap-2.5 p-3.5 rounded-xl border border-border bg-canvas/70 text-xs text-ink cursor-pointer hover:border-indigo/30 transition-colors">
                    <input
                      type="checkbox"
                      checked={excludeFlagged}
                      onChange={(e) => setExcludeFlagged(e.target.checked)}
                      className="mt-0.5 rounded border-border accent-[#4F46E5]"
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
                <CardHeader className="border-b border-border/70 bg-gradient-to-r from-trust-soft/50 to-transparent">
                  <div>
                    <CardTitle>Review &amp; Generate Optimized Plan</CardTitle>
                    <CardDescription>
                      Creates a persisted campaign and solves exact HiGHS MILP revision v1 (pending approval).
                    </CardDescription>
                  </div>
                </CardHeader>
                <CardContent className="pt-5 space-y-4">
                  <div className="rounded-2xl border border-border bg-canvas/70 divide-y divide-border text-xs">
                    <div className="p-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-bold">Campaign</div>
                        <div className="font-bold text-ink mt-0.5 text-sm">{name}</div>
                      </div>
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-bold">Brand &amp; Goal</div>
                        <div className="text-ink mt-0.5 font-medium">{brand} · {goal}</div>
                      </div>
                    </div>
                    <div className="p-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-bold">Budget Ceiling</div>
                        <div className="font-mono tabular text-base font-bold text-indigo mt-0.5">{formatINR(budget)}</div>
                      </div>
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-bold">35% Per-Creator Cap</div>
                        <div className="font-mono tabular text-base font-bold text-trust mt-0.5">{formatINR(perCreatorCap)}</div>
                      </div>
                    </div>
                    <div className="p-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-bold">Strategy &amp; Category</div>
                        <div className="text-ink mt-0.5 capitalize font-medium">
                          {riskTolerance} · {categoryPref === "both" ? "Gaming + Tech" : categoryPref}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-bold">Hard Rules</div>
                        <div className="font-mono text-ink mt-0.5 font-semibold">
                          ≥{minCreators} creators · ≤{maxMega} mega · ≤{maxPosts} posts
                        </div>
                      </div>
                    </div>
                    {avoid && (
                      <div className="p-4">
                        <div className="text-[10.5px] uppercase tracking-wider text-ink-subtle font-bold">Avoid Guardrail</div>
                        <div className="text-ink mt-0.5 font-medium">{avoid}</div>
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <Badge tone="trust"><ShieldCheck className="h-3 w-3" /> Pending Approval Only</Badge>
                    <Badge tone="indigo"><CheckCircle2 className="h-3 w-3" /> Real Phase 3B/3C Models</Badge>
                    <Badge tone="violet">HiGHS Exact Solver</Badge>
                    {excludeFlagged && <Badge tone="amber">Flagged Hard-Excluded</Badge>}
                  </div>

                  {error && (
                    <div className="p-3.5 rounded-xl bg-rose-soft border border-rose/25 text-rose text-xs leading-snug font-medium">
                      {error}
                    </div>
                  )}
                </CardContent>
              </>
            )}

            {/* Footer Navigation */}
            <div className="px-5 py-4 border-t border-border bg-surface-subtle/35 flex items-center justify-between">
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
                <Button variant="trust" size="lg" loading={submitting} onClick={() => void handleSubmit()}>
                  <Sparkles className="h-4 w-4" />
                  Generate AI Plan (v1)
                </Button>
              )}
            </div>
          </Card>
        </motion.div>

        {/* Live Spec Sidebar */}
        <div className="lg:col-span-4 space-y-4 lg:sticky lg:top-[80px]">
          <Card className="overflow-hidden border-indigo/25">
            <div className="h-1 w-full bg-gradient-to-r from-forecast via-indigo to-trust" />
            <CardHeader className="pb-2">
              <div>
                <CardTitle>Live Plan Specification</CardTitle>
                <CardDescription>Updates automatically as you configure the brief.</CardDescription>
              </div>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              <div className="p-3.5 rounded-xl border border-indigo/20 bg-gradient-to-br from-indigo-soft/75 to-violet-soft/45 flex items-baseline justify-between">
                <span className="text-indigo font-semibold">Budget</span>
                <span className="font-mono tabular text-xl font-bold text-indigo">
                  {formatINR(budget, true)}
                </span>
              </div>

              <div className="space-y-1.5">
                <div className="flex justify-between text-[11px]">
                  <span className="text-ink-muted font-medium">35% Single-Creator Cap</span>
                  <span className="font-mono font-bold text-ink">{formatINR(perCreatorCap, true)}</span>
                </div>
                <div className="h-2 w-full rounded-full bg-surface-subtle overflow-hidden">
                  <div className="h-full w-[35%] rounded-full bg-gradient-to-r from-forecast to-indigo" />
                </div>
              </div>

              <div className="space-y-2.5 font-mono tabular pt-1">
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Risk posture</span>
                  <span className="font-bold text-indigo capitalize">{riskTolerance}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Min creators</span>
                  <span className="font-bold text-ink">≥ {minCreators}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Max mega creators</span>
                  <span className="font-bold text-ink">≤ {maxMega}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Posts per creator</span>
                  <span className="font-bold text-ink">≤ {maxPosts}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-ink-muted font-sans">Anomalies</span>
                  <span className={cn("font-bold", excludeFlagged ? "text-amber" : "text-trust")}>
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

          {rateBands.length > 0 && (
            <Card>
              <CardHeader className="pb-2">
                <div>
                  <CardTitle className="text-xs">Official Rate Card (INR / post)</CardTitle>
                  <CardDescription className="text-[11px]">
                    Loaded live from{" "}
                    <code className="font-mono text-[10.5px] px-1 py-0.5 rounded bg-surface-subtle text-indigo">
                      /api/v1/rate-card
                    </code>
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent className="space-y-1.5 text-[11px] font-mono tabular">
                {rateBands.map((b) => (
                  <div key={b.band_id} className="flex items-center justify-between py-1 border-b border-border/50 last:border-b-0">
                    <span className="font-sans text-ink-muted">{b.label}</span>
                    <span className="font-bold text-ink">{formatINR(b.price_per_post_inr, true)}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </motion.div>
  );
}
