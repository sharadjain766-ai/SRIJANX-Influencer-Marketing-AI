export type RiskTolerance = "conservative" | "balanced" | "growth";

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  data_label: string;
  creators_loaded: number;
  trends_loaded: number;
  anchor_date: string;
  prediction_cutoff_date: string;
  human_approval_required: boolean;
  real_payments_enabled: boolean;
  model_provenance: {
    influencer_intel: string;
    trend_scout: string;
    campaign_auditor: string;
    cqr_symmetric_q: number;
  };
}

export interface RateCardBand {
  band_id: string;
  label: string;
  min_followers: number;
  max_followers: number | null;
  price_per_post_inr: number;
}

export interface RateCardResponse {
  currency: string;
  source: string;
  bands: RateCardBand[];
  constraints: {
    min_creators_per_plan: number;
    mega_follower_threshold: number;
    max_mega_creators_per_plan: number;
    max_posts_per_creator: number;
    max_budget_share_per_creator: number;
  };
}

export interface CreatorProfile {
  channel_id: string;
  name_cc: string;
  category_cc: string;
  subscribers_cc: number;
  price_band: string;
  price_per_post_inr: number;
  is_unseen_holdout: boolean;
  videos_extracted: number;
  history_span_days: number;
  last_post_date: string;
  usual_views: number;
  pred_log_ratio_p10: number;
  pred_log_ratio_p50: number;
  pred_log_ratio_p90: number;
  pred_views_p10: number;
  pred_views_p50: number;
  pred_views_p90: number;
  trend_multiplier: number;
  matched_trend_topics: string[];
  anomaly_score: number;
  trust_score: number;
  risk_level: "low" | "moderate" | "high" | string;
  anomaly_flagged: boolean;
  inactivity_warning: boolean;
  anomaly_flags: string[];
  fit_score: number;
  fit_tier: "strong" | "moderate" | "weak" | "avoid_flagged" | string;
  avoid_flag: boolean;
  avoid_hits: string[];
  fit_reasons: string[];
  recent_sample_titles: string[];
  evidence_label: string;
}

export interface CreatorsListResponse {
  data_label: string;
  total: number;
  limit: number;
  offset: number;
  items: CreatorProfile[];
}

export interface TrendItem {
  topic: string;
  trend_label: "rising" | "steady" | "cooling" | string;
  last_4w_posts: number;
  unique_creators_4w: number;
  pred_growth_ratio: number;
  low_80_ratio: number;
  high_80_ratio: number;
  model_used?: string;
  actual_next_4w_posts?: number;
  actual_growth_ratio?: number;
}

export interface TrendsResponse {
  data_label: string;
  anchor_date: string;
  total: number;
  items: TrendItem[];
  week5_evaluated_top10: TrendItem[];
}

export interface Campaign {
  id: number;
  name: string;
  brand: string;
  goal: string;
  audience_and_topics: string;
  avoid_content: string;
  brief_text: string;
  budget_inr: number;
  risk_tolerance: RiskTolerance | string;
  min_creators: number;
  max_mega_creators: number;
  max_posts_per_creator: number;
  max_budget_share: number;
  data_label: string;
  created_at: string;
  updated_at: string;
  latest_revision: number | null;
  latest_plan_id: number | null;
  latest_plan_status: string | null;
}

export interface CampaignCreatePayload {
  name: string;
  brand: string;
  goal: string;
  audience_and_topics: string;
  avoid_content: string;
  brief_text?: string;
  budget_inr: number;
  risk_tolerance: RiskTolerance;
  min_creators?: number;
  max_mega_creators?: number;
  max_posts_per_creator?: number;
  max_budget_share?: number;
}

export interface PlanRecommendation {
  channel_id: string;
  name_cc: string;
  category_cc: string;
  price_band: string;
  price_per_post_inr: number;
  subscribers_cc: number;
  is_mega_creator: boolean;
  post_count: number;
  total_cost_inr: number;
  budget_share_pct: number;
  expected_views_per_post_p10: number;
  expected_views_per_post_p50: number;
  expected_views_per_post_p90: number;
  usual_views_per_post: number;
  expected_views_total_p50: number;
  cpm_inr_p50: number;
  fit_score: number;
  fit_tier: string;
  trust_score: number;
  anomaly_score: number;
  risk_level: string;
  anomaly_flagged: boolean;
  anomaly_flags: string[];
  inactivity_warning: boolean;
  matched_trend_topics: string[];
  trend_multiplier: number;
  utility_breakdown: {
    base_risk_adj_views: number;
    fit_multiplier: number;
    trend_multiplier: number;
    trust_multiplier: number;
    utility_first_post: number;
  };
  recent_sample_titles: string[];
  selection_reasons: string[];
  is_unseen_holdout: boolean;
  evidence_label: string;
}

export interface RejectedAlternative {
  channel_id: string;
  name_cc: string;
  category_cc: string;
  price_band: string;
  price_per_post_inr: number;
  subscribers_cc: number;
  pred_views_p50: number;
  fit_score: number;
  anomaly_score: number;
  anomaly_flagged: boolean;
  utility_per_rupee: number;
  rejection_reason: string;
}

export interface AgentDisagreement {
  channel_id: string;
  creator_name: string;
  conflict_type: string;
  agents_involved: string[];
  summary: string;
  resolution: string;
}

export interface PlanDiff {
  added_creators: { channel_id: string; name_cc: string; post_count: number; cost_inr: number }[];
  removed_creators: { channel_id: string; name_cc: string; post_count: number; cost_inr: number }[];
  post_count_changes: {
    channel_id: string;
    name_cc: string;
    old_posts: number;
    new_posts: number;
    cost_delta_inr: number;
  }[];
  spend_delta_inr: number;
  expected_views_p50_delta: number;
  risk_profile_changed: boolean;
}

export interface PlanPayload {
  data_label: string;
  requires_human_approval: boolean;
  payment_executed: boolean;
  campaign: {
    id: number;
    name: string;
    brand: string;
    goal: string;
    budget_inr: number;
  };
  summary: {
    total_spend_inr: number;
    remaining_budget_inr: number;
    budget_utilization_pct: number;
    creator_count: number;
    total_posts: number;
    mega_creator_count: number;
    flagged_selected_count: number;
    band_mix: Record<string, number>;
    portfolio_blended_cpm_inr_p50: number;
    eligible_pool_size: number;
    solver_status: string;
    objective_value: number;
  };
  portfolio_uncertainty: {
    expected_views_p10: number;
    expected_views_p50: number;
    expected_views_p90: number;
    sum_of_individual_p50: number;
    method: string;
    n_draws: number;
    seed: number;
    rho_within_creator: number;
    rho_cross_creator: number;
    reference_independent_approx: { p10: number; p90: number };
    naive_quantile_sum_avoided: { p10: number; p90: number; note: string };
    assumptions: string[];
  };
  recommendations: PlanRecommendation[];
  rejected_alternatives: RejectedAlternative[];
  agent_disagreements: AgentDisagreement[];
  trade_offs_and_flip_conditions: string[];
  constraint_audit: {
    all_passed: boolean;
    checks: Record<string, boolean>;
    limits: {
      budget_inr: number;
      min_creators: number;
      max_mega_creators: number;
      max_posts_per_creator: number;
      max_budget_share: number;
      max_spend_per_creator_inr: number;
    };
    actuals: {
      creator_count: number;
      mega_creator_count: number;
      total_posts: number;
      max_posts_single_creator: number;
      total_spend_inr: number;
      remaining_budget_inr: number;
      max_creator_spend_inr: number;
      max_creator_budget_share: number;
    };
  };
  constraints_used: {
    budget_inr: number;
    min_creators: number;
    max_mega_creators: number;
    max_posts_per_creator: number;
    max_budget_share: number;
    risk_tolerance: RiskTolerance | string;
    include_creator_ids: string[];
    exclude_creator_ids: string[];
    exclude_flagged_anomalies: boolean;
    preferred_categories: string[];
  };
  agent_provenance: Record<string, string | number>;
  edit_interpretation: {
    parser_mode: string;
    llm_numbers_invented: boolean;
    parsed_overrides: Record<string, unknown>;
    interpretation_notes: string[];
  } | null;
  limitations: string[];
  disclaimer: string;
}

export interface ApprovalRecord {
  plan_id: number;
  approved_revision: number;
  approved_by: string;
  decision: string;
  manager_note: string;
  payment_executed: boolean;
  approved_at: string;
}

export interface PlanResponse {
  id: number;
  campaign_id: number;
  revision: number;
  parent_plan_id: number | null;
  status: "pending_approval" | "approved" | string;
  edit_instruction: string | null;
  optimizer_status: string;
  budget_inr: number;
  total_spend_inr: number;
  remaining_budget_inr: number;
  budget_utilization_pct: number;
  creator_count: number;
  total_posts: number;
  mega_creator_count: number;
  expected_views_p10: number;
  expected_views_p50: number;
  expected_views_p90: number;
  created_at: string;
  approval: ApprovalRecord | null;
  diff_from_previous: PlanDiff | null;
  plan: PlanPayload;
}

export interface PlanSummaryItem {
  id: number;
  campaign_id: number;
  revision: number;
  parent_plan_id: number | null;
  status: string;
  edit_instruction: string | null;
  total_spend_inr: number;
  budget_inr: number;
  creator_count: number;
  total_posts: number;
  expected_views_p50: number;
  created_at: string;
  approved_by: string | null;
}

export interface EvaluationSummaryResponse {
  source: string;
  phase2_baseline: Record<string, any> | null;
  phase3b_intel_v2: Record<string, any> | null;
  phase3c_trend_and_auditor: Record<string, any> | null;
}
