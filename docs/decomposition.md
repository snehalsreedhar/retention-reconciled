# Composition versus behaviour: plan (stage 3)

**Question:** how much of Stack Overflow's newcomer retention drop reflects a different kind
of newcomer arriving, and how much reflects the same kind of newcomer being less likely to
stay?

**Status:** fixed in `src/retention/composition.py` and `src/retention/reweight.py` at the
`feat: reweighting` commit. Changes after that commit are logged under Deviations.

## 0. What had been seen before writing this

- The stage 1 and 2 results (raw retention by month; the specification curve).
- Pre vs post distributions of every arrival feature (`exp: has the newcomer pool changed?`):
  first questions got longer, used more and newer tags, and came from older accounts, on
  Stack Overflow and, for length and account age, on the maths sites too.
- **One primary point estimate**, computed once while timing the code (one logit fit and one
  call to `decompose()`), before this file was written: composition +0.1 points of a −12.5
  point raw change. Nothing in the plan below was changed after seeing it; the features,
  penalty and trimming rule are the ones that run produced.

## 1. Sample

| | |
| --- | --- |
| Site | Stack Overflow (comparison sites only in section 5) |
| Newcomer | first question; under `first_post` the first question can come after arrival, so its features wouldn't be fixed at arrival |
| Reference (pre) | arrivals 2020-07 to 2021-11: every 365-day window ends before ChatGPT; after the COVID months; arrival features (text) exist only from 2020 |
| Post (primary) | arrivals 2022-12 to 2024-05, the primary specification's post-period |
| Post (late) | arrivals 2024-06 to 2025-03, the rest of the 365-day post-period |
| Outcomes | `any_post_365d` (primary), `any_post_90d`, `question_365d`: the stage 2 grid |

## 2. Arrival features (`features()` in `composition.py`)

All fixed when the first question is posted (`sql/arrival_features.sql`). Answered, scored
and closed status are outcomes and are excluded.

| Group | Features |
| --- | --- |
| Topic | indicators for the 50 most used tags; uses a tag never used before ChatGPT; number of tags (1-5) |
| Question | log title and body length and their squares; inline code; code block |
| Timing | UTC hour in 4-hour blocks; weekend |
| Asker | account age at first question (same day, 1-30 days, 31-365 days, over a year); answered before first asking |

## 3. Method

- **Weights:** logit for P(post | x) on reference and post newcomers stacked, standardized
  features, L2 penalty C = 1; w = P(ref | x) / P(post | x) × n_post / n_ref on post rows.
- **Trimming:** cap at the 99.9th percentile of post weights (primary); also report no cap
  and the 99th percentile.
- **Decomposition:** raw change = composition [Ȳpost − Ȳpost(x_pre)] + unexplained
  [Ȳpost(x_pre) − Ȳpre]. Reverse reference [Ȳpre(x_post)] reported alongside.
- **Cross-check and detail:** linear Oaxaca-Blinder with pre-period coefficients, by feature
  group, which says which features carry any composition effect.
- **Diagnostics:** balance after weighting (standardized differences); how well the
  features predict retention in the reference period (AUC), so a small composition effect
  can't come from uninformative features.
- **Common support:** post newcomers whose P(post | x) exceeds the 99.9th percentile among
  reference newcomers have no close pre-period match; report their number and their
  retention, and the share whose question uses a tag new since ChatGPT.
- **Inference:** month-cluster bootstrap: resample arrival months with replacement within
  each period (17 and 18 months), refit the logit each draw (warm start), 500 draws,
  seed 20261211; percentile 95% intervals. Months, not newcomers, because newcomers in the
  same month share answerer supply and site changes.

## 4. Reading the result

"Composition" is the part explained by **observed** arrival features. The unexplained part
includes any change in unobserved newcomer traits (motivation, skill, what they tried
first), so it is "not explained by who arrived, as far as we can measure", not proof of
behaviour change. Deleted posts are missing from the dump, and deletion of newcomers'
questions rose after 2022: if the deleted first questions were the weakest, the observed
post-period pool looks stronger than the real one.

## 5. Robustness (`exp: robustness`)

The decomposition above splits the **raw** drop. To split the stage 2 **effect**, rebuild
each site's monthly retention series with every arrival month reweighted to that site's
reference mix (one logit per site × month, same features with the site's own top tags: 50
for Stack Overflow, 30 for each maths site), then rerun the stage 2 estimators on the
adjusted series. Composition share of the effect = 1 − adjusted effect / unadjusted effect.
Specifications: newcomer `first_question`, pre-period start 2020-07 (no arrival features
before 2020) × the three choices stage 2 showed matter: outcome (3) × counterfactual (3) ×
post-period end (2) = 18. Intervals are the stage 2 Newey-West intervals with weights
treated as fixed.

## 6. Deviations

*(Dated entries after the `feat: reweighting` commit.)*

### 2026-12-11: none

The decomposition and robustness runs follow sections 1-5 as written.
