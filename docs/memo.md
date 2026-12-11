# Newcomer retention after ChatGPT: what's real, and what to track

**To:** Stack Overflow community product team (exercise) · **From:** Snehal Sreedhar ·
**Date:** 2026-12-11

**Bottom line.** About 60% of the published drop in newcomer retention survives reasonable
counterfactuals. First-time askers are about **10 points (24%) less likely to come back within a
year** than they would have been without ChatGPT. That's the primary estimate; the range across
72 specifications is 5–18 points, against a raw before/after drop of 15. **Almost none of it is a
different kind of newcomer:** the same kind of asker is less likely to return. So the lever is
what happens after the first question, not who we attract. Track 90-day return monthly and
365-day return annually, always against a benchmark of low-exposure sites, never against 2021.

**Why the published numbers look bigger than the effect.** The studies don't actually disagree:
both find a raw drop of about 15 points, and the same design reproduces it on our data (44.0% →
29.0%). What they leave out is (1) a slide that started before ChatGPT (about 47% → 40% over
2020–22) and (2) the fall on low-exposure maths sites. Removing those leaves −10.0 points at the
primary specification (365-day return, gap to the maths sites, cohorts to May 2024). The choice
that moves the answer most is the retention window (90 days: −7.5; 365 days: −10.7), then the end
date: the effect keeps deepening into 2025. Whether "newcomer" means first question or first post
makes no difference.

**How much is composition.** Newcomers did change. Their first questions got longer and used
newer tags, and more of them came from older accounts. But those traits don't predict lower
retention. Reweighting post-ChatGPT newcomers to the 2020–21 mix explains +0.1 of a −12.5 point
drop (−0.4 under the other reference); across 18 specifications, composition's median share of
the effect is 4%. *Caveat:* the features predict retention only modestly (AUC 0.61), so a shift in
unmeasured traits (skill, having tried ChatGPT first) would show up as "unexplained". Deleted
first questions are also missing, so the true pool may be weaker than the observed one.

**What to track** (full definitions in the [metric contract](metric_contract.md)):

| Metric | Cadence | Read it as |
| --- | --- | --- |
| 90-day return of first-time askers | Monthly; experiment readouts | Operating metric. Understates the yearly effect; don't compare it with 365-day numbers. |
| 365-day return | Annual | Headline, comparable with outside studies. |
| Asked again in 365 days | Quarterly | Diagnostic: is AI replacing the second question? |

Report each one against the maths-site benchmark, with mix-adjusted retention beside raw
retention and completed windows only. Mark launches like Staging Ground (all new askers,
2024-06-04) on every chart.

**The A/B test I'd run first.** *Hypothesis:* because behaviour, not mix, drives the drop, and
ChatGPT also thinned answerer supply, a fast, useful first answer brings askers back. *Treatment:*
for 24 hours, show first-time askers' questions in a "first-timer" feed to answerers active in the
same tags. *Design:* randomising askers would leak, because answerer attention is shared, so
treated questions draw answers away from control ones. Instead, switch the feed on and off by week
for all first questions, and assign askers by the week of their question. *Primary metric:* 90-day
return. *Mechanism check:* share with a first answer within 24 hours. *Guardrails:* median time to
first answer on everyone else's questions, and the share of first questions closed or deleted
within 7 days. *Size:* in 2025 about 2,400 people a month asked their first question, and 18.5%
came back within 90 days. Detecting a 2-point lift at 80% power takes about 5,900 askers per arm,
or five months of every first-time asker before the 90-day wait. So 2 points is the smallest lift
worth testing for, and a 365-day primary metric isn't feasible.

**What could make this wrong:** the design is observational; the maths sites were partly exposed
too (so the effect may be larger); and Stack Overflow's own launches after May 2024 are mixed into
the later cohorts.
