# Frontend — Spend It Right (Planned for Phase 6)

No frontend code is generated during Phase 0. This document locks the visual & product direction for our Frontend Lead:

## Visual Direction: Soft-Neutral Premium SaaS + Optional Dark Mode
- **Light Mode (default):**
  - Canvas: `#F7F7F5` (soft warm off-white)
  - Surface / Card: `#FFFFFF`
  - Hairline Border: `#E5E7EB`
  - Primary Ink: `#18181B`
  - Muted Ink: `#64748B`
- **Dark Mode (optional toggle, persisted in `localStorage`):**
  - Canvas: `#0F1115`
  - Surface / Card: `#161920`
  - Hairline Border: `#262A34`
  - Primary Ink: `#F4F4F5`
  - Muted Ink: `#94A3B8`
- **Subtle Semantic Accents:**
  - Trust / Approved Spend: `#0F766E` (muted teal)
  - Model Forecasts: `#3B82F6` (soft slate-blue)
  - Uncertainty / Conflict: `#B45309` (warm amber)
  - Anomaly / Avoid Flag: `#BE123C` (muted rose)
- **Typography:** `Inter` (UI & headings) + tabular monospace numerals (`tabular-nums`) for all currency (`₹`), prediction ranges, percentages, and evaluation scores.

## Priority Page Order (Jan 3, 2027 Sprint)
1. **Plan Workspace** (`/app/plans/:id`) — Hero screen: agent status strip, budget allocation bar, constraint meters, Risk vs. Expected scatter, recommendation table with `RangeWhisker (P10–P50–P90 vs usual)`, disagreement resolution cards, rejected candidates, flip conditions, human approval modal, live AI chat + `v1 → v2` diff.
2. **Campaign Creation Wizard** (`/app/campaigns/new`) — Plain-language brief, Tech & Gaming preset, live LLM brief parser preview, budget/limits/risk slider.
3. **Evaluation Lab** (`/app/eval`) — Real frozen-test metrics, 95% bootstrap CIs, 80% coverage dial, Auditor 20-draw matrix, leave-one-out ablations, video-age error analysis.
4. **Dashboard, Creators Compare, Lean Landing & History.**
