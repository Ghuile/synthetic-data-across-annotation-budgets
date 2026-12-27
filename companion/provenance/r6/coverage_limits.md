# R6 selection and completeness

The English-language interval remains 1 January 2016 through 9 December 2026. The study concerns two-dimensional detection and semantic segmentation evaluated on real data. R6 is a retrospective review of the existing bounded corpus. Its selection records follow the search-date, database, strategy, deduplication and selection-flow reporting principles of [PRISMA-S](https://www.prisma-statement.org/prisma-search) and the [PRISMA 2020 checklist](https://www.prisma-statement.org/s/PRISMA_2020_expanded_checklist-yc78.pdf). Neither exhaustive retrieval nor independent human double screening is established.

## Search history

The 9 December 2026 search and extensions produced 1,260 counted discovery records. Preparation also preserved 15 retrospective title links and seven administrative fragments outside discovery. Earlier ranked retrieval cannot be reproduced exactly. For example, an intermediary site-scoped request could return fewer entries than requested, and its underlying index, rank or next page was often unavailable. Eight additional recorded requests report 143 hits without recoverable queries, exports or links. None enters the flow. Their overlap and screening status are unknown.

On 12 December, two narrow Europe PMC title/abstract searches retrieved two records each for segmentation and detection. The segmentation additions took the candidate total from 1,071 to 1,073. One detection result was new and one revisited an earlier title exclusion. The latter moved to full-text exclusion because of a missing comparator, preserving its historical identity. Follow-up access also resolved one originally unretrieved report. Query timestamps are preserved where recorded. Missing timestamps and historical query detail remain unknown. The verification routes in the search log are distinct from discovery. December 22 source and edition checks did not reopen the interval.

The 1,264 counted records are search returns with overlap. Use candidate_links.csv to distinguish records, additional retrospective links and administrative fragments. A report ID at this stage is a provisional identity. The deduplicated set, including retrospective links, has 1,074 candidates. candidate_decisions.csv records the original and updated stages. Linked aliases and publication versions must be resolved before counting retained reports.

| Selection step | Count |
|---|---:|
| Provisional candidates | 1,074 |
| Early duplicate or version records | 106 |
| Title or abstract exclusions | 465 |
| Reports sought | 503 |
| Not retrieved | 5 |
| Assessed | 498 |
| Full-text exclusions | 201 |
| Included before reconciliation | 297 |
| Additional versions merged in preparation | 5 |
| Retained reports | 292 |
| Study families | 290 |

Reasons for the 201 exclusions were task, modality or endpoint outside scope (88), no eligible synthetic training intervention (56), no eligible comparator (41), no common held-out real outcome (11) and no primary experimental report (5). Five previously unavailable reports remained unresolved following title and publication-route checks. Retrieval failures do not establish scientific ineligibility. Metadata alone did not activate any new observation.

## R6 review scope

The earlier 98 contributors and 194 contextual reports exhaust the 292. A prioritised reassessment of 56 contextual reports previously added 13 contributors. Two earlier contributors left, giving 109. Its yield cannot be projected to the remaining 138. Each of those 138 received a fresh primary-material screen. Seven were completed for the identified accessible versions and 131 remain partial. No member of this 138 was wholly inaccessible. An indexed OpenReview PDF supplied the results for P190 after direct retrieval failed. No exact file digest is claimed for that indexed view.

The work combined automated indexing of the primary texts, checks against prior arm groups, targeted reading of designs and experimental panels, and direct score checks. Completed means that known relevant alternatives and eligibility gates were examined within the identified material. In particular a uniform lack of manually labelled downstream data can be decisive across an entire study. Partial covers unresolved mixtures, unclear partitions, possible secondary panels, image-only figures, edition differences and unconfirmed supplemental coverage. Text matching can miss image content and can index references to tables as captions. Neither the number of scanned regions nor positive retrieval implies complete scientific assessment. An empty field marks an unavailable or inapplicable value.

The report ledger distinguishes eligibility from quantitative contribution. Twenty of the 138 contribute to the new working grid, including 757 matched positive pairs, with 503 gains, 19 displayed ties and 235 declines. P129 adds irregular trajectories and P267 adds both a trajectory and matched contrasts. The 129 contributors across 128 families obtained by adding these 20 to R5 are an intake count before any additional edition, control or eligibility exclusions. Use the integrated grid for final totals. Existing reports revisited by the control specialist have separate R6 panel keys in eligibility_changes.csv. Their observations are outside this intake.

panels_r6.csv separates 2,424 automated region hits, 519 groups from prior transcriptions, four indexed graph regions, 854 keyed coordinates and 324 held observations. Multiple endpoints, doses and reuses of one reference are dependent. The locator level is explicit in the inspection field. Region-level screening rationales concern the report, and populated dose-level rows provide the decision and precise source for the accepted observation. The P242 patient medians and means depend on overlapping subjects. P242_overlap.csv identifies the 15 patient-level contrasts whose methods also have means. P229 earlier AP lacks explicit confirmation of the same threshold, model and test. It does not support a primary gradient. P097 tumour groups exceed the reported source size when test and training subjects are added. P200 excludes the tuned method because the default was selected after outcome review. Secondary analyses that depend on these cases need source-specific review.

## Prospective fielded extension

The following Europe PMC query was proposed for a future update and was never run for this census. It contributed no records in R6 or R7. The saved request used the [REST search service](https://europepmc.org/RestfulWebService) with JSON output, pageSize 100, resultType lite and initial cursorMark '*'.

~~~text
(TITLE_ABS:"object detection" OR TITLE_ABS:"bounding box" OR TITLE_ABS:"semantic segmentation" OR TITLE_ABS:"pixel-wise segmentation") AND (TITLE_ABS:"synthetic images" OR TITLE_ABS:"synthetic data" OR TITLE_ABS:"simulation" OR TITLE_ABS:"simulated images" OR TITLE_ABS:"domain randomization" OR TITLE_ABS:"domain randomisation" OR TITLE_ABS:"image translation" OR TITLE_ABS:"copy paste" OR TITLE_ABS:"synthetic pretraining" OR TITLE_ABS:"rendering" OR TITLE_ABS:"diffusion model" OR TITLE_ABS:"GAN") AND LANG:eng AND FIRST_PDATE:[2016-01-01 TO 2026-12-09]
~~~

The strategy broadens synthetic and task terms without demanding a budget phrase. Screen every returned record against the same interval, publication and language rules. Resolve DOI, arXiv version, normalized title and author matches against candidate_links.csv, inspect potentially distinct experiments and reconcile primary proceedings editions. This single service does not substitute for coverage of computer-vision proceedings or an independent multidisciplinary index. Any future update requires its own flow and retrieval record.
