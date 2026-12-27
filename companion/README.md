# Synthetic Data Across Annotation Budgets

Numerical companion to the review by Vasileios Nikolaou, London South Bank University. Edition **1.0.0-rc.10**, ICLAMP-R8-20261227-B. The [retrospective amendment](provenance/r8/AMENDMENT.md) is dated 27 December 2026. The English-language evidence window remains 1 January 2016 to 9 December 2026. The repository field in config/release.yaml preserves the historical project identifier. It does not establish access to this edition.

## Run offline

Extract into a new folder. From its root run these commands with CPython 3.13.0, the standard library and assertions enabled. Leave PYTHONOPTIMIZE unset. No network, package installation or repository is needed.

```sh
python -B scripts/snapshot.py
python -B scripts/reproduce.py --config config/release.yaml --output build/reproduction
python -B scripts/crosscheck.py
python -B scripts/build_documents.py
python -B scripts/snapshot.py
```

Expect both inventories to verify, all tests to pass, zero differences from the [expected outputs](provenance/expected.json), agreement on individual series and pairs, and export of the display fragments to `build/displays/`. This exports TeX and SVG inputs only. The article, supplement and typesetting system are separate. Machine details, paths and time vary in `build/reproduction.run.json`. Use a new extraction for another complete run.

The calculation derives results from observations and decisions. Tests read only newly generated files. The strict run compares all 114 outputs by SHA-256. To investigate changes, repeat the second command with `--exploratory` and a new `--output build/trial`. This skips output hash comparison while retaining the protocol, edition and tests. Exploratory output does not certify a replay.

## Follow a result to its source

- [A](results/A.csv) compares the first tested positive budgets reaching a common target in the preferred direction. The largest eligible positive real-only budget supplies the reference score in these series. An earlier pass is possible. A tie means equal tested minima. It does not establish statistical equivalence.
- [B](results/B.csv) estimates a crossing inside an adjacent strict bracket. [C](results/C.csv) compares compatible pairs at a common positive downstream budget. A fixed-budget comparison alone cannot establish a reduction in the tested minimum.
- [Matched grids](results/fixed_grid.csv), [joint outcomes](results/bundle_outcomes.csv) and [sensitivity memberships](results/current_members.csv) preserve dependence. [Thinning](results/r8_thinning.csv) holds the target fixed. [Relaxation](results/target_sensitivity.csv) changes it. Check [shared references](results/shared_targets.csv) and [real input channels](results/resource_points.csv) before interpreting apparent reductions. These percentages describe measured downstream labels only. They cannot establish net labour or project savings.
- Use the [claim map](results/claim_map.csv) and [additional selectors](results/r8_claims.csv) to locate a table and subset. Join [cell links](results/claim_links.csv) to the [observations](data/grid_observations.csv) on key and, for C, budget. Follow report_id to the [study index](results/study_index.csv) and cell IDs to the [score ledger](provenance/r6/score_evidence.csv). Publication and extraction editions can differ. [Column definitions](provenance/r8/dictionary.csv), [new input definitions](provenance/r8/columns.csv) and [analysis definitions](results/r8_dictionary.csv) describe the fields.

## Changes in this edition

The targeted review added eight reports, bringing the total to 300 reports in 298 families. Five new reports contribute quantitative comparisons. The comparable results contain 244 measured series, 130 strict crossing brackets and 3,701 fixed-budget pairs. The assisted minimum is earlier in 65 series. Of the 112 series with uniform gains on a complete common grid, 69 reach the target at the same measured minimum. These are counts of related comparisons.

- The four Ghiasi and six MosaicFusion LVIS comparisons retain uncertainty about checkpoint selection and validation tuning. Two real controls credited to MosaicFusion also appear under Gen-n-Val. The ten InsMix comparisons use foreground pixel Dice, including two declines. See the [control decisions](provenance/r8/controls.csv).
- The [active grid](data/grid_observations.csv) retains two unfiltered Lin COCO series, 12 TMI pairs with explicit backbones and four standalone Zhao Copy-Paste LVIS pairs. The [held grid](provenance/r8/excluded_grid.csv) and [source records](provenance/r8/excluded_scores.csv) preserve three Lin VOC series and 24 TMI pairs for sensitivity analyses. The [original LVIS selection record](provenance/r3/selection_scenarios.csv) still contains the restored pairs. The other 42 Zhao LVIS pairs remain conditional. The TMI and FreeSeg comparisons contribute only to practical evidence.
- Five MPAD series remain qualified. The disputed five-shot COCO aggregate comparison stays practical only, with the reported value of 13.5 retained. The three lower-budget pairs remain comparable.
- Ten AeroGen comparisons from Table 7 have an omission check. The SkyScenes analysis uses the main table for Rein and [checks the supplement values](results/alternate_scores.csv) separately. In both Dieter mixed-training series the first observed assisted pass is at 0.2%. The earlier 0.1% level has no score.
- The [changes by identifier](results/delta_by_id.csv) distinguish the 51 pairs from newly included reports from the four restored pairs in an existing report. The current C_no_additions analysis retains the latter four. See the [policy scenarios](results/r8_policy.csv) for alternative assumptions.
- The [score bounds](results/r8_bounds.csv) describe possible outcomes for individual series. They give neither probabilities nor a simultaneous range for all series. A measured minimum can be unresolved under perturbation when an earlier level is unscored.

## Review history

The [working protocol](provenance/PROTOCOL.md) was unregistered. Preserve the [early changes](provenance/AMENDMENTS.md), [R1](provenance/R1_AMENDMENT.md), [R3](provenance/R3_SCIENTIFIC_AMENDMENT.md), [R5](provenance/R5_DESCRIPTIVE_ANALYSES.md), [R6](provenance/r6/R6_AMENDMENT.md), [R7](provenance/r7/AMENDMENT.md) and [24 December](provenance/r7/FINAL_AMENDMENT.md) checkpoints. See the [current policy](provenance/r8/controls.md) and [12 targeted decisions](provenance/r8/screen.csv). The [active screen](results/active_screen.csv) and [flow](results/flow_r8.json) separate new leads from reconsidered exclusions. The [historical queries](provenance/coverage/queries.csv) and [later update](provenance/r3/queries.csv) retain their own dates.

Some cumulative ledgers retain their original paths under provenance/r6. [Panel states](results/panel_states.csv) identify active records at each edition. The [R7 sensitivity table](results/r7_sensitivity.csv) uses only the 24 December population. Its C_no_additions omits Gen2Det, SatSynth, AeroGen and HR-InsDet. In the [current table](results/current_sensitivity.csv), C_no_additions omits reports added in R8 and C_without_r7_four removes those four earlier reports. The original [display list](provenance/display_claims.csv) is historical. See the [revised display list](provenance/r8/display_claims.csv) for this edition.

The protocol, amendments through R5 and [eight distance pairs](provenance/r3/distance_pairs.csv) were recovered from commit bf14fecef34e36d206b92f0dc195a0e0614bc49e. Those unbounded distance outcomes remain separate from A, B, C and bounded perturbations. The [R1 decisions](provenance/DECISIONS.md) include historical file references. The corresponding source readings are in the [conflict ledger](provenance/e8_conflict_uncertainty_provenance.csv).

## Reading the sensitivity records

In [feasible outcomes](results/r8_feasible.csv), split the minima field at each vertical bar. Within each pair in this edition, the first slash separates real and assisted minima. A further slash belongs to an exact rational number. For example, 100/5/2 means 100 real and 2.5 assisted. An unresolved timing or tested shortfall is a state, never a zero. Possibilities are marginal to each series. Values of adjacent brackets are estimates.

In [screening](results/active_screen.csv) the candidate ID is distinct from the retained report ID. Use the published report when identifying a study and the exact reading route in the score ledger when checking a number. The review is bounded. Presence of filtering or an earlier pretrained component does not by itself establish extra real training data. The publication window ends before this targeted reappraisal.

## Scope of checks

One human reviewer worked with OpenAI ChatGPT and Codex in December 2026 on searches, screening, extraction, source checks, appraisal, programming, analysis, tables, figures and drafting. The revision used Codex with GPT-6. Earlier model versions are incompletely documented. The author reports checking source evidence in the 17 families behind the R7 earlier minima or equal minima under uniform gains. This does not establish checks of every observation or of revised material. The author approved eight revision decisions. This approval concerns evidence selection and interpretation. The historical joins and numerical replay were automated. Replay cannot repeat historical searches, source reading, training or human review. There was no independent duplicate human screening or extraction.

See [citation details](CITATION.cff) and [terms of use](LICENSES.md).
