# Pre-registered specification grid (stage 2)

**Question:** published figures agree that Stack Overflow's newcomer retention fell sharply
after ChatGPT, but each is a raw before/after difference. How much of that drop survives
reasonable counterfactuals, and which analysis choice moves the answer most?

**Status:** locked. The grid in effect is the one committed in code in `src/retention/spec.py`
at `10e1e59` (`feat: run_spec()`, 2026-12-11 09:19 IST), before any estimate was computed
(first output 09:20 IST). This document describes that grid. Tag `grid-v1` points to a
superseded draft by mistake; see the first entry under [Deviations](#7-deviations). After the
lock, this file is only appended to, under Deviations.
**Rule:** every result is labelled *on-grid*, *reference point* or *exploratory*.

## 0. What had been seen before writing this

- **Raw retention by arrival month** (stage 1 figure) for all four sites under one definition
  (first question, any post within 365 days): Stack Overflow 43.8% before ChatGPT vs 30.9%
  for Dec 2022 to Mar 2025 arrivals; a pre-ChatGPT slide from about 47% (early 2020) to about
  40% (late 2022); Russian Stack Overflow declining through 2020–22; Stack Overflow below
  Russian Stack Overflow and Mathematics from mid-2023.
- **Published results:** the two studies in section 5, and Pospisil's validation report.
- **Not seen:** any controlled or trend-adjusted estimate, any event study, any number under
  the other grid options.

## 1. Estimand

The change in Stack Overflow's newcomer retention rate caused by ChatGPT's release
(2022-11-30), in percentage points, averaged over post-period arrival cohorts. Also reported
relative to the pre-period rate.

**Data:** `newcomers.parquet` for every site, collapsed by `sql/cohort_panel.sql` to site ×
newcomer definition × arrival month × outcome. **Code:** `src/retention/spec.py` (one
specification) and `src/retention/curve.py` (everything else), which refuses to run before
the `grid-v1` tag exists. Stage 2 needs outcomes from 2018, so
the newcomer table is rebuilt with `arrivals_from = 2018-01-01` (arrival features stay NULL
before 2020; stage 3 uses 2020+ cohorts only).

## 2. Fixed rules (the same in every specification)

| Rule | Why |
| --- | --- |
| **Clean pre-period cohorts only:** a cohort counts as pre-period only if its whole follow-up window ends by 2022-11-30 (365-day outcomes: arrivals to 2021-11; 90-day: to 2022-08). Cohorts in between are dropped. | A newcomer who arrived in mid-2022 spent most of their follow-up year after ChatGPT, so they are partly treated. |
| **Post-period starts with December 2022 arrivals.** | First full month after release. |
| **COVID cohorts dropped:** arrivals 2020-03 to 2020-06. | Lockdown spike in arrivals of unusual newcomers. |
| **Comparison pool:** Mathematics + MathOverflow, cohorts pooled with weights by cohort size. | Low-exposure sites with no known site-specific shock in the window. |
| **Unit:** monthly retention rate per site = retained ÷ newcomers with a complete window. A month is used only if every newcomer in it has a complete window. Comparison sites are pooled by newcomers. Each month counts equally in the regression. | The estimand is the average over cohort months; Stack Overflow's cohorts shrink about eightfold, so weighting by size would let early months dominate. |
| **Estimators:** `did`: y = a + d·post. `own_trend` and `did_trend`: y = a + b·t + d·post + g·post·(t − mean post t). y is Stack Overflow's rate (`own_trend`) or its gap to the pool (`did`, `did_trend`); t is months from December 2022. The effect is d. | In the trend models the post-period gets its own line, so the trend is fitted on pre-period months only and d is the average post-period gap to the extrapolated trend. |
| **Inference per specification:** Newey–West standard errors (6 lags, n/(n−k) correction); 95% normal intervals. | One treated site: clustering by site is meaningless with 2–3 clusters. Neighbouring cohorts share follow-up months, so errors are autocorrelated. |
| **Event study** for every counterfactual at the primary specification: 3-month bins counted from December 2022, reference = last clean pre-period bin; transition cohorts shown but not used; trend panels detrended on clean pre-period months. | Visual pre-trend check (Roth et al. 2023): flat leads are necessary, not sufficient. |

## 3. The grid: 5 choices, 2 × 3 × 3 × 2 × 2 = 72 specifications

| Choice | Options | Why each option is reasonable |
| --- | --- | --- |
| **A. Newcomer** | `first_question`; `first_post` | Asking is the product moment ChatGPT substitutes for; first post (question or answer) is the broader "joined the community". Both are used in prior work. |
| **B. Retained** | `any_post_90d`; `any_post_365d`; `question_365d` | 90 days is the early signal a product team watches; 365 days matches both published studies; asking again is the outcome ChatGPT most directly substitutes for. |
| **C. Counterfactual** | `own_trend`: Stack Overflow's linear pre-trend, extrapolated; `did`: gap to the comparison pool, level change; `did_trend`: gap to the pool, with a linear pre-trend in the gap | Stage 1 shows Stack Overflow sliding before ChatGPT and the comparison sites falling too. Each option removes one of those; none is clearly right. |
| **D. Pre-period start** | 2018-01; 2020-07 | Long history vs post-COVID only. The pre-ChatGPT decline steepened after 2020 (Pospisil's descriptive slopes), so the trend options depend on this. |
| **E. Post-period end** | 2024-05 (before Staging Ground); last cohort with a complete window (2025-03 for 365 days, 2025-12 for 90 days) | Staging Ground (launched 2024-06; verify the date) changed how new askers post on Stack Overflow only, so after it the comparison sites stop being comparable for newcomers. |

**Primary specification** (for the memo, fixed now): `first_question` × `any_post_365d` × `did` × 2018-01 × 2024-05.

**Not in the grid, and why:**

- `account_created` newcomers: on the comparison sites most new accounts never post, so its
  outcome measures activation, not retention (stage 1 finding).
- `answer_365d`: becoming an answerer is a different construct from coming back. Kept for the
  "answerers" extension.
- Russian Stack Overflow as a control: Russia's own shock (from 2022-02-24) falls inside every
  365-day pre-period window and before every post-period cohort, so its pre/post contrast mixes
  war and ChatGPT. It enters only as reference point U below.
- Synthetic control: with two comparison sites there is no donor pool to weight.

## 4. Analysis

1. **The curve:** the 72 estimates sorted, with 95% intervals, and the choices marked
   underneath. Reference points (section 5) drawn on the same axis in a different marker.
2. **Which choices matter:** regress the 72 estimates on choice indicators; report the
   coefficients and each choice's share of the variance across specifications.
3. **Joint test** (Simonsohn, Simmons & Nelson 2020, forced-null bootstrap): for each
   specification, remove its estimated post-period level and slope change so the null holds;
   draw 500 moving-block samples of calendar months (block length 6, seed 20261211), the same
   months for every specification so their correlation is kept; recompute all 72 estimates per
   draw. Three statistics, each with a one-sided p-value in the direction of a drop,
   computed as (draws at least as extreme + 1) / (draws + 1): median effect, share of
   specifications significantly negative, Stouffer's Z.

**What would count as "the effect is robust":** all three joint p-values below 0.05 **and**
the median on-grid effect at least 3 percentage points in magnitude (smaller is not
meaningful for a product team against a ~40% baseline).

## 5. Study map

| | Pospisil (2026), `johnpospisil/stackoverflow-decline`, H4 part (b) | "Generative AI and interrupted peripheral participation" (Research Square, 2026) |
| --- | --- | --- |
| **Site** | Stack Overflow | **Not Stack Overflow:** AI and Data Science Stack Exchange (high exposure), against Statistics, Physics, Chemistry, Cooking and Travel |
| **Dump** | 2026-09-30 | 2025-12-31 |
| **Newcomer** | user whose first post on the site is a question | not defined in the paper |
| **Retained** | second post of any kind within 365 days (also 91) | "newcomer 1-yr retention"; activity counts comments too (not in our data) |
| **Pre / post cohorts** | 2019-01 to 2021-12 / 2023-01 to 2026-09 | 2018–2022 (all of 2022, partly treated) / 2023–2025 |
| **Counterfactual** | none: before/after on Stack Overflow (Kaplan–Meier) | none in the retention test: group means before and after |
| **Result** | 44.0% → 28.5% | 11.5% → 6.0% (−47%) in the algorithmic group; −1.8 points in the practice-based group |
| **Their verdict** | H4 "not supported" after Holm, **because part (a) failed** (first-time askers' share of questions rose); the retention part fell clearly | retention "falls by nearly half" |

**Reading:** the studies do not disagree about raw newcomer retention; both find a large
drop. Neither estimates it against a counterfactual for Stack Overflow, and the Research
Square figure is for different sites.

**Reference points (off-grid, computed on our data, drawn on the curve):**

- **P (Pospisil design):** Stack Overflow only, `first_post` restricted to question-first
  users, `any_post_365d`, 2019-01–2021-12 vs 2023-01–2025-03, raw difference. Should land near
  −15 points; if it doesn't, the pipeline is checked before anything else.
- **R (Research Square design, applied to Stack Overflow):** `first_post`, `any_post_365d`,
  calendar 2018-01–2022-12 vs 2023-01–2025-03 (partly treated pre-cohorts kept), raw
  difference.
  Labelled "their design, not their sites".
- **U (Russian Stack Overflow control):** `first_question`, `any_post_90d`, gap to Russian
  Stack Overflow, pre-period 2022-03 to 2022-08 (after Russia's shock, before ChatGPT),
  post 2022-12 to 2024-05.

## 6. What would make the conclusions wrong

- The comparison sites were exposed too (Pospisil finds them 31% below their own question
  trends), so `did` options understate the effect.
- Linear trends extrapolated three years can create or erase an effect on their own.
- Deleted posts and accounts are missing, and deletion of newcomers' posts rose after 2022.
- Staging Ground and other Stack Overflow changes are confounded with ChatGPT inside the
  post-period (option E only removes the largest one).

## 7. Deviations

*(Append dated entries after the lock: what changed, why, and whether it was decided before
or after seeing estimates.)*

### 2026-12-11: wrong file locked at `grid-v1` (process error, found after the estimates)

- **What happened:** the `docs: grid and study map` commit (`709ad76`, tag `grid-v1`) contains
  an earlier draft (180 specifications) instead of this document. This document was written at
  09:17 IST and was the one meant to be locked; the same grid was committed in code at
  `10e1e59` (09:19 IST), before the first estimate (09:20 IST).
- **Which grid the results follow:** this one, exactly as committed in code. The earlier draft
  was never implemented, and no estimate under it has been computed.
- **Why the earlier draft had been set aside, before any estimate:** its pre-periods ran to
  2022-11, which counts partly exposed cohorts as pre-period; its Russian Stack Overflow
  pre-period (from 2022-04) overlaps ChatGPT for every 365-day window; and it read the Research
  Square study as a Stack Overflow study.
- **When found:** after the stage 2 estimates were run. Nothing in the grid changed as a
  result; only this document was committed late. `grid-v1` is left in place (history is not
  rewritten), so anyone can compare the two; this document is tagged `grid-v1.1`.

### Changes from the Notion plan, decided before the lock

- "Pre-period starts after spring 2022" for Russian Stack Overflow is only possible with
  90-day outcomes, so Russian Stack Overflow moved from a grid option to reference point U.
- Permutation test replaced by the forced-null block bootstrap: with one treated site there
  is nothing to permute.
- `account_created` and `answer_365d` dropped from the grid (section 3).
- Newcomer table rebuilt from 2018 so the pre-period can match the published studies.

### 2026-12-11 (stage 4): two checks, no change to the grid

- **Staging Ground date verified:** Stack Overflow announced it was available to all new askers
  on 2024-06-04 (Stack Overflow blog, "Introducing Staging Ground"), so option E's cut at
  2024-05 arrivals stands. A small beta ran in 2022; it reached few askers and is not modelled.
- **Stage 1 chart redrawn:** `make all` redrew `stage1_raw_retention_by_cohort` from the
  newcomer table rebuilt from 2018 (section 1). It adds 2018–19 rows and leaves every existing
  row unchanged. Decided after the estimates, but no estimate uses that chart.

