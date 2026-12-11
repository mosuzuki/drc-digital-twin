# DRC Digital Twin

## Adopted implementation direction (2026-12-12)
- The user approved a regional age–sex cohort core, external software integration tests, interface restructuring, and deployment after validation. The PR #1 reporting-delay-first roadmap was not adopted; use `docs/roadmap.md` and `docs/integrated-platform.md`.
- Keep `VirtualDRC` disease-independent. Use its versioned cohort/profile contract for research adapters, and contextual evidence links with explicit geography/time eligibility.
- The Starsim pilot accepts synthetic data only. Real DRC disease mechanisms, calibration and causal interpretations require a separate researcher-reviewed study.
- Preserve Phase 3/4 experiments in the Technical Archive. Do not expand them as primary research features.

- 変更先は `mosuzuki/drc-digital-twin`。参照元 `mosuzuki/drc_mobility` は読み取り専用。
- Virtual DRC に疾病固有の入力や出力を混ぜない。疾病モジュールはバージョン付きの公開データ契約を参照する。
- カタログに一次出典、取得日、版、ライセンス、解像度、データ種別、不確実性、ハッシュを記録する。別主体の条件は資産単位で確認する。
- 取得年月日、対象期間、リリース日を区別する。欠測は null とし、元データに明示された真のゼロと区別する。人名・個票や非公開データを追加しない。
- 更新は差分のあるブランチで評価する。件数、範囲、欠測、キーの重複、結合率、地理的妥当性と帰属を確認し、差が生じた理由を記録する。人による確認を経て main に反映する。
- `python -m unittest discover -s tests -v` と `python scripts/build.py` を実行する。既存入力を変更するときは `LEGACY_REPO` を指定した検証も行う。`_preview/` は公開物に含めない。

## Phase 4 updates
- Preserve valid_time (reference period) separately from recorded_on (retrieval). Never interpolate missing observations silently.
- Append revision records with supersedes, reason and review_status; do not overwrite reviewed values without a diff.
- Register literature DOI/URL, study population, model assumptions, validation independence and reuse licence before adopting external code.
- Routine source refreshes require hash, coverage, missingness and aggregation diffs. Changes to scientific model structure, parameter meaning or inference require researcher review before production research use. Experimental benchmarks must remain labelled synthetic.
- Re-run experiments when model code, input hashes, RNG version or conditions change. Preserve old run identifiers and outputs.
