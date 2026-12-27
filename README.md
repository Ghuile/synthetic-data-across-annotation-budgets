# Synthetic Data Across Annotation Budgets

**If synthetic data improves a model’s score, can you label fewer real images?** Sometimes. It depends on the score you need to reach and which training budgets you test.

[Read the supplement (PDF, 98 pages)](supplement/Synthetic_Data_Across_Annotation_Budgets_Supplementary.pdf) · [Browse 300 reports](companion/results/study_index.csv) · [Reproduce the numbers](docs/replay.md) · [Cite this work](CITATION.cff)

## One experiment, two answers

Imagine you’re labelling aerial video. You can afford 100 frames today. Is it worth labelling another 100?

![Mean intersection over union (IoU) first reached the target at 200 frames with real data alone and 100 with SynDrone. For road IoU both first reached it at 200.](assets/uavid.svg)

In this UAVid experiment, adding synthetic images improved both scores at every tested budget. For the average overlap score across classes (mean IoU), 100 frames were enough to match the real-only score at 200. For roads alone, 100 fell just short. The table reports no measurement between 100 and 200 frames.

[Follow the five measurements](docs/example.md) from Khose and colleagues’ *SkyScenes* study to the two results. The street scene above is an illustration.

## What the review found

This review covers object detection and semantic segmentation from **1 January 2016 to 9 December 2026**. A *series* follows one outcome across training budgets. Its target is the score that real-only training reached at its largest tested budget.

Across [244 comparable series from 18 study families](companion/results/r8_strata.csv), training with synthetic data reached the target with fewer real labels in **65**. Two families accounted for 53 of those 65. In all 65, it was unclear whether the methods had equal access to additional real inputs. These results alone cannot tell you how much work a whole project would save.

In 112 series, synthetic assistance improved the score at every budget on a complete, shared set of measurements. Of those, **43** reached the target earlier and **69** first reached it at the same budget. Here’s what changed when we asked two follow-up questions about those same 112 series.

![Of 112 improving series, 43 reached the target earlier using all measured budgets, 16 using only the lowest and highest, and 58 using all budgets with a target relaxed by one point per 100.](assets/budgets.svg)

Measuring only the two endpoints hid 27 earlier passes. One study family accounted for 25 of them. Separately, easing the target raised the count to 58. [Inspect the calculations](companion/results/r8_transitions.csv) or [trace the individual series](docs/guide.md).

**Planning an experiment?** Test an extra budget close to the target. Count the real examples used to create, select and validate synthetic data as well as those used for training.

## What happens on short budget grids?

Among the studies we retrieved, all **48** uniformly improving series with just two or three measured budgets first met the target at the same budget. Two papers identified later illustrate why this need not hold elsewhere.

In CropCraft, a mixed model trained with 20 labelled images beat the real-only score at 650. The training runs differed in real-image exposure. Counting equal update totals as sufficient would give **55 ties in 58** short series. All three exceptions concern one transfer between domains. A separate aircraft example from Liu and colleagues involved access to unlabelled test images.

[Inspect both examples and reproduce the sensitivity analysis](sensitivity/README.md) · [Compare individual first passes](sensitivity/first_passes.csv)

## Run it yourself

1. Select **Code → Download ZIP**, then extract the entire folder. You can read the PDF and CSV files without Python.
2. To recalculate the results, open a terminal in the folder containing `replay.py`. Use **CPython 3.13.0**. The calculation runs offline with the standard library.
3. Run these commands. The first should print `Python 3.13.0`.

```sh
python --version
python -B replay.py
```

This command also checks the two additional studies against the regenerated tables. To run just that calculation, use `python -B sensitivity/check.py`. A successful full run ends with **Replay complete. All 114 outputs match.** Look in `companion/build/reproduction/` for the new files. [Windows, macOS and Linux instructions, expected output and troubleshooting](docs/replay.md).

## Find your way around

| I want to… | Start here |
| --- | --- |
| Find a study or a particular table | [Supplement page guide and data map](docs/guide.md) |
| Understand how the review selected evidence | [Working protocol](companion/provenance/PROTOCOL.md) and [retrospective amendment](companion/provenance/r8/AMENDMENT.md) |
| Check a reported number against its source | [Worked example](docs/example.md) and [claim selectors](companion/results/r8_claims.csv) |
| Inspect the code or review history | [Analysis scripts](companion/analysis/) and [technical notes](companion/README.md) |

One human reviewer used AI assistance. [Scope of verification](companion/README.md#scope-of-checks) describes the source checks and limitations. The calculations reuse extracted measurements. They cannot repeat the literature search, human judgements or original training runs.

**Vasileios Nikolaou**, London South Bank University · [ORCID](https://orcid.org/0009-0004-9436-2789)  
[Release 1.0.0-rc.12](https://github.com/Ghuile/synthetic-data-across-annotation-budgets/releases/tag/v1.0.0-rc.12) · Numerical snapshot `ICLAMP-R8-20261227-B` · [Citation](CITATION.cff) · [Use and attribution](LICENSES.md)

The supplement covers the 300 reports in the review. The sensitivity analysis examines two further studies separately.

Please cite the original studies when you use their measurements. No repository-wide reuse licence is granted.
