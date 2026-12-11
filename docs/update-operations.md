# 更新・研究支援の実行手順

## 責任の分離

| 段階 | 主体・操作 | 必須確認／次への受渡し |
|---|---|---|
| 探索 | Dots等が登録したprovider・文献を監視 | URL、公開日、対象、版、利用条件を候補台帳に。自動採用しない |
| 取得 | 担当者が`acquire*.py`を個別branchで実行 | 現取得スクリプトには上書き・固定日付の負債がある。旧rawとmanifestを保存し、取得日・対象年を明示してから実行 |
| 検証 | 決定的コードと担当者 | 件数、国、期間、単位、UID、欠測、hash、集計、地理結合差。未解決は保留 |
| DB更新 | `python scripts/build.py` | 新snapshot、既存テーブル維持、表示用境界の区別。旧DBを別releaseとして保存 |
| 研究実行 | 承認済みプログラム／config | 入力・モデル・環境・RNGを固定。仮想接続試験は`run_integrated.py --verify --output <new-file>` |
| 結果検証 | 決定的テスト＋研究者 | 再現・保存則はコード、識別可能性・独立性・解釈は研究者。未採択の方法変更を生産研究へ反映しない |
| Web反映 | テスト成功後のGitHub Actions | build＋research-engineの両job成功後のみPagesをdeploy。実装されていない予測等を表示しない |

```sh
# 旧releaseを保管してから新DBを作る
python scripts/build.py
python scripts/validate_integrated.py --database _site/drc.sqlite \
  --baseline /path/to/previous/drc.sqlite --output release-diff.json
python -m unittest discover -s tests -v
RUN_STARSIM_TESTS=1 .venv/bin/python -m unittest discover -s tests -p test_integrated.py -v
python scripts/check_integrated_web.py --chromium ''
```

差分コマンドは人口合計・地域指標・品質の版間差を出す。これは人口の実際の時間変化とは呼ばない。地域数変更は自動承認せずvalidationが停止する。元raw約505 MBの永続外部ミラーは未設定。配布条件を確認した保管先と復元試験は残課題で、Gitのhashだけでrawの可用性を保証しない。

Source/definition/region変更は関連snapshotと研究runの再評価を必要とする。`data/integrated`の既定artifact更新はconfig・adapter・出力hashを確認し、旧版はGit履歴で保持。ベンチマークの性能値は同一環境でも変動するので数値軌跡とは別に比較する。

文献台帳にはDOI/URL、版、研究集団、入力、仮定、検証独立性、code commit、ライセンス、確認範囲を記す。AIの仮説・要約・コード提案を観測値として登録しない。科学的課題、推定対象、因果識別、モデル・観測過程、結果の採否・公表は研究者が判断する。

現時点でDotsの定期タスク・自動取得・外部通知は設定していない。有料サービスは不要。Actionsは小規模の固定入力検証を担い、公開サイトは計算ジョブを受け付けない。
