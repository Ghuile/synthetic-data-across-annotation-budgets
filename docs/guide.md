[Back to the review](../README.md) · [Worked example](example.md) · [Run the code](replay.md)

# Find a study or check a result

## Where to look in the supplement

[Open the 98-page PDF](../supplement/Synthetic_Data_Across_Annotation_Budgets_Supplementary.pdf). The page numbers below are starting pages. For a text-based route, use the tables and records in the last column.

| Section | Page | Question | Related files |
| --- | ---: | --- | --- |
| S1 | 1 | What did the search cover? | [Protocol](../companion/provenance/PROTOCOL.md) and [search flow](../companion/results/flow_r8.json) |
| S2 | 5 | How were reports and scores selected? | [Screening records](../companion/results/active_screen.csv) |
| S3 | 14 | Which additional real resources were involved? | [Control policy](../companion/provenance/r8/controls.md) |
| S4 | 16 | How do comparisons within a study differ? | [Fixed-budget pairs](../companion/results/C.csv) |
| S5 | 18 | What changes with budget spacing or target? | [Counts by scenario](../companion/results/r8_transitions.csv) |
| S6 | 24 | What was verified? | [Scope of checks](../companion/README.md#scope-of-checks) |
| S6, coverage check | 25 | What do Liu and CropCraft change? | [Scores and analysis](../sensitivity/README.md) |
| S7 | 27 | Which outcomes share a reference? | [Shared targets](../companion/results/shared_targets.csv) |
| S8 | 29 | What limits each family of studies? | [Control decisions](../companion/results/control_decisions.csv) |
| S9 | 34 | Which reports belong to each family? | [Index of 300 reports](../companion/results/study_index.csv) |
| References | 95 | Where did the scores come from? | [Score ledger](../companion/provenance/r6/score_evidence.csv) |

Some tables are large. If an online preview is incomplete, open the downloaded CSV in a text editor or import a copy into a spreadsheet as **UTF-8 text** with a comma separator. Keep identifiers and values as text so dates, fractions and leading symbols survive. Use the index to locate a publication by DOI. Historical discovery records preserve search strings and older URLs, including shortened links.

## Recount the main result

1. Find `comparable` in [the summary](../companion/results/r8_strata.csv). It contains 244 series from 18 families.
2. In [the individual records](../companion/results/current_members.csv), keep `scenario = all` and `design = A`. Each remaining `key` identifies one of the 244 series.
3. Count the `result` column. The first tested assisted pass came earlier in **65**, at the same budget in **93**, and later in **1**. In **85** the assisted score fell short at every observed budget. These four counts sum to 244.
4. Within the 65 earlier passes, group by `family`. The two largest groups have 44 and 9 series. Multiple outcomes can share a control. These are counts of related comparisons.

[The table of all measured minima](../companion/results/A.csv) includes a wider set of comparisons. Its 952 rows should not be used as the denominator for the comparable result. [Bracket estimates](../companion/results/B.csv) concern crossings between tested levels. [Pairs at a common budget](../companion/results/C.csv) answer how scores differ at that budget.

## Recount the two follow-up analyses

In [matched budgets](../companion/results/fixed_grid.csv), select `scenario = reference`. Of 188 complete, shared grids, 112 have `uniform = 1`. Their assisted scores improved at every measured budget. Of these, 43 reached the target earlier and 69 reached it at the same budget.

In [the scenario records](../companion/results/r8_thinning.csv), count `result = smaller` separately for each `mode`. Each of these rows in the summary describes the same 112 series.

| Mode | What changed | Earlier passes |
| --- | --- | ---: |
| `full` | Original target and every measured budget | 43 |
| `edges` | Original target, only the first and last budget | 16 |
| `one` | Every measured budget, target relaxed by one point per 100 | 58 |

The last two scenarios each change one aspect of the original comparison. The easier target produced 17 newly earlier passes and lost two. [See the full transitions](../companion/results/r8_transitions.csv).

## Check the two later reports

Pages 25 and 26 describe two reports missed by the original search. [The coverage check](../sensitivity/README.md) explains the two examples and the decision to keep them outside the retrieved sample. Neither changes the count of 300. For entry 243 in the original study index, use the evidence link for the arXiv copy.

## Citation

Vasileios Nikolaou. *Synthetic Data Across Annotation Budgets*. Supplementary material, numerical companion and sensitivity analysis, version `1.0.0-rc.12`. Numerical snapshot `ICLAMP-R8-20261227-B`. [Machine-readable citation](../CITATION.cff) · [Use and attribution](../LICENSES.md).

When using an individual measurement, also cite the study and the table or page identified in its score record. The public-facing supplement omits the contact email and describes this folder layout. The calculations and the underlying study records retain their original edition.
