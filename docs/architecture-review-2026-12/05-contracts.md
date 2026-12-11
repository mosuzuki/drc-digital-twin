# 05 モジュール仕様・データ契約 v0.1（提案）

本書は実装仕様案。現在のDBがこの契約を満たすとの宣言ではない。次フェーズで機械可読schemaとmigrationを実装する。既存DBへ破壊的変更は行わない。

## 共通規則

IDは名前から推測せず、provider namespaceと版を持つ。文字列IDの先頭ゼロを保持する。時刻はUTC ISO 8601、日付・期間は精度を別列で保持。年データは年初の実測値に偽装せず `[年初, 翌年初)` のreference periodとaggregationを持つ。値は有限数またはnull、欠測理由は`not_collected / not_reported / suppressed / incompatible / unavailable`。ゼロは明記された場合だけ。

value_kindは`observed / estimated / synthetic`。推計から作った人口コホートはestimatedのままで、仮想個人はsynthetic。公開報告の件数はobserved_reportであり全感染の実測とは呼ばない（subtypeで表す）。仮定は独立レコードに置き、原資料値を上書きしない。レビュー状態は`proposed / checked / approved / rejected / superseded`。

## エンティティと制約

| 契約 | 必須項目・キー | 不変条件と所有層 |
|---|---|---|
| SourceRelease | `release_id` PK、provider、URL/DOI、retrieved_at、published_at nullable、version、licence、access、asset_sha256、media_type、byte_size、archive_uri nullable、upstream_family_id | 同じhashでも出典を失わない。assetとライセンスの対応。Data |
| Transform | `transform_id` PK、code_commit、input_release_ids、parameters_hash、environment_digest、output_hash、run_at | 派生物がどの原資料から作られたか逆引き可能。循環禁止。Data |
| GeographyVersion | `(geo_id, geo_version)` PK、level、hierarchy_type、parent_id/version、valid_from/to nullable、CRS、geometry_asset/hash、precision_role | 親外部キー、期間不明を推測しない。display geometryをanalyticalへ使用しない。Data |
| Crosswalk | `mapping_id` PK、from/to geo_id/version、relation、weight nullable、weight_basis、effective_period nullable、evidence_id、status | split/merge/rename/overlapを区別。IoUだけでは承認しない。weightの和はunknown massを含めて検査。Data |
| CohortSnapshot | `snapshot_id`＋geo_id/version＋age_lower/upper＋sex＋population_universe＋population_model PK、reference_start/end、count、unit、value_kind、source/transform IDs | 開区間上端null、人口期待値は小数可。複数モデルを同じ合計に混ぜない。未割当を残す。Virtual DRC |
| ContextIndicator | `context_id` PK、geo_id/version、indicator_definition、reference_period、value、unit、support_geometry、aggregation、coverage、missing_reason、release_id、value_kind | RWI点中央値と人口加重平均を別指標。施設数を能力へ変換しない。Virtual DRC |
| Observation | `observation_id` PK、outbreak_id、geo_id/version nullable＋source_geo_label、variable、case_definition_id、date_basis、period_start/end、report_date、cutoff_date、value/unit、statistic、release_id、source_locator、upstream_family_id、extraction_status | date_basisはonset/confirmation/notification/report等。cumulativeとincidentを区別。期間重複の合計を禁止。Observation |
| Revision | `revision_id` PK、old/new observation_id、reason、recorded_at、reviewer、status | 旧値を削除しない。改訂理由不明はunknown。分岐した資料を無条件にsupersedesしない。Observation |
| InterventionEvent | `event_id` PK、outbreak、場所、start/end、date_precision、action_type、reported_scope、coverage nullable、release_id、locator、assertion_kind | 宣言・実施・到達範囲を別にする。報道された活動と個人曝露を区別。Disease module |
| Assumption | `assumption_id` PK、statement、rationale、scope、parameter_links、alternatives、identifiability、review_status、reviewer | 観測と別テーブル。検証不能を明示。Research |
| StudySpec | `study_id/version` PK、question、population、estimand、outcomes、observation_contract、data_cutoff、split_manifest、baselines、assumption_ids、analysis_plan、approval | 記述・予測・因果・機構を区別。holdout閲覧前に固定。Research |
| ModelSpec | `model_id/version` PK、code_commit、adapter、state_schema、units、time_step、parameter_schema、licence、solver、required_inputs | モデル固有単位を変換。Virtual DRCへ疾病状態を書き戻さない。Research |
| RunManifest | `run_id` PK、study/model versions、snapshot/release hashes、assumption version、configuration、seed、rng_engine/version、stream_ids、environment_digest、status、output_hashes、resources | scientific input同一なら同一identity。実行時刻・壁時計時間はscientific hashから分離。失敗runも残す。Compute |
| ValidationRecord | `validation_id` PK、run_id、reference_observation_ids、split_id、metric_definition、estimate、interval_type/level、uncertainty_components、independence、verdict、limitations | seed区間をCIと呼ばない。同一起源の報告を独立外部検証としない。Validation |
| Evidence/Decision | `id` PK、claim/question、source IDs＋locator、inspection_level、decision、alternatives、reviewer、timestamp、supersedes | AIの提案・人の判断・決定的計算を区別。AI orchestration |

観測値の自然キーはoutbreak、区域版、variable、definition、date_basis、period、statistic、releaseを含む。同一内容の二重抽出はエラー。同じ期間の異なる公表版は合法で、矛盾を消さない。外部キーをSQLiteで有効化し、CSV/Parquetでも同じ契約を検査する。

## 処理API（将来のPythonインターフェース）

```python
ingest_release(source_spec, asset) -> SourceRelease
validate_release(release_id, previous_release_id=None) -> QualityReport
build_snapshot(geo_version, reference_period, population_model,
               context_release_ids, mapping_policy) -> CohortSnapshot
select_observations(study_id, available_as_of, definition_policy) -> ObservationSet
prepare_model(study_spec, snapshot, assumptions) -> PreparedModel
run_experiment(prepared_model, manifest) -> RunResult
observe(run_result, observation_contract) -> ComparablePrediction
validate_prediction(prediction, frozen_reference_set, validation_plan) -> ValidationRecord
export_research_view(approved_artifact_ids) -> StaticBundle
```

`available_as_of`はreport publication dateで制限し、さらに使用した取得releaseを固定する。retrieved_atだけでは「その日に社会に知られていた値」を復元できない。公開日不明の資料は歴史的予測のtraining入力から除外し、補助資料扱いとする。

## 例：既存のWHO 2020報告を契約へ移す場合

```json
{
  "schema_version": "proposal-0.1",
  "outbreak_id": "drc-equateur-2020",
  "source_geo_label": "Equateur province",
  "geo_id": null,
  "geo_version": null,
  "variable": "reported_cases",
  "case_definition_id": "confirmed-plus-probable-WHO-report",
  "date_basis": "report_cutoff",
  "report_date": "2020-09-03",
  "cutoff_date": "2020-09-01",
  "period_start": null,
  "statistic": "cumulative",
  "value": 110,
  "unit": "persons",
  "value_kind": "observed",
  "value_subtype": "observed_report",
  "release_id": "TO_BE_ASSIGNED_FROM_VERIFIED_ASSET",
  "source_locator": "WHO DON, situation description",
  "extraction_status": "proposed"
}
```

これは既存資料の移行例で、完全な登録済みレコードではない。未知の開始日・歴史的地域ID・release hashを架空の値で補っていない。実装時のvalidatorはplaceholderや必要な外部キー欠測をpublication-readyとしては拒否する。

## 必須の拒否・回帰テスト

異なる人口モデルの暗黙合計、2025分母と2019症例の無注記率、Area IDの別版への再利用、累積値差分を無条件に発症incidenceへ変換、負の改訂差を0へ丸める操作、欠測を0にする操作、未承認crosswalk、未来の改訂値のtraining混入を拒否する。valid_timeとrelease timeの別々の照会、split/mergeの未割当、同一run再現、失敗run記録、同源資料の非独立ラベルを試験する。

推計誤差、観測欠測、地理対応、モデル構造、パラメータ、確率過程の不確実性は別列で保存する。すべてを含む区間を計算できなければ、含む要素だけを表示する。
