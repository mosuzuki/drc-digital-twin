# DRC Digital Twin

公開データに基づくDRCの疫学研究基盤です。[Outbreak Replay](https://mosuzuki.github.io/drc-digital-twin/) で東部DRCの2018–20年流行（収録は2020年1月まで）と2026年の報告値を再生できます。[入力形式・収録範囲・制約](docs/replay.md)を参照してください。架空の島のデモは実際の感染の推定・予測ではありません。

Virtual DRC SDK v0.5では、地域・年齢性別人口をPythonから読み、社会・保健医療・地理・品質情報と一緒に利用できます。Starsimによる仮想地域の接続試験と、過去エボラ資料の地域context参照を実装しています。実DRCの伝播予測・介入評価は未実装です。

- [Research Laboratory](https://mosuzuki.github.io/drc-digital-twin/#research) では、感染症とは独立したLorenz-96の観測前後、真値、誤差、区間を再生できます。[研究比較と再現手順](docs/assimilation.md) · [動画](https://mosuzuki.github.io/drc-digital-twin/media/assimilation.mp4)
- [Virtual DRC](https://mosuzuki.github.io/drc-digital-twin/#virtual-drc) · [Outbreak Library](https://mosuzuki.github.io/drc-digital-twin/#library) · [Data & Methods](https://mosuzuki.github.io/drc-digital-twin/#methods)
- [既存リポジトリの監査](docs/legacy-audit.md) · [データカタログ](docs/data-catalog.md) · [機械可読カタログ](data/catalog.json)
- [アーキテクチャとデータ契約](docs/architecture.md) · [方法論](docs/methods.md) · [ロードマップ](docs/roadmap.md)
- [エボラ研究モジュール](modules/ebola/README.md)

## 公開サイトをローカルで確認する

Python 3.11以降（研究環境は3.12で検証）が必要です。固定URLから取得した州境界を gzip で同梱し、展開したバイト列を SHA-256 で照合します。サイトのビルドはオフラインでも実行できます。

```sh
python scripts/build.py
python -m unittest discover -s tests -v
python -m http.server 8000 --bind 127.0.0.1 --directory _site
```

## 既存データをローカルで確認する

```sh
git clone https://github.com/mosuzuki/drc_mobility.git ../drc_mobility
python scripts/build.py --legacy ../drc_mobility
LEGACY_REPO=../drc_mobility python -m unittest discover -s tests -v
python -m http.server 8001 --bind 127.0.0.1 --directory _preview
```

旧データの品質確認用アダプターは既存リポジトリの固定コミットを `git show` で読み取ります。Pages ワークフローは `_site/` のみ配信します。

## GitHub Pages

Settings → Pages → Build and deployment → Source で **GitHub Actions** を選びます。Actions の **Validate and publish Virtual DRC** を main で実行できます。main への push でも検証・デプロイが走ります。

コードは [MIT](LICENSE) です。地理・人口データには個別の利用条件が適用されます。州境界の帰属は geoBoundaries、© OpenStreetMap contributors、Wambacher です。境界データは [ODbL 1.0](https://www.openstreetmap.org/copyright)、WDI 人口系列は [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) です。

## Phase 2

Geography、Population、Society、Research、Data & Methodsを提供します。GRID3 v9.0、WorldPop 2025年齢性別格子、一次RWI集計、DHS世帯規模を統合しました。研究用SQLiteとWeb JSONは公開サイトから取得できます。[方法・再計算](docs/phase2.md)を参照してください。RWI部分はCC BY-NC 4.0、GRID3・WorldPop部分はCC BY 4.0です。Province表示はGRID3ゾーンを州属性で集約した保健サービス区域です。

[検証結果](docs/phase2-validation.md)

## Phase 3

30条件の反復実験、3,000仮想世帯・16,211仮想個人、IPF比較、GRID3 v4.4全26州人口の比較、独立したエボラ資料DBを実装しました。WebのTechnical Archiveから条件・乱数種を選んで過去の計算済み結果を閲覧できます。仮想個人は実在個人を再現するものではなく、世帯構成の現実適合は未達です。

- [方法論と再実行](docs/phase3-methods.md)
- [Phase 3検証記録](docs/phase3-validation.md)
- [データ品質と保管上の制約](docs/phase3-data-quality.md)
- [機械可読の取得マニフェスト](data/phase3/sources.json) · [実験結果](data/phase3/laboratory.json)

## Integrated Research Platform · v0.5

Regional age–sex cohorts are now the standard Virtual DRC representation. Python provides region selection, integrated profiles, population aggregation/comparison, provenance and quality; Ebola evidence uses a separate contextual adapter. A pinned Starsim installation executes an explicitly synthetic regional connection study. This is not a validated DRC/Ebola transmission model.

```sh
python scripts/build.py
python examples/virtual_drc.py
python scripts/validate_integrated.py
```

See [API and reproduction](docs/integrated-platform.md), [validation](docs/integrated-validation.md), [update runbook](docs/update-operations.md), and the [adopted roadmap](docs/roadmap.md). The public interface separates Outbreak Replay, Research Laboratory, Virtual DRC, Outbreak Library and Data & Methods. Earlier household/IPF/two-state experiments remain in the Technical Archive.
