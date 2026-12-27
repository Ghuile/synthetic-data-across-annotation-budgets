[Back to the review](../README.md) · [Supplement and data guide](guide.md)

# Why did one score need fewer frames?

Khose and colleagues trained DeepLabv2 with a ResNet-101 backbone on UAVid. We compare real training frames alone with the same labelled budgets plus synthetic SynDrone images. The scores come from [SkyScenes, version 2, Table 15, rows 16–20 and 21–25, page 33](https://arxiv.org/pdf/2312.06719v2#page=33).

Intersection over union (IoU) measures how closely the predicted region overlaps the labelled region. Higher is better. Mean IoU averages over classes. Road IoU looks at one class.

## 1. Read the measurements

| Real frames | Mean IoU, real | Mean IoU, assisted | Road IoU, real | Road IoU, assisted |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 48.25 | 55.17 | 57.07 | 63.63 |
| 20 | 55.29 | 61.70 | 61.06 | 67.25 |
| 50 | 62.86 | 67.40 | 69.70 | 72.26 |
| 100 | 66.81 | **69.16** | 72.58 | 74.09 |
| 200 | **68.53** | 70.01 | **74.41** | **74.61** |

Bold marks the first tested score in each column to reach its target. Each outcome has its own target.

## 2. Set the targets, then scan from the smallest budget

**Mean IoU.** Real-only training scored 68.53 at 200 frames. With synthetic assistance, 50 frames fell short at 67.40 and 100 passed at 69.16. The first observed pass moved from 200 to 100 frames.

**Road IoU.** The target was 74.41. Assisted training scored 74.09 at 100 frames, just 0.32 points short, then 74.61 at 200. Both methods first passed at 200 frames, even though assistance improved every measured score.

What would have happened at 150 frames? We cannot tell. Equal tested minima leave room for unmeasured differences. The comparison also leaves uncertainty about other real inputs and whether training draws were paired.

## 3. Verify it yourself

1. Open the [recorded measurements](../companion/data/grid_observations.csv) locally as UTF-8 text. Filter `key` to `UAVid-SynDrone-JT-Average` or `UAVid-SynDrone-JT-Road` and sort `budget` numerically. Each key has five rows.
2. For each key, find the row in [the common-grid calculation](../companion/results/fixed_grid.csv) with `scenario = reference`. Compare `target`, `real_min`, `assisted_min` and `result` with your answers. Expect `smaller` for the mean and `same` for roads.
3. In [the claim links](../companion/results/claim_links.csv), filter to `design = A` and the same key. Look up `target_cell`, `real_cell` and `assisted_cell` in the `cell_id` column of [the score ledger](../companion/provenance/r6/score_evidence.csv). Keep the same `key` when a shared control has multiple entries. The ledger includes the source edition and table locator.
4. Find report **239** in [the study index](../companion/results/study_index.csv). The [published article](https://doi.org/10.1007/978-3-031-72986-7_2) and the version containing the extracted table are identified separately.

Both outcomes come from the same study family. Treating them as independent replications would overstate the evidence.
