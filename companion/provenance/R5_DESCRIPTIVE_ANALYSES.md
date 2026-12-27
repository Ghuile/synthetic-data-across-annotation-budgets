# Retrospective analyses of comparable series

13 December 2026 · ICLAMP-R5-20261213 · 1.0.0-rc.5

These analyses were added after the original outcomes were known. Neither was preregistered. They retain whole series, the original largest-budget real reference, the observed minimum rule and all control judgements. A series is one endpoint under a particular policy. Repeated endpoints in a study can share observations.

## Training with unlabelled target data

Start with comparable A in [the series results](../results/A.csv). For each key, use the training channel recorded across its assisted points in [the resource records](../results/resource_points.csv). The state refers only to unlabelled target training. Other resource channels have their own codes. Reporting uncertainty licenses no inference about use. The group with reported absence has a different study composition and cannot estimate an access effect.

## Score edition and historical controls

The archival subset is defined by the edition supplying the score. MPAD report RPT-S-134267e137ced775126a cites a historical DeFRCN baseline. The [panel record](r3/panels.csv) and [control decisions](../results/control_decisions.csv) link three VOC splits and two distinct COCO overlap thresholds. The disputed aggregate COCO control remains practical only. The exclusion is applied separately to the full comparable population and the archival subset. Each row has its own denominator. This check cannot determine the accuracy of historical controls or preprints.

## Reproduce and trace

[Counts](../results/a_intersections.csv) give all four outcomes for each subset. [Memberships](../results/a_memberships.csv) identify the original report, family, key, edition, target and first passing cells, with source and locator. Join the key to [claim links](../results/claim_links.csv) for design A and to [control decisions](../results/control_decisions.csv) by key and budget. The selection counts use [the excluded scenarios](r3/selection_scenarios.csv). Choosing a model on validation data is compatible with reporting a separate eligible test. Coverage titles are joined by report ID to [the catalogue](../data/reports.csv). Historical titles are preserved as recorded.
