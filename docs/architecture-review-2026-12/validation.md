# 設計レビューの検証記録

実施日2026-12-11。対象baseline `ad9b8c985e0f6bd1719a3a19c60b20bfc7d1573a`。参照専用legacyは`9cfd2604baf9fd9364f77916f377e688672e817a`。Python 3.12.16、Node v24.24.0。

## 実行結果

| 確認 | 結果 | 解釈 |
|---|---|---|
| `python -m unittest discover -s tests -v` | 26件中25件通過、legacy指定なしの1件skip | 通常CIに相当する基本確認 |
| `LEGACY_REPO=../legacy python -m unittest discover -s tests -v` | **26件すべて通過、skip 0** | 元資産の固定スナップショット・結合の検査も実施 |
| `python scripts/build.py` | 成功、18配信ファイル | 公開物の再現性は既存テスト内で2回のhash一致を確認 |
| `node --check`（app/lab/dynamic/dynamic-engine） | 4ファイル成功 | 構文検査。ブラウザ動作や科学的妥当性の確認ではない |
| SQLite件数確認 | [database-counts.json](evidence/database-counts.json) | revision 0、historical report 2など現状認識を実体で確認 |
| baseline追跡80ファイルのSHA-256比較 | 既存ファイル変更0 | 今回はレビュー文書・根拠台帳のみ追加 |
| 参照専用`drc_mobility`のgit status | clean | コード・データを変更していない |
| 文書ローカルリンク・JSON構文・分類網羅性 | 検査してからcommit | docs内の参照と80ファイルの分類が対応 |

テストログは[evidence/tests.txt](evidence/tests.txt)、生成物hashは[evidence/build-hashes.json](evidence/build-hashes.json)。このレビューはテストを増やして成功数を成果にしていない。既存機能の保持と、現行の検証が何を保証するかを確認した。

## 今回行っていない検証

- 外部モデルのインストール／実行、DRCでの性能・予測・介入効果の測定。
- 505 MB規模の全rawの再ダウンロード、原精度の全境界topology再計算、永続ミラーからの復元。
- WHO資料の全期間抽出、図の数値化、匿名個票・MCMCコードの取得・解析。Zenodo実体取得は失敗した。
- browser UIの操作テスト再実行。UIコードは変更していない。
- 科学的方法の承認、mainへのmerge、サイトの再デプロイ。

既存テストが通っても、女性世帯主分布の不適合、地域別社会構造の未表現、移動・接触・観測モデル不足は残る。旧検証記録は今回の再検証と区別して引用した。過去の原精度部分検査が全境界検証へ昇格することはない。

## 変更の範囲

研究者が確認できるreview branchに文書を保存する。既存AGENTS.mdは人の確認後にmainへ反映する運用を規定し、今回の依頼も主要engineの全面改修を保留している。このため、設計判断を採択済みとして既存roadmap・Web・engineへ適用しない。次の実装は本資料の研究優先順位と契約についてのレビュー後に進める。
