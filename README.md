# Retention, Reconciled

Published work agrees that Stack Overflow's newcomer retention fell sharply after ChatGPT, but
every published figure is a raw before/after difference. This project asks how much of that
drop survives reasonable counterfactuals (the slide that began before ChatGPT, and the fall on
comparison sites), and how much of it is a different kind of newcomer arriving versus
newcomers behaving differently.

**Headline.** Across 72 pre-registered specifications, ChatGPT's effect on Stack Overflow's
newcomer retention ranges from **−4.8 to −17.9 percentage points** (median −9.2; primary
specification −10.0, or 24% below the counterfactual). The retention window matters most. The
raw before/after drop is **15.0 points**, and essentially **none of the drop reflects who
arrived rather than how they behaved**: +0.1 of a −12.5 point drop, and a median 4% of the
effect.

**Read first:** [PM memo](docs/memo.md) (one page) · [Metric contract](docs/metric_contract.md)
(which retention definitions to use, and why)

## The curve

![Newcomer retention effect across 72 pre-registered specifications](reports/figures/stage2_specification_curve.png)

Each dot is one specification: newcomer definition × retention outcome × counterfactual ×
pre-period start × post-period end ([`docs/grid.md`](docs/grid.md)). The dashed lines mark the
published designs, run on the same data: **P**, Pospisil's before/after design (−15.0); **R**, the
Research Square design applied to Stack Overflow (−15.6; their own figure is for AI and Data
Science Stack Exchange); and **U**, a Russian Stack Overflow control (−2.9 on 90-day retention,
which shows Russian Stack Overflow fell too). Every interval is below zero, and the joint
forced-null bootstrap rejects "no effect" (one-sided p ≈ 0.002 on all three statistics). The
retention window explains 26% of the spread, the post-period end 11% and the counterfactual 7%.
The newcomer definition explains nothing, and interactions explain the remaining 53%: the most
extreme estimates all extend a gap trend fitted on 17 post-COVID months.

## The decomposition

![Raw retention change split into composition and unexplained parts](reports/figures/stage3_decomposition.png)

DiNardo-Fortin-Lemieux reweighting on 74 arrival features (tags, question length, code, timing,
account age; never answered or closed status, which are outcomes). Post-ChatGPT newcomers
(December 2022 to May 2024) are reweighted to the July 2020 to November 2021 mix. The raw
one-year drop is −12.5 points (44.5% → 32.0%). Composition accounts for +0.1 of it (95%
month-bootstrap interval +0.0 to +0.3), or −0.4 when valued at pre-period retention. The
remainder is unexplained. **Common support:** 2.1% of post-period newcomers (6,387) have no close
pre-period match, and they retain like
everyone else (32.3% against 32.0%). For 2024-06 to 2025-03 arrivals the share is 5.5%, and
composition offsets part of a larger drop (+1.4 of −19.5). Split the stage 2 *effect* instead of
the raw drop and the median composition share is 4% across 18 specifications
(details under Stage 3 below).

## Pre-registration and deviations

The specification grid ([`docs/grid.md`](docs/grid.md)) and the decomposition plan
([`docs/decomposition.md`](docs/decomposition.md)) were committed before their estimates were
run. Every departure is logged there, with whether it was decided before or after seeing
results:

- **Wrong file at tag `grid-v1`** (process error, found after the stage 2 estimates). The tag
  holds a superseded draft. The grid actually used was committed in code (`10e1e59`) a minute
  before the first estimate, and is documented and tagged `grid-v1.1`. No grid choice changed.
- **Changes from the original plan, all before the lock:** Russian Stack Overflow moved from a
  grid option to a reference point (its own 2022 shock overlaps every 365-day pre-period); a
  forced-null block bootstrap replaced the permutation test (one treated site, so nothing to
  permute); account-creation newcomers and answer-based retention left the grid; the newcomer
  table was rebuilt from 2018.
- **Stage 3:** one primary point estimate was seen while timing the code, before the plan was
  committed. Nothing in the plan changed after it.
- **Stage 4:** `make all` redrew the stage 1 chart from the 2018 table (the committed one was
  drawn before the rebuild). It adds 2018–19 rows and leaves every existing row unchanged.
  Staging Ground's launch to all new askers was confirmed as 2024-06-04, which matches the
  grid's post-period cut.

## How I could be wrong

- **Observational design, one treated site.** The effect rests on the counterfactual. Against the
  maths sites, Stack Overflow had already drifted about two points lower over 2018–21; the trend
  options absorb that, but a linear trend extended for years can create or erase an effect.
- **Contaminated controls.** The maths sites were partly exposed too (Pospisil finds them 31%
  below their own question trends), so benchmark-based estimates may understate the effect.
  Russian Stack Overflow is a weak control (U above).
- **Deleted content is missing.** Newcomers' posts are deleted more often, and the share keeps
  rising (Pospisil: 33.5% of 2017 questions deleted against 52.9% of 2026 questions), so every
  metric here is computed on survivors.
- **Unobserved composition.** Arrival features predict individual retention only modestly (AUC
  0.61). A shift in skill, motivation or having tried ChatGPT first would sit in the
  "unexplained" part, not in composition.
- **Confounded launches.** Staging Ground (all new askers, 2024-06-04) and the Gemini-based
  Question Assistant (announced January 2025) fall inside the later cohorts. The post-period-end
  option removes only the first.
- **My reading of other studies.** The Research Square paper doesn't define "newcomer", so
  reference point R uses my best reading of its design.
- **Newer work.** A check on 2026-12-11 found no newer counterfactual estimate of newcomer
  retention. Recent related work studies expert contributors (Ching, University of Auckland,
  2026) and question content (Helic & Santos, *Journal of Systems and Software*, 2026).
  Re-check before publishing.

## Reproduce

Needs Python 3.11+ (results were reproduced with 3.12) and the 7-Zip command line (`7z`, or
`7zz` from `brew install sevenzip`, on PATH, or set `SEVENZIP` to its full path).

```bash
make setup     # pinned versions from requirements-lock.txt
make data      # once: download the dump and convert it to parquet (~76 GB on disk)
make all       # parquet -> newcomer tables -> every number and figure in this README
make verify    # check the numbers match the committed ones
```

`make all` reruns only what changed upstream (`make -B all` forces everything). Stage 2 caches
one JSON per specification, plus the joint test, in `cache/stage2/<fingerprint>/`. The
fingerprint covers the cohort panel and the estimation code, so changing either re-estimates and
changing a figure doesn't. Stage 3 caches its 500 bootstrap draws in `cache/stage3/`, keyed by
draw number only, so run `make clean-cache` after changing stage 3 code. If DuckDB runs out of
memory building Stack Overflow's newcomer table (it did on a 4 GB machine), pass
`NEWCOMERS_ARGS="--memory-limit 2GB"` to `make`.

**Checked on 2026-12-11** (Linux arm64, Python 3.12.16, the versions in
`requirements-lock.txt`): `make all` rebuilt the newcomer tables for the three comparison sites,
then stages 1–3. Every committed stage 2 and stage 3 CSV and JSON reproduced (`make verify`;
stage 2 to within 1e-14), and the stage 1 table gained its 2018–19 rows (see Deviations). On that 4 GB test machine Stack Overflow's own newcomer table ran out of memory, so the
existing one was used for that run. Stage 2 takes about 5 seconds (1 second from cache), and
stage 3 about a minute with its bootstrap cached. Figures aren't byte-compared, because PNG
output depends on platform fonts. `pytest -q` runs 47 tests: unit tests on a tiny fixture dump
and synthetic panels, then data checks on the real parquet.

The dump release and site list live in `src/retention/config.py`. Exact files, checksums and row
counts are in [`docs/data_log.md`](docs/data_log.md).

## Repo layout

```
src/retention/   download, convert, watermark filter, data checks, newcomers, spec/curve
                 (stage 2), reweight/composition (stage 3), verify
sql/             all analysis SQL (DuckDB)
tests/           unit tests on a tiny fixture dump and synthetic panels + checks on the real parquet
reports/         numbers (stage2/, stage3/) and the figures used in this README
docs/            memo, metric contract, data log, pre-registered grid, decomposition plan
data/, cache/    not in git: raw .7z archives, converted parquet, cached estimates
```

## Data

Stack Exchange data dump (community release), `Posts` and `Users` only, for Stack Overflow
plus three candidate comparison sites (Russian Stack Overflow, Mathematics, MathOverflow).
Spanish, Portuguese and Japanese Stack Overflow are excluded on purpose: they had full ChatGPT
access, so they can't serve as controls.

Per site, the conversion produces:

| Table | Rows | Columns | Why |
| --- | --- | --- | --- |
| `posts_slim` | every question and answer, all years | Id, PostTypeId, ParentId, OwnerUserId, CreationDate | Who posted what, when: newcomer status and retention outcomes |
| `posts_text` | questions since 2020 | Id, OwnerUserId, CreationDate, Title, Tags, Body | Raw material for arrival features |
| `users` | every account | Id, CreationDate | The account-creation newcomer definition |

**Data caveats.** Deleted posts are missing from the dump, and newcomers' posts are deleted
more often than veterans', so newcomer metrics are computed on survivors. Fabricated
"watermark" rows inserted into some 2025 releases are removed and counted.

## Findings by stage

### Stage 0: Data

The data come from the 2026-03-31 community release of the Stack Exchange data dump
(archive.org item `stackexchange_20260331`); all four archives match archive.org's MD5s.
Converting `Posts` and `Users` gives 60.2M Stack Overflow questions and answers (all years)
and 31.0M users, against 0.98M posts and 0.56M users for Russian Stack Overflow, 3.93M and
1.59M for Mathematics, and 0.37M and 0.50M for MathOverflow. No watermark rows turned up on
any site, and every site uses the older `<a><b>` tag format. The data checks needed almost no
tolerance: every answer points to a question in the dump, and only 3 of 64M owned posts
(1 on Stack Overflow, 2 on Mathematics) point to an owner missing from `Users`. What the dump
cannot show matters more: 1.7–4.5% of posts have no owner because the account was deleted, and
deleted posts are absent altogether, a share that keeps rising (Pospisil 2026 reports 33.5% of
2017 Stack Overflow questions deleted against 52.9% of 2026 questions). One deviation from the
plan: post ids, types, owners and dates are kept for every year, not just from 2020, because
deciding who is a newcomer needs each user's full history.

### Stage 1: The newcomer table

![Raw newcomer retention by arrival month](reports/figures/stage1_raw_retention_by_cohort.png)

`sql/newcomers.sql` builds one row per site x newcomer definition x user, for arrivals from
2020 onward: arrival date, first-question features fixed at the moment of posting, and
retention outcomes (any post / question / answer within 90 and 365 days). An outcome is NULL
unless its whole follow-up window lies inside the dump.

On Stack Overflow the table holds 1.47M first-question newcomers, 1.93M first-post newcomers
and 19.6M new accounts arriving since January 2020. Under the main definition (first question,
any post within a year), 43.8% of newcomers who arrived before ChatGPT's release came back,
against 30.9% of those arriving from December 2022 to March 2025. The monthly rate fell from
about 47% in early 2020 to about 23% in early 2025, but it was already sliding before ChatGPT
(to about 40% by late 2022). Stack Overflow moved with Russian Stack Overflow and Mathematics
until late 2022 and has sat below both since mid-2023; Russian Stack Overflow itself declined
steadily through 2020–22, which matters if it is used as a control. The newcomer pool also
shrank about eightfold, from 31.6k new askers in January 2020 to 3.8k in March 2025, so who
arrives has changed as much as whether they stay (stage 3). The definition matters too: by
account creation the rate falls from 13.7% to 3.7%, and on the comparison sites most new
accounts never post at all, which is why that definition is left out of the stage 2 grid.
These are raw rates, not effects.

### Stage 2: The specification curve

![Newcomer retention effect across 72 pre-registered specifications](reports/figures/stage2_specification_curve.png)

The published figures for newcomer retention are raw before/after differences, and on our
data both designs reproduce: Pospisil's gives 44.0% → 29.0% (−15.0 points, against 28.5% in
his paper), and the Research Square design applied to Stack Overflow gives −15.6. Across the
72 pre-registered specifications in [`docs/grid.md`](docs/grid.md) (newcomer definition,
retention outcome, counterfactual, pre-period start, post-period end), the effect of ChatGPT
on Stack Overflow newcomer retention ranges from −4.8 to −17.9 points, with a median of −9.2:
roughly 60% of the raw drop survives a counterfactual, and the rest is the slide that had
already begun and the decline shared with the maths sites. All 72 intervals lie below zero,
and the joint forced-null bootstrap rejects "no effect" on all three pre-registered
statistics (one-sided p ≈ 0.002, the smallest 500 draws allow), so the drop is robust by the
pre-registered rule. The primary specification (first question, any post within a year,
gap to the maths sites, 2018 to May 2024) gives −10.0 points (−11.6 to −8.3), or 24% below
what retention would otherwise have been. Which choice matters most is the retention window
(90 days: −7.5 on average; 365 days: −10.7), then where the post-period ends (to May 2024:
−8.7; to March 2025: −10.7), because the effect keeps growing; the newcomer definition makes
no difference. Interactions account for over half of the spread: the most extreme estimates
(down to −17.9) all extend a gap trend fitted on only 17 post-COVID months, which is the
choice a reader should argue about. The event study breaks at December 2022 and keeps
deepening through May 2024; against the maths sites, Stack Overflow had drifted about two
points lower over 2018–21, which the trend options absorb. Russian Stack Overflow is a weak
control: measured against it, the 90-day effect is only −2.9 points (−3.8 to −1.9), against
−4.8 to −12.4 on the grid, so it fell too. One process note: tag `grid-v1` holds a superseded
draft locked by mistake; the grid actually used was committed in code before any estimate
and is documented, with the timeline, under Deviations in `docs/grid.md` (tag `grid-v1.1`).

![Event study at the primary specification, by counterfactual](reports/figures/stage2_event_study.png)


### Stage 3: Composition versus behaviour

![Raw retention change split into composition and unexplained parts](reports/figures/stage3_decomposition.png)

Stack Overflow's newcomers did change after ChatGPT. Compared with first-question newcomers
who arrived from July 2020 to November 2021, those arriving from December 2022 to May 2024
wrote longer questions (median body 1,084 → 1,307 characters, then 1,643 for June 2024 to
March 2025 arrivals), used more tags, asked fewer Python questions (19.1% → 16.4% of first
questions), more often used a tag never used before ChatGPT (1.8%, then 5.0%) and more often
came from accounts over a year old (21.3% → 25.6%). The shifts are modest (largest
standardized difference 0.22, then 0.47), and longer questions and older accounts appear on
Mathematics too (median body 812 → 1,005; accounts over a year 11.2% → 16.5%). But they don't
predict lower retention. Reweighting post-period newcomers to the pre-period mix
(DiNardo-Fortin-Lemieux, 74 arrival features; plan in [`docs/decomposition.md`](docs/decomposition.md))
leaves the drop essentially intact: of the −12.5 point raw change in one-year retention
(44.5% → 32.0%), composition accounts for +0.1 points (95% month-bootstrap interval +0.0 to
+0.3), so the mix moved very slightly toward newcomers who stay; valued at pre-period
retention instead, it is −0.4 points (3%). A linear Oaxaca-Blinder decomposition gives the
same two numbers (+0.2 and −0.4). The answer holds for 90-day retention (+0.2 of −9.3
points), stays within a point for asking again (−0.8 of −13.2, 6%), doesn't move with
trimming (at most 0.04 points), and for the June 2024 to March 2025 cohorts composition
offsets part of a larger drop (+1.4 of −19.5). The 2.1% of post-period newcomers with no close
pre-period match retain like everyone else (32.3% against 32.0%).

![Composition-adjusted retention series and stage 2 effects](reports/figures/stage3_robustness.png)

Splitting the stage 2 effect rather than the raw drop gives the same answer, with one
twist. With every site's arrival months reweighted to that site's own reference mix, the 18
specifications that can be rebuilt (first question, pre-period from July 2020) move from
−4.8 to −17.9 points to −5.0 to −16.6, the median from −9.2 to −8.8, and every interval stays
below zero; the median composition share is 4%. Against the maths sites about a sixth of the
effect is composition (median 17%, at most 2.3 points), but it is the comparison sites'
composition: Mathematics' newcomers shifted toward ones who stay, so at the reference mix its
December 2022 to May 2024 retention would have been 35.1% instead of 36.9%, while Stack
Overflow's barely moves (31.1% instead of 31.4%). Against Stack Overflow's own trend,
adjusting makes the any-post effects 1.0 to 1.6 points larger, because part of the slide
before ChatGPT was composition (at the 365-day, May 2024 specification the fitted pre-trend
flattens from −0.22 to −0.20 points a month). So, as far as arrival features can measure,
the drop is the same kind of newcomer becoming less likely to stay, not a different kind
arriving. Two limits: the features predict individual retention only modestly (AUC 0.61 in
the reference period), so any shift in unmeasured traits (skill, motivation, whether they
tried ChatGPT first) sits in the unexplained part; and deleted first questions are missing
from the dump, so the post-period pool may look stronger than it was. One process note: a
single primary point estimate was seen while timing the code, before the plan was committed;
it is logged in the plan, and nothing in the plan changed after it.

### Stage 4: Metric contract, memo and write-up

The [metric contract](docs/metric_contract.md) turns stage 2's "which choices matter" into
definitions. Newcomer = first question, because the definition doesn't move the estimate, so it
is chosen for the decision it supports. **90-day return** is the operating metric for monthly
monitoring and experiments, and **365-day return** is the headline. The two aren't
interchangeable: the 90-day effect is about 3 points smaller. Effects are always reported
against the maths-site benchmark, with the post-period end stated, and mix-adjusted retention
is shown beside raw retention because composition, though near zero so far, moved by +1.4
points for the latest cohorts. The [memo](docs/memo.md) proposes a first A/B test: a 24-hour
"first-timer" feed for answerers, switched on and off by week because answerer attention is
shared. Its primary metric is 90-day return. At 2025's volume (about 2,400 first-time askers a
month, 18.5% returning within 90 days), a 2-point lift needs about 5,900 askers per arm, roughly
five months of arrivals. So the experiment metric has to be the 90-day one.
