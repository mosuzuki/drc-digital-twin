# Integrated Research Platform v0.5

実装日2026-12-12。Virtual DRCを研究プログラムの入力にする方針を採択。前回PR #1は設計履歴として保存するが、報告改訂研究を最優先とする案は採らない。本実装の中心は地域集団・文脈情報・研究プログラムの接続である。

## 研究用インターフェース

```sh
python scripts/build.py
python examples/virtual_drc.py --database _site/drc.sqlite
python scripts/validate_integrated.py
# 別のPython環境から利用する場合
python -m pip install -e .
```

```python
from virtual_drc import VirtualDRC
from modules.ebola.interface import EbolaStudy

with VirtualDRC("_site/drc.sqlite") as drc:
    zones = drc.regions("zones", province="Equateur")
    profile = drc.profile(zones[0]["id"])
    women = drc.cohorts(zones[0]["id"], sex="f")
    total = drc.aggregate([z["id"] for z in zones])
    evidence = EbolaStudy(drc).reports(region_id=zones[0]["id"])
```

`drc.sqlite`は自己完結した読み取り専用の社会データ入力。SDKは標準ライブラリだけで動く。配信DBをダウンロードすれば元ラスタやStarsimは不要。疾病資料を参照するときは同じreleaseの`study.json`も必要。SQLの既存テーブルを維持し、`virtual_metadata`、`region_profile`、`population_estimate`を追加した。疾病資料は社会DBに入れない。

| 操作 | 実装と制約 |
|---|---|
| `regions(level, province, parent_id)` | 26保健サービス上位集計、519 Zone、9,720 Area。上位26区分は正式行政界の代替ではない |
| `profile(id)` | 人口、密度、RWI、施設・集落、親地域、出典UID、欠測、時点・単位・方法。原資料の`as_uid`欠測も隠さない |
| `cohorts(id, sex, age_start, year, model)` | WorldPop 2025の40層。年齢上端はexclusive、90+はnull。未取得年・GRID3年齢内訳を要求すると拒否 |
| `aggregate(ids)` | 同階層・一意な地域の人口を年齢性別で集計。親子混在・重複・空リストを拒否。全国値と区域割当合計の差を保持 |
| `population_estimates/compare_population(id)` | WorldPop全国・全地域、GRID3は取得済み26州集計。異年・異区域差を人口増減や推計誤差の真値としない |
| `quality`, `sources`, `household_statistics` | 品質、版・URL・hash・利用条件、全国DHS統計。DHSを地域世帯構造へ自動配分しない |
| `geometry(id)` | 表示用簡略化境界のみ。原精度分析用境界としては使わない |

Health Areaの施設・集落の既存内部値0は「Areaで測定されたゼロ」とは扱わず、SDK・新Webではnullにする。親Zoneの施設数等をcontextとして参照できるが、Areaへの配分ではない。密度はWorldPop集計人口／元形状の測地面積。Provinceの面積はZone面積合計であり、重複・隙間の完全検証を意味しない。

RWIの未確認観測年、施設の稼働・能力、人口推計の区間不在を保持する。施設位置の地域別網羅性を施設数だけから推定しない。原資料・加工snapshotは変更していない。

## Starsimの実導入と接続

[Starsim](https://docs.starsim.org/) **3.7.4**を実際にインストールし、`People`、既存`SIR`、`RandomNet`、`MultiSim`を利用した。感染動態・接触網・反復の計算器は独自実装していない。MIT条件は[LICENSE](licenses/Starsim-LICENSE.txt)、依存は[requirements-research.lock](../requirements-research.lock)に固定。Python 3.12で確認した。最新main/4.xではなく、実行を確認した3.7.4を固定する。

```sh
python -m venv .venv
.venv/bin/pip install -r requirements-research.lock
.venv/bin/python scripts/run_integrated.py --verify
RUN_STARSIM_TESTS=1 .venv/bin/python -m unittest discover -s tests -p test_integrated.py -v
python scripts/build.py
```

`data/integrated/starsim-config.json`には3仮想地域（200/300/400人）、年齢性別コホート、2つのβ仮定、3seed、30日を登録。**18run**を実行し、条件・人口属性・地域ID・RNG seed・出力軌跡・hash・依存版・性能をJSONに保存する。現在は`MultiSim`の逐次実行を使う。プロセス並列は作業環境のsocket制限で試験失敗したため採用していない。

地域IDはモデルラベルとrun metadataを通して保持し、年齢と性別はPeopleの初期値へ正確に渡したことを検査する。年齢は仮想帯の中点、SIRの感染率に年齢・性別効果はない。施設等の文脈フィールドも保存するが因果パラメータには使用しない。地域間移動、世帯接触、エボラ自然史、実測値への校正は含めない。

同じ`cohort-1`仕様をVirtual DRCと仮想fixtureが返す。ただし本adapterは`synthetic`のみ受け付け、実DRC推計値を無承認の伝播モデルへ入れることを拒否する。これは接続試験の境界であり、実社会モデル完成との主張ではない。追加の個人・世帯adapterを共通cohort契約の外側に追加できる。

実験の出力は`model_output`、入力は`synthetic`。seed範囲は実世界の信頼区間ではない。モデル版、入力hash、adapter hash、数値出力を保存し、時間・RSSは科学的出力hashから分離する。再実行による上書きを避けるには`--output`で新しいrun artifactを指定し、採択時に既定の表示artifactだけを更新する。

## 疾病モジュールと観測の接続

`EbolaStudy`は既存7報告＋2020年中間報告1件を共通インターフェースで返す。出典・期間・症例定義・公表日・cutoff・改訂関係を保持。`context(report_id)`で現地域プロファイルを参照できる。`available_as_of`では公表日不明の資料を除外する。これは資料の時点選択であり、取得されていない改訂履歴を復元するものではない。

地域対応は明示的なprovince context表に限定し、歴史的境界同一性は未確認。流行総数を個々の州へ配分しない。2025人口との時点不一致から`incidence_rate`は例外を返す。現在可能なのは総数・記述的死亡/症例比・利用可能cutoff比較と社会文脈の併記。予測・介入評価には観測過程、過去分母、移動／接触、介入実施・到達範囲、独立または時間holdout検証が必要である。

## 公開画面

Overview／Virtual DRC／Epidemiological Research／Research Laboratory／Data & Methodsに再構成。地図選択と地域プロファイル・年齢構成・Python例が連動する。Starsimの実行結果はregion・scenarioで選択できる。計算はPythonで、ブラウザは表示に限定。旧世帯・IPF・2状態実験は`technical-archive.html`に保存し、コードと登録済み結果も維持する。

次の課題は、研究課題に対応した観測写像と検証計画を決めた上で、実地域コホートを使うモデルを採択すること。全国個票生成や長いSitRep収集を先行条件にしない。
