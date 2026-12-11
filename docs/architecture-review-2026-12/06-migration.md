# 06 再利用・整理計画とResearch Interface

以下はレビュー後の移行案である。このブランチでは文書のみ追加し、既存ファイルは移動・削除しない。

| 現在 | 移行先の責任 | 方法・互換性 |
|---|---|---|
| Phase 2 snapshot／ロック／集計 | Data＋Virtual DRC | immutable releaseとして登録、現exportをadapter化。既存JSONとDBは当面出力を維持 |
| `scripts/process_phase2.py`等の一体処理 | 取得、変換、検査、export | 関数単位で切り出す。入力hash固定で人口・件数・未割当が変わらないことを先に検査 |
| `drc.sqlite`の空synthetic表 | 互換用の旧schema | 利用者を調べ、schema version追加後に非推奨化。無断削除しない |
| Phase 3人口比較／topology／DHS | Validation＋Data & Methods | 成果と限界を現行のまま引き継ぎ、原精度追加検査を別版で保存 |
| `research/synthetic.py`、IPF、30run、標本 | `research/archive/synthetic-v0.3/`候補 | 相対import、lock、テストを調整した専用PR。再現コマンド・旧URL対応を付ける |
| `research/dynamic.py`、JS engine、30run | `research/archive/two-state-v0.4/`候補 | 教育・実装検証資料と明示。現実のDRCの研究結果から離す。再現性テストは保持 |
| Phase 4全国指標 | Context時系列 | 旧指標も維持し、release版と改訂の取込みを追加。国統計を地域stateへ複製しない |
| Phase 3/4のEbola report DB | 疾病別Report/Observation台帳 | 原報告IDを残して変換。総数と期間値は別statistic。旧export互換ビューを用意 |
| `build.py`, `web/app.js`, `lab.js`, `dynamic.js` | 統合研究interface | 既存地図・フィルタを再利用。計算済み技術成果を研究の成熟度に合わせて配置 |
| 旧docs・roadmap | 過去フェーズの検証記録 | 書き換えず保存。採択後に新roadmapへのリンクとsuperseded状態を追加 |

## 六つの画面と受入条件

| 画面 | 表示するもの | 現行機能の受け皿／検証 |
|---|---|---|
| Overview | 研究目的、現在できる研究・できない研究、データ／モデル／検証の成熟度 | 技術的実験件数を完成度の代替にしない。最終更新と対象版を表示 |
| Virtual DRC | 地理＋人口＋社会＋医療の同一地域ビュー | Geography/Population/Societyの全切替・検索を維持。指標の対象時点が異なれば警告表示 |
| Epidemiological Research | 研究課題、流行資料、定義、発症／報告時間、対応記録 | Historical Outbreaksを統合。総数・時系列・因果的推定を別表示。資料不足は明記 |
| Research Laboratory | 採択されたstudyの入力、仮定、run、モデル比較 | 未採択モデルは研究結果と混ぜない。技術archiveへのリンクを残す |
| Validation | 地理・集計・再現・モデル外部評価、未解決事項 | テスト成功と科学的妥当性を別欄。保留資料・独立性・未評価を表示 |
| Data & Methods | release、許諾、方法、コードcommit、更新差分、技術archive | 大容量DBは説明付きdownload。原精度地理と表示用地理の区別 |

ブラウザの時点選択は「データ対象期間」と「公表版」を別にする。年を動かしたときに存在しない地域値を生成しない。同一研究の観測・仮定・出力を横断して確認できるURL／study IDを設ける。スマートフォン、既存地域切替、データ取得エラー、欠測、数値ラベルを回帰試験する。

## ロールバック・互換性

各移行は一つの責任に絞り、入力hash・既存exportと比較する。変更前artifactを残し、違いはmethod changeかbug fixかを分類。method changeは再解析の範囲を登録する。旧主要URLは保持または明示的なredirect。採択されなければ現サイトと基盤をそのまま維持できる構成にする。

元リポジトリ`mosuzuki/drc_mobility`は今後も読み取り専用である。参照取得を更新しても、そのコード・公開サイトへ変更を送らない。
