# Integrated Platform 検証記録

2026-12-12。対象はVirtual DRC SDK、共通cohort契約、Starsim接続、疾病資料adapterとWeb再構成。

## 実行済み

- Python 3.12、Starsim 3.7.4、固定依存環境で`RUN_STARSIM_TESTS=1 LEGACY_REPO=../legacy python -m unittest discover -s tests -v`：**36件すべて通過、skip 0**。
- 地理件数26／519／9,720、親子集計、全年齢性別人口保存、未割当、欠測、異年・異モデル拒否、重複・混在階層の拒否を検査。
- 既存公開物の再現性テスト（2回ビルドの全ファイルhash比較）、SQLite整合性・外部キー、SDK read-onlyを確認。
- 共通cohort契約を実人口と仮想fixtureで検査。重複・重なり年齢帯、負値、非整数仮想個数、開放年齢帯の無断補完を拒否。
- Starsim既存クラスへ3仮想地域の年齢・性別を渡し、18runを実行。入力属性一致、全stepの人数保存、同条件再実行、地域順序変更時のrun一致を確認。
- 科学的出力hash：`581abdb947cd2631f77ff5a2c754545dc64a6047821fdc240075efe95ab48356`。環境再作成後も一致。時間・RSSは別途保存しhashから除外。
- エボラ8報告の一意性、地域context参照、公表日不明のas-of除外、2025人口との不整合時の率計算拒否を検査。
- [実行結果](../data/integrated/starsim-results.json)、[入力](../data/integrated/starsim-config.json)、[DB品質](../data/integrated/release-validation.json)を保存。`examples/virtual_drc.py`を実行済み。

## 科学的・技術的な範囲

Starsim計算は仮想地域の接続試験でありDRC／エボラの校正・予測・介入評価ではない。地域間移動なし、均質ランダム接触、年齢性別効果なし。施設・RWIを感染率や受療能力に変換していない。人口推計の区間、過去地域分母、接触・世帯同時分布、全原精度topologyの追加検証は未達。

プロセス並列試験は作業環境のsocket制限で失敗したため本実装は逐次MultiSimを採用。失敗を再現性成功に数えない。固定fixture18runの計算時間は約1秒前後、プロセスpeak RSSは約280–340 MiB（実行ごとの差を含む）。全国規模への外挿はしていない。

ローカルUI試験はブラウザ本体不在・配布先403により未実行。GitHub Actionsに独立のブラウザ操作試験とStarsim実行試験を組み込み、両方の成功をdeploy条件とした。ブラウザ試験は5主要画面、26/519/9,720切替、選択維持、密度・欠測、エボラcontext、run選択、mobile横幅、旧archiveの操作、JavaScript例外を確認する。

入力資産と元`drc_mobility`は変更していない。大容量の原資料を再取得したり、保存されていない履歴を補完したりしていない。現行DB約90 MiBはビルドartifactとして配信し、Gitに追加しない。

## 公開検証

- [PR #2 CI 48828741987](https://github.com/mosuzuki/drc-digital-twin/actions/runs/48828741987)：build／research-engineとも成功。Chromiumでatlas、evidence、engine results、technical archive、mobileの操作が通過し、JavaScript例外0。画面画像とJSON結果は同runの`interface-validation` artifactに保存。
- CIの標準テストは36件中3件skip（旧repoの外部checkout1件、任意Starsim環境2件）。独立research-engine jobでStarsimを実際にインストールし、後者2件を含む統合10テストを実行して通過。ローカルでは旧repo読み取りコピーを含む36件すべて通過。
- mainへの反映後、同じworkflowのdeploy jobでPagesへ公開する。公開URLの操作と配信データhashの確認結果は対応するPR／Actions実行へ記録する。ローカルテスト成功だけを公開完了とはしない。
