[Back to the companion](../README.md) · [Supplement, pp. 25–26](../supplement/Synthetic_Data_Across_Annotation_Budgets_Supplementary.pdf#page=25)

# Can two tested budgets reveal a reduction?

**Yes.** In one CropCraft experiment, mixed training on 20 labelled images scored **71.31**. Training on all 650 real images alone scored **68.00**. Both methods improved as the real budget grew, yet the mixed method already passed the target at 20.

We found two eligible-date reports after the original search closed. We examined them separately because they challenge how far the observation about short budget grids travels. The original 300 reports and their search history remain intact.

## Reproduce the check

From the repository root, run the following command with CPython 3.13.0. It needs no downloads or packages.

```sh
python -B sensitivity/check.py
```

The script reads [35 pairs of scores](external_grid.csv), rebuilds [17 first-pass comparisons](first_passes.csv) and checks each against its recorded value. It then reads the primary [comparable series](../companion/results/current_members.csv) and [complete grids](../companion/results/fixed_grid.csv). For a full recalculation use [the replay instructions](../docs/replay.md). The full replay uses freshly generated primary results.

## What changes with the training rule?

| Measure | Retrieved sample | If equal updates suffice for CropCraft |
| --- | ---: | ---: |
| Earlier assisted pass, all comparable series | 65/244 | 68/260 |
| Tied first passes, gains at every tested budget | 69/112 | 76/122 |
| Tied first passes, gains at every budget on two or three levels | 48/48 | 55/58 |

The right column adds 16 individual-domain CropCraft series. Ten improved at both budgets. Of these, seven tied and three passed earlier. **All three early passes involve training on Montoldre and testing on Steininger.** The measurements share models and data. They do not constitute three independent replications.

## Read the source tables

**[Liu et al., Table I](https://arxiv.org/pdf/2006.05015v1#page=4)** · NWPU aircraft detection, Faster R-CNN, mean average precision

| Real budget | Real only | After synthetic pretraining |
| ---: | ---: | ---: |
| 10% | 54.10 | 62.09 |
| 20% | 56.09 | **64.31** |
| 50% | **64.10** | 68.46 |

The translator used all positive images without labels, including detector test images. This limits the independence of the test. The example stays outside both columns above. The selection here covers the specific NWPU series discussed in the paper.

**[Bertoglio et al., CropCraft v3, Tables 4 and 6](https://arxiv.org/pdf/2511.02417v3#page=13)** · Montoldre to Steininger, recalibrated mean intersection over union

| Labelled training images | Real only | Mixed |
| ---: | ---: | ---: |
| 20 | 66.23 | **71.31** |
| 650 | **68.00** | 75.52 |

Both training procedures used 10,000 updates of eight images. Real-only training shuffled its pool. Mixed training sampled with replacement and chose the real domain with probability 0.5. Expected real draws fell from 80,000 to 40,000. That exposure difference is why the paper treats this as a practical comparison and tests equal updates separately.

## How to read the files

- The target is the real-only score at the largest measured budget for that outcome. Each arm passes at its smallest tested budget scoring at least that high. A tie in scores meets the target. No interpolation is used.
- In the input, `real` and `assisted` are scores on a 0–100 scale. `change` is assisted minus real. `C` records its sign. Budgets are percentages for Liu and image counts for CropCraft.
- CropCraft crosses two training domains with two real test domains. For each combination, Table 6 supplies original and recalibrated means. Table 4 supplies recalibrated crop and weed scores. The analysis excludes the pooled test domain and repeated rounded means. Montoldre has 20 and 650 training images, Steininger 20 and 1,285.
- In the output, `uniform = 1` requires a strictly higher assisted score at every tested budget. `smaller`, `same` and `larger` compare first passing budgets. `shortfall` means the assisted arm never passed on that grid.

Please cite the two primary papers for their published measurements. [Use and attribution](../LICENSES.md).
