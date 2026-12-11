# Retention, Reconciled

**How much of Stack Overflow's post-ChatGPT drop in newcomer retention is real, and how much
of it is a different kind of newcomer arriving?**

## TL;DR

- **The real effect is roughly 60–65% of the published figure.** Published studies report a
  raw before/after drop of about 15 points in one-year newcomer retention. Measured against
  reasonable counterfactuals, ChatGPT's effect is **about 10 points (−24%)** at the primary
  specification. Across 72 pre-registered specifications it ranges from −4.8 to −17.9 (median
  −9.2), and every 95% interval is below zero.
- **It's not who arrived.** Newcomers did change (longer questions, newer tags, older
  accounts), but those changes explain **+0.1 of a −12.5 point drop** (median 4% of the effect).
  The same kind of newcomer became less likely to stay.
- **So the product lever is what happens after the first question,** not who the site attracts.
  Track 90-day return monthly and 365-day return yearly, always against a benchmark of
  low-exposure sites.

![Raw drop of about 15 points, real effect of about 10, and almost none of it due to who arrived](reports/figures/headline.png)

**Read next:** [PM memo](docs/memo.md) (one page) · [Metric contract](docs/metric_contract.md) ·
[Full write-up](docs/findings.md)

**Built with:** DuckDB SQL over 65M posts on four Stack Exchange sites · difference-in-differences
with event studies · specification curve analysis with a forced-null block bootstrap ·
DiNardo-Fortin-Lemieux reweighting and an Oaxaca-Blinder check · power analysis · Python,
pytest, make.

## What this adds to existing research

| What existing work does | What this project adds |
| --- | --- |
| Reports **raw before/after** drops in newcomer retention: 44% → 29% on Stack Overflow (Pospisil, 2026); about −47% on AI and Data Science Stack Exchange ("Generative AI and interrupted peripheral participation", Research Square, 2026). | **A specification curve** of the counterfactual-adjusted effect across every reasonable analysis choice. Both published designs are run on the same data as reference points, and the raw figure is reproduced first (−15.0), so the gap between the raw drop and the effect is measured, not asserted. |
| Shows the newcomer pool changed, with questions getting longer and harder (Helic & Santos, 2026), but doesn't separate that from retention. | **A composition-versus-behaviour decomposition** of the retention drop, the labour-economics wage-gap method applied to newcomers. I didn't find one in the newcomer-retention studies I checked. |
| Leaves open which retention metric a product team should use. | **A metric contract and PM memo:** definitions tied to decisions, reporting rules, and a first A/B test with a power calculation. |

## What it means for current research

1. **The studies don't disagree; the raw numbers overstate the effect.** About 40% of the raw drop
   is a slide that began before ChatGPT plus a decline shared with low-exposure sites. A raw
   before/after figure shouldn't be read as ChatGPT's effect.
2. **The retention window and the end date drive the answer, not the definition of a newcomer.**
   A 90-day effect (−7.5 on average) and a 365-day effect (−10.7) aren't comparable, and the
   effect keeps growing through 2025. Studies should report both choices. The newcomer
   definition changes the estimate by 0.09 points.
3. **"Different people" doesn't explain the retention drop.** The newcomer mix did shift, but
   along traits that don't predict leaving. That points future work at behaviour (answerer
   supply, substitution by AI) rather than at who joins.
4. **Benchmarks matter and are imperfect.** Russian Stack Overflow, a comparison site in earlier
   work on post volume (del Rio-Chanona et al., *PNAS Nexus*, 2024), fell too (it shows only a −2.9 point effect). The maths sites were
   partly exposed, so benchmark-based estimates are likely conservative.

## Key results

![Newcomer retention effect across 72 pre-registered specifications](reports/figures/stage2_specification_curve.png)

**The curve.** Each dot is one specification (newcomer definition × outcome × counterfactual ×
pre-period start × post-period end). Dashed lines mark the published designs on the same data:
**P** is Pospisil's (−15.0), **R** is Research Square's design applied to Stack Overflow (−15.6),
and **U** is a Russian Stack Overflow control (−2.9). The joint bootstrap rejects "no effect"
(p ≈ 0.002). The retention window explains the most variation (26%).

![Raw retention change split into composition and unexplained parts](reports/figures/stage3_decomposition.png)

**The decomposition.** Post-ChatGPT newcomers are reweighted to the 2020–21 mix on 74 arrival
features. Composition is +0.1 points (95% interval +0.0 to +0.3) of the −12.5 point drop. Only
2.1% of post-period newcomers have no close pre-period match, and they retain like everyone else.

## How it was kept honest

- **Pre-registered:** the 72-specification grid and the decomposition plan were committed before
  their estimates were run. Every deviation is logged, including one disclosed process error (a
  superseded draft at tag `grid-v1`; the grid actually used was committed in code before the
  first estimate). Details are in the [full write-up](docs/findings.md#pre-registration-and-deviations).
- **Joint inference, not counting:** specifications are correlated, so significance comes from a
  forced-null bootstrap of the whole curve, not a count of significant estimates.
- **Arrival features only:** whether a first question got answered or closed is an outcome, so it
  is never used as a control.
- **Reproducible:** pinned versions, `make all` from parquet to every figure, and `make verify`
  checks a rerun against the committed numbers (stage 2 matched to within 1e-14). 47 tests.

**Limitations:** the design is observational, with one treated site; the dump has no deleted
posts, and newcomers' posts are deleted more often; unmeasured traits (AUC 0.61) sit in the
"unexplained" part; and Stack Overflow's own launches (Staging Ground, June 2024) mix into the
later cohorts. Full list: [How I could be wrong](docs/findings.md#how-i-could-be-wrong).

## Reproduce

```bash
make setup     # pinned versions (Python 3.11+)
make data      # once: download the Stack Exchange dump and convert it to parquet (~76 GB)
make all       # parquet -> every number and figure
make verify    # check the numbers match the committed ones
```

## Repo map

```
docs/      memo.md, metric_contract.md, findings.md (full write-up), grid.md (pre-registration),
           decomposition.md (stage 3 plan), data_log.md
sql/       all analysis SQL (DuckDB)
src/       pipeline: download, convert, newcomers, spec/curve (stage 2), reweight/composition (stage 3)
reports/   committed numbers and figures
tests/     unit tests on a fixture dump and synthetic panels, plus checks on the real data
```
