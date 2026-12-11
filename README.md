# DRC Digital Twin

コンゴ民主共和国の地理・人口・社会経済・保健医療データを統合する疫学研究基盤です。第1フェーズの Virtual DRC では、州境界26件と全国人口推計（2020–2025年）を閲覧できます。既存の保健ゾーン別人口・人口密度・Relative Wealth Index（RWI）はローカルで確認できます。

- [Virtual DRC](https://mosuzuki.github.io/drc-digital-twin/)
- [既存リポジトリの監査](docs/legacy-audit.md) · [データカタログ](docs/data-catalog.md) · [機械可読カタログ](data/catalog.json)
- [アーキテクチャとデータ契約](docs/architecture.md) · [方法論](docs/methods.md) · [ロードマップ](docs/roadmap.md)
- [エボラ研究モジュール](modules/ebola/README.md)

## 公開サイトをローカルで確認する

Python 3.10以降が必要です。固定URLから取得した州境界を gzip で同梱し、展開したバイト列を SHA-256 で照合します。サイトのビルドはオフラインでも実行できます。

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

アダプターは既存リポジトリの固定コミットを `git show` で読み取ります。Pages ワークフローは `_site/` のみ配信します。

## GitHub Pages

Settings → Pages → Build and deployment → Source で **GitHub Actions** を選びます。Actions の **Validate and publish Virtual DRC** を main で実行できます。main への push でも検証・デプロイが走ります。

コードは [MIT](LICENSE) です。地理・人口データには個別の利用条件が適用されます。州境界の帰属は geoBoundaries、© OpenStreetMap contributors、Wambacher です。境界データは [ODbL 1.0](https://www.openstreetmap.org/copyright)、WDI 人口系列は [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) です。
