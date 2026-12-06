# Phase 0 report

Measured on 6 December 2026. The tables below are generated from `eval/results/`. This summary interprets them.

## Findings

1. **The gate is not passed.** The best configuration on the survey set (Sonnet 5.5, prompt version 2) reaches
   platform-with-role F1 0.59 on abstracts. Full text, which only arXiv papers have, reaches 0.47. The gate is 0.85.
   Application F1 is 0.63 on abstracts and 0.67 on full text, against a gate of 0.80.
2. **On the measure the shares use, the gap is smaller.** Counting only `deployed-on` platforms, abstracts reach F1
   0.62 (precision 0.77, recall 0.52) and full text 0.70 (precision 0.61, recall 0.83). After the match-only aliases
   of recommendation 4 (ODIN, MorphIC, SpiNN-5, Jetson TX2 and others), rescored without new model calls: abstracts
   0.65 (precision 0.81, recall 0.54), full text 0.83 (precision 0.76, recall 0.92).
3. **The tagger misses almost nothing it can see.** On abstracts, every missed platform is absent from the text the
   tagger received. In 28 cases the abstract does not name the board, and in 15 there is no abstract. The limit is
   the input, not the reading.
4. **Full-text precision is understated by the labels.** Most full-text "false positives" are real.
   - Baselines in comparison tables count as false positives: Loihi and TrueNorth in neuromorphic papers, Jetson
     boards in MCU papers. The survey labels record each paper's target hardware, not every baseline.
   - Research chips go unresolved because the registry has no short alias for them: ODIN and MorphIC deployed on
     themselves.
   - The survey labels were machine-drafted and accepted without a row-by-row review.
5. **Prompt version 2 fixed the main reading errors.** It lists concrete products only, counts edge baselines only,
   and does not take edge motivation alone as being in scope. Platform precision rose from 0.38 to 0.70, and
   in-scope precision from 0.81 to 0.94.
6. **Haiku is not cheaper in a useful way.** It is close to Sonnet on the survey set but far worse at rejecting
   off-topic stream items (stream platform precision 0.20 against 0.50). On a subscription, its savings do not pay
   for that.
7. **Volume and usage.** About 91 arXiv items a week pass the filter, and the nightly flow fits in one night either
   way. A backfill of 78,755 all-venue candidates is not realistic on the subscription: about 171 nights on
   abstracts at an assumed 2 million tokens a night. The 17,036 arXiv candidates would take about 37 nights on
   abstracts. The per-night budget is an assumption, since Anthropic publishes no daily figure for the Max plan.
8. **Map and news.** 85 percent of fresh arXiv-only deployment preprints carry an institution and a country in
   OpenAlex, so the map is feasible. 12 of 24 vendor newsrooms expose a feed. The rest need news searches (Phase 3).

## Recommendations

1. **Gate on what the shares count.** Measure `deployed-on` platform F1 and application F1. Platform-with-role F1
   punishes correct baselines the labels never recorded.
2. **Correct the labels before judging the gate.** About 40 disputed predictions (the error lists of the Sonnet
   version 2 runs, from `python -m pipeline.eval.errors`) need a person's yes or no. That is roughly 30 minutes of
   review. The scores are then recomputed without new model calls.
3. **Tag nightly from full text where it exists, and from the abstract otherwise.** Full text lifts deployed-on recall
   from 0.52 to 0.83 at about six times the tokens. The nightly volume makes that affordable.
4. **Add short aliases used only for matching names** (ODIN, MorphIC, ReckOn, Spikey, DYNAP-SE "DYNAPs"), kept out of
   the keyword filter.
5. **Backfill: no-go for now.** Revisit once the corrected gate passes. Then backfill arXiv on abstracts first, about
   37 nights, and other venues only if an API budget appears.
6. **Keep the trend panels locked** (`PUBLISH_TRENDS = False`). The feeds, the paper pages and the corrections stay
   live, since every item there is marked machine-tagged.


## Decisions (author, 6 December 2026)

All six recommendations approved. The gate now measures deployed-on F1 and application F1 (`config.GATE`). The match-only
aliases are in the registry. The nightly run tags from full text where it exists. The 37 disputed labels are in
`eval/gold/DISPUTES.md` for the author's verdict. The backfill is on hold and the trend panels stay locked.

## Prompt version 3 (6 December 2026)

The dispute verdicts were delegated by the author to Claude, with the advisor as second opinion, and applied with a sweep
of the labeling conventions over all 113 labels (`eval/gold/verdicts-2026-12-06.json`). Prompt version 3 encodes those
conventions. Sonnet 5.5 on the survey set:

| Input | Deployed-on F1 (precision / recall) | Application F1 | In scope (precision / recall) |
|---|---|---|---|
| Full text, version 2 (labels after the sweep) | 0.86 (0.76 / 1.00) | 0.94 | 0.90 / 1.00 |
| Full text, version 3 | 1.00 (1.00 / 1.00), 22 labels | 0.91 | 0.95 / 1.00 |
| Abstracts, version 3 | 0.70 (0.90 / 0.57) | 0.73 | 0.97 / 0.94 |

The full-text figure is above the gate but is not yet a validated result. It rests on 22 labels, and it is circular:
Claude drafted the labels, decided the disputes, and version 3 was written from the conventions those disputes produced,
then scored on the same papers. The next step is a held-out test: about 50 fresh in-scope arXiv papers from the live
store, labeled independently from full text (ideally checked by a lab member), scored once with version 3 and no further
prompt changes. The trend panels stay locked until then, and the abstract-only gap (about 0.70) remains for papers
without an arXiv version.

## 1. Volume

OpenAlex query: `(microcontroller OR mcu OR tinyml OR neuromorphic OR "edge device" OR "edge AI" OR "on-device" OR "spiking neural network" OR "neural processing unit" OR fpga OR "embedded system") AND ("neural network" OR "deep learning" OR "machine learning" OR CNN OR SNN OR DNN OR inference)`

| Year | Works |
|---|---|
| 2015 | 757 |
| 2016 | 992 |
| 2017 | 1399 |
| 2018 | 2214 |
| 2019 | 3057 |
| 2020 | 3917 |
| 2021 | 4789 |
| 2022 | 5984 |
| 2023 | 7290 |
| 2024 | 9348 |
| 2025 | 16178 |
| 2026 | 22830 |

arXiv query: `(abs:microcontroller OR abs:tinyml OR abs:neuromorphic OR abs:"edge device" OR abs:"edge AI" OR abs:"on-device" OR abs:"spiking neural network" OR abs:FPGA) AND (abs:"neural network" OR abs:"deep learning" OR abs:CNN OR abs:SNN OR abs:inference)`

| Year | arXiv submissions |
|---|---|
| 2015 | 90 |
| 2016 | 182 |
| 2017 | 345 |
| 2018 | 650 |
| 2019 | 946 |
| 2020 | 1401 |
| 2021 | 1527 |
| 2022 | 1680 |
| 2023 | 1973 |
| 2024 | 2259 |
| 2025 | 2869 |
| 2026 | 3114 |

- arXiv backfill candidates, 2015 to 2026: 17036

- All-venue backfill candidates (OpenAlex titles and abstracts), 2015 to 2026: 78755
- OpenAlex works in the last 7 days: 316
- arXiv submissions in the last 7 days (cs.LG, cs.AR, cs.NE, cs.CV, eess.SP, eess.AS, cs.ET): 2366, of which 91 pass the keyword filter

## 2. Tagger quality

| Set | Input | Model | Prompt | Items | Untagged | Deployed-on F1 | Platform-role F1 | Application F1 | Precision F1 | Toolchain F1 | In-scope P / R | Execution level acc. | Gate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gold | abstract | claude-haiku-5-5 | 1 | 113 | 0 | 0.64 | 0.59 | 0.70 | 0.29 | 0.11 | 0.78 / 0.97 | 0.57 | failed (deployed-on 0.64 < 0.85; application 0.70 < 0.80) |
| gold | abstract | claude-haiku-5-5 | 2 | 113 | 0 | 0.69 | 0.66 | 0.72 | 0.34 | 0.11 | 0.95 / 0.88 | 0.53 | failed (deployed-on 0.69 < 0.85; application 0.72 < 0.80) |
| gold | abstract | claude-sonnet-5-5 | 1 | 113 | 0 | 0.61 | 0.54 | 0.76 | 0.50 | 0.11 | 0.81 / 0.97 | 0.53 | failed (deployed-on 0.61 < 0.85; application 0.76 < 0.80) |
| gold | abstract | claude-sonnet-5-5 | 2 | 113 | 0 | 0.70 | 0.66 | 0.77 | 0.50 | 0.11 | 0.94 / 0.91 | 0.53 | failed (deployed-on 0.70 < 0.85; application 0.77 < 0.80) |
| gold | abstract | claude-sonnet-5-5 | 3 | 113 | 0 | 0.70 | 0.67 | 0.73 | 0.50 | 0.11 | 0.97 / 0.94 | 0.53 | failed (deployed-on 0.70 < 0.85; application 0.73 < 0.80) |
| gold | fulltext | claude-haiku-5-5 | 1 | 43 | 0 | 0.94 | 0.51 | 0.84 | 0.67 | 0.83 | 0.63 / 1.00 | 0.89 | passed |
| gold | fulltext | claude-sonnet-5-5 | 1 | 43 | 0 | 0.85 | 0.44 | 0.89 | 0.57 | 0.67 | 0.61 / 1.00 | 0.95 | failed (deployed-on 0.85 < 0.85) |
| gold | fulltext | claude-sonnet-5-5 | 2 | 43 | 0 | 0.86 | 0.55 | 0.94 | 0.67 | 0.67 | 0.90 / 1.00 | 0.95 | passed |
| gold | fulltext | claude-sonnet-5-5 | 3 | 43 | 0 | 1.00 | 0.67 | 0.91 | 0.67 | 0.67 | 0.95 / 1.00 | 0.95 | passed |
| stream | abstract | claude-haiku-5-5 | 1 | 100 | 0 | n/a | 0.25 | 0.62 | 0.00 | 0.00 | 0.35 / 1.00 | 0.86 | not measured (deployed-on) |
| stream | abstract | claude-haiku-5-5 | 2 | 100 | 0 | 0.36 | 0.33 | 0.50 | 0.00 | 0.00 | 0.50 / 0.71 | 0.57 | failed (deployed-on 0.36 < 0.85; application 0.50 < 0.80) |
| stream | abstract | claude-sonnet-5-5 | 1 | 100 | 0 | n/a | 0.21 | 0.67 | 1.00 | 0.00 | 0.64 / 1.00 | 0.86 | not measured (deployed-on) |
| stream | abstract | claude-sonnet-5-5 | 2 | 100 | 0 | 0.67 | 0.67 | 0.73 | 1.00 | 0.00 | 0.57 / 0.57 | 0.57 | failed (deployed-on 0.67 < 0.85; application 0.73 < 0.80) |
| stream | abstract | claude-sonnet-5-5 | 3 | 100 | 0 | 0.50 | 0.50 | 0.73 | 1.00 | 0.00 | 0.57 / 0.57 | 0.57 | failed (deployed-on 0.50 < 0.85; application 0.73 < 0.80) |

Gate: deployed-on F1 >= 0.85 and application F1 >= 0.80. Full text is scored only on items with an arXiv version.

## 3. What abstracts miss

Platform-role recall (share of gold platform roles found).

| Model | Abstract | Full text |
|---|---|---|
| claude-haiku-5-5 | 0.56 | 0.96 |
| claude-sonnet-5-5 | 0.56 | 0.96 |

## 4. Affiliation coverage of fresh arXiv-only preprints

Over 308 arXiv-only deployment works of the last 60 days, 0.85 have at least one institution, 0.85 a ROR id and 0.85 a country.

## 5. Vendor feeds

12 of 24 vendors expose a feed.

| Vendor | Page | Feed | Found by | Entries | Newest |
|---|---|---|---|---|---|
| BrainChip | 200 | https://brainchip.com/feed/ | link-tag | 10 | 2026-12-02 |
| GreenWaves Technologies | None | none |  |  |  |
| Texas Instruments | 200 | none |  |  |  |
| Analog Devices | None | none |  |  |  |
| STMicroelectronics | 200 | none |  |  |  |
| NXP | 403 | none |  |  |  |
| Renesas | 200 | none |  |  |  |
| Infineon | 200 | none |  |  |  |
| Nordic Semiconductor | 200 | none |  |  |  |
| Espressif | 200 | https://www.espressif.com/rss.xml | site-root | 10 | 2026-11-30 |
| Silicon Labs | 200 | https://news.silabs.com/press-releases?pagetemplate=rss | link-tag | 5 | 2026-11-10 |
| Microchip | 403 | none |  |  |  |
| Ambiq | 200 | https://ambiq.com/news/feed | common-path | 158 | 2026-11-10 |
| Alif Semiconductor | 200 | https://alifsemi.com/feed/ | link-tag | 10 | 2026-10-14 |
| Syntiant | 200 | https://www.syntiant.com/feed/ | link-tag | 10 | 2026-10-27 |
| Arm | 200 | https://newsroom.arm.com/feed | common-path | 6 | 2026-12-03 |
| Intel (neuromorphic) | 200 | none |  |  |  |
| SynSense | 200 | none |  |  |  |
| Innatera | 200 | https://www.innatera.com/feed/ | link-tag | 10 | 2026-10-19 |
| Sparxity (formerly SpiNNcloud) | 200 | none |  |  |  |
| Prophesee | 200 | https://www.prophesee.ai/feed/ | link-tag | 10 | 2026-11-23 |
| Hailo | 200 | https://hailo.ai/feed/ | link-tag | 10 | 2026-03-24 |
| Axelera AI | 200 | https://axelera.ai/news/rss.xml | link-tag | 10 | 2026-11-17 |
| NVIDIA (Jetson) | 200 | https://nvidianews.nvidia.com/rss.xml | link-tag | 20 | 2026-12-03 |

## 6. Usage

At a nightly budget of 2,000,000 tokens, a weekly flow of 91 items and 78755 backfill candidates:

| Model / input | Mean input tokens | Mean output tokens | Items per night | Nights per week of flow | Nights for the backfill |
|---|---|---|---|---|---|
| claude-haiku-5-5/abstract | 4195 | 376 | 437 | 1 | 181 |
| claude-haiku-5-5/fulltext | 25699 | 1304 | 74 | 2 | 1065 |
| claude-sonnet-5-5/abstract | 4175 | 138 | 463 | 1 | 171 |
| claude-sonnet-5-5/fulltext | 26021 | 394 | 75 | 2 | 1051 |

## 7. Recommendations

- Cheapest configuration that passes the gate: claude-haiku-5-5 on fulltext input.
- Go or no-go for the backfill is the author's decision on this report.
