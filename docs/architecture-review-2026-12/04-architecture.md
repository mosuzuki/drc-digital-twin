# 04 推奨アーキテクチャ

## 社会表現の選択肢

| 基準 | A 地域・属性集団 | B 全国個人・世帯ABM | C 集団＋限定個人のhybrid |
|---|---|---|---|
| 公開情報による裏付け | 年齢性別人口・地理に比較的適合 | 世帯・学校・職場・接触の結合が不足 | 集団部分は裏付け可能、個人部分は別のデータ要件 |
| 適する問い | 地域負荷、年齢構成、観測差、広域伝播 | 世帯内感染、接触追跡、細かな行動介入 | 地域間拡散と局所介入の相互作用 |
| 識別可能性 | パラメータを絞りやすいが移動・把握率は別途必要 | 多くの仮定が同じ集計曲線に適合し得る | couplingと局所構造の識別が追加課題 |
| 負荷・更新 | 地域×属性×時間×反復、差分更新しやすい | 個人・辺×時間×反復、保存・更新が重い | 局所範囲を制限できるが同期処理が複雑 |
| 観測による検証 | Zone等の集計と対応しやすい | 個人・世帯観測なしには内部構造の検証が難しい | 局所と広域の両方の検証が必要 |
| 判断 | **次段階の標準** | **現段階で採らない** | **拡張可能性を確保、必要な問いが成立してから実装** |

推奨案はAを実装し、契約上Cを許容するもの。すべての感染症に一つの状態遷移モデルを強制しない。記述統計、統計的予測、メタ個体群、ABMは同じ観測・出典契約を使い、各研究に必要な機構だけ持つ。

## 七層と現行実装の対応

| 層 | 入力 → 出力 | 責任・接続 | 現行 → 提案配置 |
|---|---|---|---|
| Data Infrastructure | 原資料＋許諾＋release → 不変source/geo/indicator/observation | raw保管、版、品質、改訂。研究上の仮定で原資料を補わない | `scripts/acquire*`, `process_phase*`, `data/*` → `data/releases/`, `src/data/`（将来） |
| Virtual DRC | 同時点・同地理の人口／文脈 → versioned cohort snapshot | 疾病非依存。利用不可・未割当・地域粒度を明示 | `export_phase2.py`, `drc.sqlite` → `src/virtual_drc/`＋SQLite view |
| Research Models | 研究仕様＋Virtual DRC＋仮定 → latent state/derived outcome | 疾病機構・識別・推定対象を研究ごとに定義 | `research/*`, `modules/ebola` → `models/<study>/`、既存benchmarkはarchive候補 |
| Observation & Validation | 報告資料＋出力＋観測写像 → 比較・検証結果 | 発症/報告、遅延、把握率、定義、分母、holdoutを管理 | `ebola.sqlite`等、`tests/*`の一部 → `src/observation/`, `studies/<id>/validation/` |
| Computational Infrastructure | frozen manifest＋モデルadapter → run・ログ・結果 | RNG、環境、計算上限、失敗、再開。科学的採否は判断しない | `run_laboratory.py`, CI → `src/experiments/`、外部runner候補 |
| Research Interface | 検証済みexport＋能力表示 → 研究者向け閲覧 | 原資料／仮定／予測／検証を別表示。ブラウザに科学計算を強制しない | `web/*`, `scripts/build.py` → 既存静的配信を段階改修 |
| AI Orchestration | 登録済み監視先・研究課題・差分 → 根拠付き提案・変更案 | 出典・再現性支援、研究者承認、権限・予算 | `AGENTS.md`, Actions → task/evidence/decision register |

```mermaid
flowchart TD
  D["Data Infrastructure"] --> V["Virtual DRC"]
  D --> O["Observation & Validation"]
  V --> M["Research Models"]
  M --> C["Computational Infrastructure"]
  C --> O
  O --> I["Research Interface"]
  V --> I
  A["AI Orchestration"] -. "提案・監査" .-> D
  A -. "研究者レビュー" .-> M
  O -. "改訂・再検討" .-> M
```

## 具体的な一研究の経路

2019年のWHO報告を報告版別に保存し、当時のHealth Zoneとの対応を確認する。Virtual DRCは同じ時点と区域に対応できる人口を返す。対応できなければ人口率は返さず欠測理由を示す。研究モデルは発症週別報告を対象にするのか報告週別の件数を対象にするのかを宣言する。観測層が同じ定義・期間へ出力を集約し、当時入手可能だった版だけで学習し、事前に保留した後続報告と比較する。

潜在感染数をI、観測報告をYとすれば、単にI=Yとは置かない。例えばYは、感染から発症・検査・報告までの遅延、把握確率、症例定義、地域集計を通る。これを `Y ~ H(I, delay, ascertainment, case_definition, geography)` として研究仕様に記す。Hの要素が識別できなければ固定仮定と感度範囲を登録するか、Yそのものの記述に研究を限定する。

## 実装方式の比較

| 方式 | 利点 | 制約 | 判断 |
|---|---|---|---|
| Python modular monolith＋SQLite/export＋Pages | 現資産を維持、追跡容易、少人数運用 | 大規模同時利用・重い並列計算には別環境が必要 | **当面推奨** |
| サービス分割・外部API・常時稼働計算 | 対話的研究ジョブ、多人数利用 | 認証、料金、運用、失敗回復の負担 | 現研究課題では保留 |
| ブラウザ主体JS/WASM | 小規模の教育・感度探索、サーバ不要 | ブラウザ差、長時間計算、入力・環境固定の困難 | 採択済みモデルの縮小版のみ将来検討 |

Pythonは原資料処理・統計・モデルの基準実装、Actionsは小規模の決定的検証と承認済みバッチ、Pagesは表示に使う。列指向Parquetは反復結果や地域コホートがSQLiteの配信負荷を超えた段階で採用する。rawはGitへ無制限に入れず、許諾済みアーカイブの識別子・ハッシュをGitで管理する。HPCや有料サービスは必須にしない。

hybridへ進む場合、個体が表す人数と集団状態の重複を禁止する。移出入・出生死亡・局所への受渡しをイベントとして保存し、各stepで保存則を検査する。粗細の境界が検証できるまでは全国へ拡張しない。
