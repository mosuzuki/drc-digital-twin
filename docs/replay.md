# Outbreak Replay · release notes and reproducibility

The opening frame is the largest net change in the selected historical file (12 May 2019), **not** an estimated infection peak. Reset returns to the first record. The 2026 view opens at its latest cutoff. Play advances one supplied frame per step, wrapping only if started on the last frame. The curve uses actual dates. Long gaps pass in one step. Date entry snaps forward with a notice. Use All DRC for national extent. Zoom or drag to inspect the current display boundaries.

## Observation ledger · frozen 2026-12-12

|Series|Support and check|Limits|
|---|---|---|
|[Eastern DRC](https://github.com/andersen-lab/ebola-drc-epidemiology/tree/bb7a905801b49da5bcc4edafbc6e944655e76e3a) | 77 irregular report cutoffs, 5 Aug 2018 – 26 Jan 2020, 29 Health Zones. Andersen Lab compilation of WHO confirmed and probable changes. Sum across zones equals the published margin at each cutoff. Running sum 3,418 at last cutoff also agrees with [the WHO-hosted bulletin, p.41](https://www.afro.who.int/sites/default/files/2020-02/South%20Sudan%20IDSR%20Bulletin%20-%20Week%2004%2C%20%2020%20-%2026%20January%202020.pdf#page=41).|The README describes a longer period than the CSV. First start unknown. Later start labels refer to previous cutoffs. 26 negative net zone changes retained. Zeros are source entries, not proof of active surveillance. No zone-death or onset series in this file. Publication dates mostly unknown. Preliminary source permits reuse and asks to be notified for publication.|
|[2026 DRC](https://github.com/mosuzuki/drc_mobility/tree/e2b53877f8ffe7028bf755b31afc5951515a9203/data) | Dashboard transcriptions, 14 May – 9 Dec 2026, last publication 10 Dec, N209. 201 national confirmed totals, 200 death totals, 177 mapped cumulative case dates, 171 mapped death dates. Explicit 24h case counts on 34 national and 31 zone dates. Province totals only on 7 dates. |Sources include automated transcriptions, not independently re-read PDFs. Excluded 110 inferred allocations, 1,369 ambiguous difference/notification rows, 148 unlinked cumulative and 23 unlinked daily rows. Latest 67 mapped zones sum to 13,025 vs 13,037 national. Do not prorate. No live feed or independent verification of current status. No general redistribution licence assumed for source PDFs.|
|[Historical library](../modules/ebola/data/reports.json)|Existing EbolaStudy records retain the original report definitions and conflicts, including Équateur 2020 and North Kivu 2021.|Reference only for those two events. No spatial series inferred from cumulative final totals.|

[CDC](https://www.cdc.gov/ebola/outbreaks/index.html) documents the 1 Aug 2018 and 25 Jun 2020 declarations, vaccination, contact tracing and cross-border reporting. [Africa CDC](https://africacdc.org/news-item/africa-cdc-declares-the-ongoing-bundibugyo-ebola-outbreak-a-public-health-emergency-of-continental-security/) announced the continental emergency on 18 May 2026. These are contextual milestones, not local intervention coverage. The [individual-record study](https://pmc.ncbi.nlm.nih.gov/articles/PMC8972744/) uses different ascertainment and timing. No individual records are imported. The legacy weekly national projection has zero recorded backtest origins, no grid and no verified model version. Only its metadata is registered.

## Spatial interpretation and access

Shading always represents named Health Zones on generalized GRID3 v9 boundaries. Switching boundaries changes selection and outlines only. A province or Health Area has a curve only if explicitly reported. Grey denotes unavailable observations, white a source zero and blue a downward revision. Orange intensity uses a square-root transformation with fixed maximum over all zone frames for that metric. Optional teal context is a separate zone layer (WorldPop 2025 or mixed/unknown source years). It does not allocate cases. The default map is a geographic-coordinate display, not suitable for area measurement.

[Crosswalk](../data/replay/links.json) requires one unique province and zone name pair after case, accent, punctuation and space normalization. IDs corroborate names where possible. This is a display match, not proof of historical boundary equivalence. Old IDs alone never drive assignment. No historical rates. Geographic context reuses the existing SDK and SQLite release.

```python
from virtual_drc import VirtualDRC
from virtual_drc.replay import Replay
with VirtualDRC("_site/drc.sqlite") as drc:
    records = list(Replay(drc).records("COD-east-2018-2020", "NK_OcgHFG6Hgf", "Net reported change"))
    print(records[40], drc.profile(records[40]["geography_id"]))
```

[replay-1](../data/replay/catalog.json) stores common definitions once. Each date has source, cutoff, publication date, reporting interval, quality flags and arrays indexed by the dataset indicator order. Explicit geography selection returns missing rows, including dates with no regional table. An absent reporting period start is unknown. A 24h notification denotes the source window ending at cutoff. CSV exports the chosen series. PNG exports one displayed frame or curve. View JSON and Copy link preserve settings for public data. No URL embeds local input.

## External surface-1 files

Run `python scripts/build.py`. In **Outbreak Replay → Import surface**, select `_site/replay/island.manifest.json` together with all 40 `island-*.json` files for a worked example. Select a replacement manifest and its frames in one operation. No upload, recalibration or server computation. [Reader](../web/surface.js) and [example producer](../scripts/export_replay.py) are independent of Starsim.

- Manifest supplies source/version, generation date, indicator, units, resolution, quality, validation status, model/output IDs, origin and extent. Use a separate manifest per indicator and common time axis, grid, source unit and aggregation across compared members. For DRC use COD, EPSG:4326, grid, [west,south,east,north], estimated or forecast, and matching phase on each frame. Forecast targets must follow the origin. Only the synthetic LOCAL fixture combines illustrative phases. Local imports are never promoted to public evidence.
- Frames are separate UTF-8 JSON arrays in manifest model order. A member supplies a flat row-major value array, north to south, west to east. Null is outside support, −1 is missing. Optional lower_interval and upper_interval arrays must have matching masks. Supply SHA-256 over exact file bytes. Each frame lists whole-field totals by member. For persons per cell the viewer checks the sum of available source cells, without resampling. For densities, probabilities or rates supply the appropriate aggregate separately. No pixel summation. No interval is imputed. Interval level is a fraction for confidence, credible and prediction intervals. The producer must provide any aggregate interval independently. The demo uses paired low/high scenario totals, never summed marginal quantiles.
- Surface modes use fixed linear scales, native cells, optional cell-edge contours at 25/50/75% of scale, interval width or member max minus min. The curve always shows the selected member's central aggregate with any supplied interval. During playback fades are graphical only within a phase. No interpolation of observations, masked cells or forecast transitions. The six-frame cache bounds decoded retention. Inputs are limited to 1,000,000 cells/frame, 2,000 dates and eight members. These are guardrails, not tested capacity. GeoTIFF, NetCDF, Zarr, tiled pyramids and geographic contour files need prior conversion. No inferred infection surfaces or validated outbreak forecasts are supplied.

## Update and verification

```sh
python scripts/build.py
python scripts/acquire_replay.py --historical ../historical --dashboard ../legacy --date 2026-12-12 --output /tmp/candidate
git diff --no-index data/replay /tmp/candidate
python -m unittest discover -s tests -v
python scripts/check_integrated_web.py --chromium '' --media _site/media
```

Use full clones of the linked repositories with the pinned commits. For a refresh specify a reviewed immutable dashboard SHA with `--commit` and the actual retrieval date. Compare source hashes, exclusions, flags, every changed historical date, mapping and totals in a branch. Update coverage tests and release notes together. Git retains earlier snapshots. Record reviewer, date, DOI/source, model and observation versions, estimand, held-out validation, interval semantics, decisions and supersession before publishing research outputs. Automated format checks are not scientific review. The source catalogue is not a full upstream revision log.

Local Chromium 158, 1440 × 1000. 40 tests passed including legacy compatibility and Starsim replay. Browser checks cover selection, playing/pausing, chart seeking, data gaps, file rejection, uncertainty controls, exports, mobile layout, library and archive. About 4.99 MB uncompressed replay data including the two-member demo. One forced sweep through 40 frames took 906 ms with a browser-reported JS heap of 86.4 MB at the end. This includes the atlas, excludes process overhead and uses local files, not network latency or a peak memory measure. CI captures actual screens and an 8-second synthetic sample with FFmpeg; arbitrary video export in-browser is not implemented. See [Actions](https://github.com/mosuzuki/drc-digital-twin/actions) for deployed verification.
