# データカタログ

公開・レビュー入力の版、取得日、解像度、出典、利用条件、不確実性は [catalog.json](../data/catalog.json) を参照。世界銀行の API 応答と geoBoundaries のメタデータをリポジトリに保存した。州境界は出典の固定スナップショットから取得したファイルを gzip で保存した。既存派生データはローカルで確認できる。利用条件の再確認は出典の版、加工手順、帰属を特定して行う。

## 不足データと取込候補

候補ページを2026-12-11に確認。下表は取得・導入済み資産の一覧ではない。利用条件は実ファイル単位で確定する。

| 用途 | 公開候補 | 取込前に確認すること |
|---|---|---|
| 行政区と共通地理ID | [OCHA/HDX COD-AB ADM0–3](https://data.humdata.org/dataset/cod-ab-cod) | P-code、版と幾何の差、公開境界とのクロスウォーク |
| Health Zone・Health Area・施設・集落 | [GRID3 DRC](https://grid3.org/geospatial-data-drc)、[CIESIN v9.0](https://ciesin.columbia.edu/news/new-spatial-data-support-better-health-planning-and-service-delivery-drc) | 同期するリリースを採用し、施設種別・位置精度・欠測とゾーンIDを確認。収録件数から施設稼働や容量を推定しない |
| 年齢・性別と格子人口 | [WorldPop 2025 R2025A v1 約1 km](https://hub.worldpop.org/geodata/summary?id=96303)、[GRID3 DRC 人口格子 v4.4](https://grid3.org/geospatial-data-drc) | 対象年、モデル・入力、集計母数、推計間の差、格子重複と NoData。人/セルを面積按分し、集計総数を検査 |
| 世帯構成、WASH、受療行動、母子保健 | [EDS-III RDC 2023–2024 報告書](https://www.dhsprogram.com/pubs/pdf/FR393/FR393.pdf)、[調査カタログ](https://microdata.worldbank.org/catalog/7852) | 公開集計を優先。個票は申請・利用条件があり、公開配布しない。設計ウェイトと調査範囲を確認 |
| 社会経済格差 | [Meta Relative Wealth Index](https://ai.meta.com/ai-for-good/datasets/relative-wealth-index/) | DRC原ファイルと版、帰属・再配布条件、点とゾーンの対応、人口重みの有無 |
| 道路ネットワークとアクセス | [Geofabrik DRC](https://download.geofabrik.de/africa/congo-democratic-republic/) | 日次抽出日を固定。ODbL帰属、道路網の欠落、渡河・季節性、施設稼働や所要時間の独立検証 |
| 人口移動・転居 | [Flowminderリリースノート](https://www.flowminder.org/resources/data-release-notes/data-release-notes-democratic-republic-of-the-congo) | 版2.1の定義、対象期間、電話カバレッジ、推定不能・秘匿とゼロの扱い、集計公開範囲 |

## Phase 3追加

| 資産 | 種別 | 版・粒度 | ファイル |
|---|---|---|---|
| GRID3 / WorldPop bottom-up人口 | 推定 | v4.4、約100 m、26州、対象2022–2024 | `data/phase3/sources.json`、`population-comparison.json` |
| DHS追加統計 | 公開標本集計 | FR393 Table 2.7–2.8、全国・一部都市農村 | `data/phase3/dhs-controls.json` |
| 合成人口と実験 | 仮想 | synthetic-drc-0.3.0、3尾部条件×10seed | `laboratory.json`、`samples.json.gz` |
| 境界診断・旧新候補 | 派生 | v9.0、EPSG:6933 | `topology.json`、`crosswalk-candidates.json` |
| RWI・施設の解釈 | メタデータ | 取得2026-12-11 | `interpretation.json` |
| エボラ歴史資料 | 報告観測 | 3流行・7報告 | `modules/ebola/data/reports.json` |

各ファイルのSHA-256は`data/phase3/lock.json`、一次取得物は`sources.json`。入力の完全な時点・利用条件・残る制約は[品質記録](phase3-data-quality.md)を参照。
