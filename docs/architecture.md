# アーキテクチャとデータ契約

`data/upstream/` に出典の固定スナップショットまたは取得メタデータを置く。`scripts/build.py` がハッシュ、スキーマ、地理、集計キーを検査し、`web/` の配信コードと公開データを `_site/` に構成する。既存派生資産は固定コミットから読み取り、`_preview/` にだけ追加する。ブラウザは同一オリジンの静的ファイルを読む。外部地図タイルやAPIキーは不要。

## 現行契約（v1）

| ファイル | キーと粒度 | データ型・規約 |
|---|---|---|
| `adm1.geojson` | `shapeISO`、CODの各ADM1一意 | WGS84経度・緯度のPolygon/MultiPolygon、2017年版の出典ID・形状を保持 |
| `manifest.json` | `schema_version`、`national_population` は4桁年で一意 | 人数は正整数。国はCOD固定。2020–2025年の推計。出典は `national_source` で参照 |
| `health-zones.geojson` | レビューのみ。ID欠測時は州名・ゾーン名の組で行を区別 | 月は `legacy_month`、指標は number/null、RWIの結合方法を記録 |
| `data/catalog.json` | `sources` 内の資産ID | `kind` は observed / estimated / synthetic。出典日、版、ライセンス、解像度、精度・欠測・利用範囲を併記 |

## 拡張設計

分析用には境界テーブル `geography(geography_id, geography_type, boundary_version, valid_from, valid_to, geometry)` と、ロング形式の `measure(geography_id, boundary_version, indicator_id, period_start, period_end, stratum_id, source_id, source_version, value_kind, value, unit, quality_flag, uncertainty_lower, uncertainty_upper, interval_type)` を追加する。地理IDは体系・版を明示し、行政・保健区分間の対応は変換法、重み、未対応量をもつ別の対応表で管理する。同じ指標・期間でも推定法や版が違えば別レコードにする。null は値の不明・未取得を示し、その理由を品質フラグに保持する。

合成人口は乱数種、元の周辺分布・版、生成器とパラメータ、出力ハッシュを管理し、`synthetic` として分離する。疾病別モジュールは疾病非依存スナップショットを版で参照し、疾病観測、研究設定、評価結果をモジュール内で管理する。研究結果にはスナップショットID、設定のハッシュ、評価対象期間、比較指標を残す。

## Phase 3の分離

`research/synthetic.py` → `scripts/run_laboratory.py` → `data/phase3` → `scripts/export_phase3.py` → `laboratory.sqlite / laboratory.json` → `web/lab.js`の順に、計算と表示を分離する。入力スナップショットと生成器をハッシュで固定する。

疾病資料は`modules/ebola` → `ebola.sqlite / ebola.json`として配信し、Virtual DRCや合成人口のテーブルに混在させない。既存の`drc.sqlite`と`research.json`はPhase 2の契約を維持する。`value_kind`は観測・推定・仮想を区別し、QAの派生値は別のevidence項目として扱う。
