# v0.2 Geospatial DRC と v0.3 の基礎

2026-12-11に取得したGRID3 COD v9.0のHealth Zone、Health Area、医療施設、集落、WorldPop 2025 R2025A UA v1の年齢性別40格子、Meta RWIのDRC一次CSV、EDS-RDC 2023–2024報告書を使用する。各ファイルのURL、取得日、版、SHA-256はdata/phase2-lock.jsonに記録する。ArcGISの全対象レコードIDと取得件数を照合する。再配信時の更新による変化はロックとの差分として扱う。

## 地理・人口

GRID3は実務上の保健サービス区域である。Kwangoの3ゾーンでは入力が限られ、Kivuでは治安による入力の偏りがある。政府による完全な境界検証は未完了。WebのProvinceはGRID3ゾーンを州属性で統合した区域である。Phase 1の2017年行政境界はadm1.geojsonに保持し、別体系として参照する。

GRID3のgrid3idを版内の一意キーとし、zs_uid・as_uid・prov_uidを保存する。AreaからZoneへの結合は一意なUIDによる。代表点と親区域の不一致、施設・集落のUID結合と位置の不一致を個別に評価する。

無効な形状を記録し、Shapely make_validを適用する。公開形状は0.005度、州は0.01度で簡略化する。SQLiteの形状も表示用であり、精密な空間分析には原精度データを用いる。全面的な境界間の重複・隙間の検証は未完了。

人口は1km格子セルの中心でHealth Areaに割り当てる。重複する区域は出典OBJECTIDの昇順で後の区域が優先される。未割当人口を保持し、全国総数の保存を検査する。Zone・Provinceは子区域の集計である。人口2025年と境界2026年の時点差がある。境界セルの面積按分と別のGRID3人口モデルによる比較は追加作業が必要。全国WDIとWorldPopを併記し、推計間の差を残す。

## 社会・医療

RWIは単一ゾーンに空間結合する元点の非加重中央値。複数候補と未結合点を別集計する。元点の誤差をゾーンの信頼区間に転用しない。入力年の確定は未完了。CC BY-NC 4.0が適用される。引用はChi, Fang, Chatterjee & Blumenstock (2022), PNAS 119(3), e2113658119, DOI 10.1073/pnas.2113658119。

施設・集落の値は一次資料に掲載されたレコード数で、稼働状況や容量の評価は未実施。DHS Table 2.8の世帯規模分布、平均5.3人、標本世帯数26,347を転記する。丸め誤差を保持し、標本数と推計世帯数を区別する。

## Synthetic DRC

SQLiteのsynthetic_runとsynthetic_householdで乱数種、生成器版、入力ハッシュ、仮定、評価を管理する。scripts/synthetic_margins.pyはDHS周辺分布から指定世帯数を最大剰余法で再現する。丸めた百分率を正規化し、同順位のみ乱数種で順序を決める。9+区分を保持する。

出力は仮想世帯カテゴリの集計で、実在する個人や世帯を再現したものではない。個々の世帯構成、年齢性別との同時分布、地域別分布、9+内訳には追加制約が必要。全国平均5.3と人口の同時適合は今後検証する。

## 再計算

```sh
python -m pip install -r requirements-phase2.txt
python scripts/acquire.py
python scripts/process_phase2.py
python scripts/build.py
python -m unittest discover -s tests -v
python scripts/synthetic_margins.py --households 10000 --seed 20261211
python modules/ebola/validate.py
```

一次ファイルはdata/raw、圧縮派生スナップショットとロックはGitに保持する。公開ビルドはロックを検証してSQLiteとWeb JSONを生成する。データベースは外部キーとintegrity_checkを検証する。大容量一次ファイルの長期ミラー保管は未整備で、上流が変わった場合にはハッシュ差分の確認が必要。

既存ダッシュボードからGRID3 v9への対応表をSQLite crosswalkに保存する。元IDが空または一意に対応しない場合はunresolvedとする。文字列の類似度による自動補完は実施していない。再計算には、../legacy に元リポジトリの読み取り用cloneが必要。
