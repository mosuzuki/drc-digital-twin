# 01 現行システム評価

対象・日付は[総括](README.md)。追跡ファイル80件を台帳化し、取得・処理・出力・モデル・テスト・Web・文書をモジュール単位で確認した。台帳は完全な行単位コード監査を意味しない。ファイル別分類を[evidence/classification.json](evidence/classification.json)に保存する。

## 研究資産の評価と処置

| 資産／実装 | 現在の価値・信頼性 | 接続性／問題 | 処置 |
|---|---|---|---|
| `data/phase2-snapshot.json.gz`、`scripts/process_phase2.py`、`export_phase2.py` | 519 Zone、9,720 Area、年齢性別人口を同じ地理上で探索できる中核資産 | SQLiteの境界は表示用簡略化。元の地理版・時点を保持して研究用境界と分ける必要 | **維持**（契約を改修） |
| `scripts/acquire.py`、`data/phase2-sources.json`等の出典情報 | ページング、ハッシュ、上流出典を再利用できる | 上流変更、取得失敗、対象年・地理版・取得日の検証を強化 | **改修** |
| `drc.sqlite` の population/indicator | 410,640人口行、1,557指標行。人口推計は実測人口ではない | 地域・属性・資料単位でモデルへ渡す標準入力がない | **統合**（Virtual DRCの入力ビュー） |
| Phase 3人口比較・境界品質・crosswalk候補 | 推計差と結合不確実性を可視化 | 異時点・異区域比較。IoU候補は行政上の履歴を証明しない | **維持** |
| DHSの世帯・年齢集計 | 仮定を制約し、合成人口の不適合を検出 | de facto/de jureが異なる。周辺から続柄・同居構造は識別できない | **維持** |
| `research/synthetic.py`、`run_laboratory.py`、標本・30実験 | 最大剰余、乱数種、IPFの検証例として有用 | 全国分布からの無作為割当。女性世帯主約51%はDHS28%と不適合 | **研究用アーカイブへ移動**を提案。今は移動しない |
| `research/dynamic.py`、`web/dynamic-engine.js`、Phase 4実験 | 人数保存・再実行の技術確認 | DRCデータも観測モデルも参照しない2状態遷移。疾病・社会現象の説明力は未検証 | **研究用アーカイブへ移動**を提案 |
| World Bank全国年次5指標 | 2000–2025の全国的背景の比較 | 地域状態の動的更新には使えない。130行中129値、1欠測 | **統合**（Context時系列） |
| `acquire_phase4.py`、`export_phase4.py` | reference periodと取得日の分離を開始 | 上書き取得。revision表0行。時点スナップショット・改訂履歴の実用実装ではない | **改修** |
| `modules/ebola`、`ebola.sqlite` | 3流行7報告と出典間相違を保持 | WHO/CDCの一致は独立観測による検証ではない | **維持**・観測台帳へ**統合** |
| `historical.sqlite`、`data/phase4/ebola-interim.json` | 2020流行の2報告時点 | 累積2点は発症週別曲線ではない。別DBの分離は良いが報告契約が重複 | **統合**（疾病別observation/report契約） |
| `scripts/build.py`、静的Web、Pages CI | 軽量で費用依存の小さい公開基盤、決定的ビルド | 長い単一ページ、資料と仮想実験が並列、DBダウンロードと計算接続は別 | **改修**（表示・計算の分離は維持） |
| `tests/*` | ハッシュ、集計、参照整合、実験再現を自動検査 | 科学的外部妥当性・因果識別・予測性能は検査しない | **維持**して観測・契約検査を追加 |
| 全国民を生成する既定経路、汎用2状態ベンチマークの拡張 | 現研究課題と結び付かない | 計算規模の拡大でデータ不足は解決しない | **今後の開発対象外**（研究課題が生じたら再評価） |

## 実測したDB構造

ビルド後の実測値は[evidence/database-counts.json](evidence/database-counts.json)。`drc.sqlite`は78,041,088 bytes、geography 10,266行（国1＋26＋519＋9,720）。空のsynthetic_run/household表はPhase 3の別DBと重複する設計痕跡。削除は互換性調査後に行う。

`laboratory.sqlite`はrun 30、household 3,000、person 16,211。`dynamic.sqlite`はsource 5、observation 130、revision 0。`ebola.sqlite`はreport 7、comparison 4。`historical.sqlite`はreport 2。この件数を「全国の動的社会」「流行の完全時系列」と呼ばない。

## 優先度付き技術・科学的負債

| 優先 | 問題と根拠 | 研究上の影響 | 対応 |
|---|---|---|---|
| P0 | 過去の症例と現在境界・2025分母の対応が未定義 | 地域罹患率の系統誤差 | 日付・版・母集団を必須とし、不整合を拒否 |
| P0 | Phase 4 revision表が空、取得が上書き | 過去に利用可能だった情報で検証できず情報漏洩 | append-only releaseとas-of照会 |
| P0 | 観測写像と検証プロトコルなし | モデル出力と報告件数を同一視 | definition/date_basis/ascertainment契約 |
| P1 | 表示用簡略化境界、セル中心割当、全原精度topology未検証 | 小区域人口・境界差の過信 | 原精度の解析資産を保持、誤差と未割当を出力 |
| P1 | `export_phase4.py`は原WBファイルを検査するが派生temporal全体のロックが不十分 | 元資料と派生値の不一致を見逃す | 原データ→変換→派生物のDAGとハッシュ |
| P1 | raw約505 MBは永続ミラー未設定 | 上流消失時の完全再構築が保証されない | 配布条件確認後にRelease等の保管先＋復元試験 |
| P1 | 取得日がコード内固定、地域ID・期間等の入力検査が弱い | 更新時の誤ラベル | 実行時メタデータと不変の対象期間を分離 |
| P2 | `dynamic.json`に全国統計と疾病資料を同梱 | 疾病非依存契約が曖昧 | presentation bundleでのみ統合、科学データ契約は分離 |
| P2 | Python/JS別RNG・別上限、Webはsyntax中心 | 同じseedから同じ計算と誤解 | 実装・RNG識別子を表示。科学計算は一つの実装を基準にする |
| P2 | `check_web.py`はPhase 3中心、出力ファイル集合をテストで固定 | UI変更が脆い、Phase 4操作検証が不足 | 契約単位テストと主要研究フローの回帰確認 |
| P2 | `copytree(..., dirs_exist_ok=True)`、ローカルlegacy配置依存 | 古い配信物・環境依存の残留リスク | 清潔なstagingと入力場所の設定化 |

既存テストの成功は「プログラムの登録条件下での整合性」であり、接触網、人口同時分布、政策効果の妥当性を意味しない。評価をverification／data validation／model validation／decision validityに分ける。
