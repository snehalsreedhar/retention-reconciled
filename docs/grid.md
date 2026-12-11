# Specification grid and study map (pre-registration)

**Status: DRAFT, not yet committed.** Once committed, this file is frozen: changes after any
post-period effect estimate has been run go in the deviations log at the bottom, dated, with
the reason.

## What was known before this grid was fixed

Honest accounting of what had already been seen, so a reader can judge how much the grid
could have been tuned to it:

- **Our own raw rates (stage 1 chart).** Stack Overflow, first question, any post within
  365 days: 43.8% for arrivals before 30 Nov 2022, 30.9% for Dec 2022 – Mar 2025 arrivals.
  The comparison sites' raw monthly rates were also visible. No difference-in-differences,
  event study or other effect estimate had been run.
- **The published headline numbers** below (Pospisil 44.0% → 28.5%; Du et al. "nearly half").

## The estimand

The change in the probability that a Stack Overflow newcomer is retained, for newcomers
arriving after ChatGPT's release (30 Nov 2022) versus before, in **percentage points**.
Relative change (%) is reported alongside. Unit of analysis: site x monthly arrival cohort,
weighted by cohort size (equivalent to a newcomer-level linear probability model).

## The grid: 5 choices, 180 specifications

| # | Choice | Options | Why each option is reasonable |
| --- | --- | --- | --- |
| 1 | **Who is a newcomer** | `first_question` (first question ever, earlier answers allowed) · `first_post_is_question` (first post ever is a question; Pospisil's definition) · `first_post` (first post of either type) | All three appear in the literature and in product dashboards. They differ on whether people who answered before asking count as new. |
| 2 | **What counts as retained** | `any_post_365d` · `any_post_90d` · `answer_365d` | One-year "posts again" is the headline metric in both studies; 90 days is Pospisil's second horizon; answering within a year captures moving from the periphery to contributing, the mechanism in Du et al.'s framing. |
| 3 | **Comparison** | `none` (before vs after, Stack Overflow alone; Pospisil's design) · `math` (Mathematics + MathOverflow) · `ru_so` (Russian Stack Overflow) · `all` (all three) | Russian SO had limited ChatGPT access at launch; maths sites were less exposed because 2022–23 ChatGPT was weak at mathematics. Both are used as controls in prior work (del Rio-Chanona et al.). `none` is included because a published estimate uses it. |
| 4 | **Pre-period** (arrival months) | `2020-01..2022-11` (all available) · `2021-01..2022-11` (recent) · `2020-01..2021-12` (skips 2022, closest to Pospisil's 2019–21) | Longer pre-periods are more precise; shorter ones are less exposed to old trends; skipping 2022 avoids Copilot's mid-2022 launch and mimics a published window. **With `ru_so` or `all`, Russian SO's pre-period always starts 2022-04** (after the February 2022 invasion and sanctions shock). |
| 5 | **Post-period end** (arrival months) | `2025-03` (last cohort with a full year of follow-up) · `2024-05` (before Staging Ground changed how new askers post, 2024-06-04) | Staging Ground is a platform change that could move newcomer retention by itself; Pospisil fixed this split in advance. |

Pre-period options do not apply to `ru_so` on its own: both of its sites are compared only
from 2022-04, so its three pre-period options would be the same specification. Counting it
once: 3 newcomer x 3 retained x 2 post-period x (3 comparisons x 3 pre-periods + 1 for
`ru_so`) = **180 specifications.** The post-period always starts with December 2022 arrivals.

### Held fixed (not grid choices)

- **Estimator.** `none`: difference in cohort-size-weighted mean retention, post minus pre.
  Comparison designs: two-way fixed-effects difference-in-differences on site x month cells
  (site and month fixed effects, weighted by cohort size), plus an event study with monthly
  leads and lags to check pre-trends. Synthetic control is not used: with at most three
  comparison sites there is no meaningful donor pool.
- **Uncertainty.** 95% intervals from a moving-block bootstrap over arrival months (block of
  3 months, 1,000 draws), resampling all sites' months together.
- **Joint test of the curve.** Re-run every specification with placebo break dates inside its
  own pre-period (every month leaving at least 12 months either side) and compare the median
  observed estimate with the distribution of placebo medians (Simonsohn, Simmons & Nelson
  2020, adapted to an observational break). `ru_so` specifications have only 8 pre-period
  months, so they cannot take part; the joint test is reported with them excluded.
- **Arrivals from 2020.** The newcomer table starts in 2020, so Pospisil's 2019 arrivals are
  out of reach; option 4c is the closest window.

### Considered and left out

- **`account_created` as a newcomer definition.** It mostly measures whether an account ever
  becomes active, not whether a poster returns, and on the comparison sites most new accounts
  never post (2.5% of MathOverflow accounts do within a year), probably because joining the
  wider network creates them. Comparing it across sites would compare different things.
  Reported once as a sensitivity check, outside the curve.
- **Question-only retention.** Asking is the very behaviour ChatGPT substitutes for, so it
  falls almost by construction; `any_post` already includes it.
- **Spanish, Portuguese and Japanese Stack Overflow** as controls: they had full ChatGPT access.

## Study map

| Study | Newcomer | Retained | Comparison | Pre-period | Post-period | Headline | Nearest grid point |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Pospisil, *stackoverflow-decline* (2026), H4 part (b) | First post on SO is a question | Any post within 91 and 365 days (Kaplan–Meier, censored at 2026-09-30) | None (cohort before vs after) | 2019-01..2021-12 arrivals | 2023-01..2026-09 arrivals (dump 2026-09-30) | 44.0% → 28.5% at 365 days (−15.5 pts) | `first_post_is_question` · `any_post_365d` · `none` · `2020-01..2021-12` · `2025-03` |
| Du et al., "Generative AI and interrupted peripheral participation" (Research Square, 2026) | Not stated in the public abstract | "One-year retention", activity not stated | Seven Stack Exchange communities, 2016–2025, difference-in-differences with event studies; wild-cluster bootstrap | Not stated | Not stated | Newcomer one-year retention falls "by nearly half" | `any_post_365d` with a comparison design; newcomer definition unknown, so shown as a band across options 1a–1c |

**Gaps between the map and the studies, stated up front:** Pospisil uses 2019 arrivals, a
later dump and Kaplan–Meier censoring where we require complete windows; Du et al.'s choices
are known only from the abstract. Their points on the curve are approximations and will be
labelled as such.

### Note on what the published "disagreement" is

Pospisil's H4 is **not supported** after the pre-registered Holm correction, but H4 bundled
two parts: (a) first-time askers falling *more than* all questions, and (b) lower return
rates. Part (b) fell sharply (44.0% → 28.5%); the family failed because part (a) went the
other way (first-time askers' share of questions rose) and a multi-part family takes its
largest part p-value. So the two studies do not disagree that retention fell. They differ in
**design** (no comparison vs difference-in-differences), **magnitude** (about −35% vs about
−50%), and what was tested. The curve therefore asks: how large is the retention effect
across reasonable choices, and which choices move it?

## Deviations log

_Empty. Add dated entries here for any change made after the first effect estimate._
