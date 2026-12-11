# Metric contract: newcomer retention

**What this is:** the definitions a product team should use to track whether Stack Overflow's
new askers come back, and the rules for reporting them. Each definition is tied to the decision
it drives. The evidence is from stages 2 and 3 of this project (README), which show which
definitional choices move the answer and which don't.

**Status:** recommendation, v1.0, 2026-12-11. Data: Stack Exchange data dump, 2026-03-31
release.

## 1. Definitions

| Metric | Definition | Decision it drives | Evidence |
| --- | --- | --- | --- |
| **Newcomer** | A user's first question on the site (their first `PostTypeId = 1` post). Cohort = calendar month of that question. | Everything below. The asking moment is what ChatGPT substitutes for and what onboarding changes (Staging Ground, Question Assistant) act on. | Defining newcomers by first post instead changes the stage 2 effect by 0.09 points on average, so choose by the decision, not by the number. |
| **90-day return** (operating metric) | Newcomer posts again (question or answer) within 90 days after their first question. | Monthly monitoring; experiment readouts; "did the change we shipped work?" | Readable 9 months earlier than the 365-day metric. Effect on it: −7.5 points on average across the grid, against −10.7 for 365 days. **Understates the long-run effect, so never compare it with a 365-day number.** |
| **365-day return** (headline) | Newcomer posts again (question or answer) within 365 days. | Annual planning and external reporting: "is the community renewing itself?" | Matches both published studies, so numbers stay comparable with outside work. Primary specification: −10.0 points (−11.6 to −8.3), 24% below the counterfactual. |
| **Asked again in 365 days** (diagnostic) | Newcomer posts another question within 365 days. | "Is AI replacing the second question?" Read alongside the headline, never instead of it, because answering is also staying. | Effect −10.8 points on average; the only outcome where composition is clearly non-zero (−0.8 of a −13.2 point raw drop, 6%). |

**Not covered here, and why:**

- **Account creation as the newcomer.** On the comparison sites most new accounts never post at
  all, so "return" after sign-up measures activation, not retention. Track it as a separate
  activation metric.
- **Becoming an answerer.** It's a different construct from coming back (the answerers
  extension).

## 2. Calculation rules

1. **Completed windows only.** A cohort's value is blank until its last member's window has
   closed (90 or 365 days after the end of the arrival month). No partial cohorts, no
   extrapolation.
2. **One number per arrival month.** Trends average cohort months equally. Monthly cohorts
   shrank about eightfold from 2020 to 2025, so weighting by size lets the early months
   dominate.
3. **Owned posts only.** Posts from deleted accounts have no owner and are excluded. Report the
   share excluded each month.
4. **Survivorship.** The dump has no deleted posts, and newcomers' first questions are deleted
   more often than veterans' posts. Internally, the team can compute the metric on all
   questions, deleted ones included. That version is the one to use, and the share deleted is a
   data-quality guardrail (section 4).

## 3. Reporting rules

1. **Raw before/after is never an effect.** Stack Overflow's rate was already sliding before
   ChatGPT (from about 47% to about 40% between early 2020 and late 2022), and low-exposure
   sites fell too. A raw comparison with 2021 overstates ChatGPT's effect by about half (raw
   −15.0 points against a median of −9.2 across 72 specifications). Report effects as the gap
   to a benchmark of low-exposure sites (Mathematics + MathOverflow), with the
   specification range beside the point estimate.
2. **Always state the post-period end.** The effect keeps growing: −8.7 points on average to
   May 2024, −10.7 to the last complete cohort (March 2025 for 365 days). After Staging Ground reached all new askers
   (2024-06-04), the benchmark stops being comparable for newcomers, so mark every product
   launch on the series.
3. **Show mix-adjusted retention next to raw retention.** Reweight each month's newcomers to a
   fixed reference mix (arrivals July 2020 to November 2021) on arrival features: tags,
   question length, code, timing, account age. Today the two series agree (composition +0.1 of
   a −12.5 point drop), but for 2024-06 to 2025-03 arrivals the mix moved by +1.4 points, so the
   gap can open. If it does, the change is about who arrives, not about the product.
4. **Arrival features only.** Whether the first question was answered, scored or closed is an
   outcome. It may explain retention, but it is never used to adjust it.
5. **Smallest change worth acting on: 3 points** of 365-day return (against a baseline of about
   30–45%). Smaller moves are reported but not escalated.

## 4. Guardrails

| Guardrail | Why |
| --- | --- |
| Share of newcomer first questions deleted within 30 days | Retention is computed on survivors; rising deletion makes the pool look stronger than it is. |
| Share of newcomer posts without an owner (deleted accounts) | Same bias, from the account side. |
| Newcomer volume per month | A falling denominator makes monthly rates noisy: at about 2,400 first-time askers a month (2025), one month's 90-day rate has a 95% margin of about ±1.6 points. |

## 5. Ownership and review

Recompute monthly from the newcomer table (`sql/newcomers.sql`). Review the definitions when a
change alters what counts as a first question (for example, Staging Ground drafts that are never
published).
