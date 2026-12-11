# 既存ダッシュボードの監査

2026-12-11に [drc_mobility の固定コミット](https://github.com/mosuzuki/drc_mobility/tree/9cfd2604baf9fd9364f77916f377e688672e817a) と資産履歴を確認した。該当4資産は初期アップロード `a84afdd` に遡る。現在のツリーに元入力一式や前処理スクリプトは見当たらず、派生資産のバイト単位の再現と一次データからの再計算は区別する。

| 場所 | 役割・処理 | 第1フェーズでの扱い |
|---|---|---|
| `index.html`、`assets/app.js`、`assets/style.css` | 日英の静的ダッシュボード。入力取得、地図、集計、図表をブラウザで実行。人口は月選択、面積と組み合わせて密度を計算。RWIは中央値優先で順位化 | データの解釈を参照。新規 UI は別実装 |
| `population_by_hz.csv` | 27,864行、387 ID、72か月。画面は Flowminder / HDX を出典表示 | 2026-04の断面をレビュー用に再利用。一次リリースの対応は未確定 |
| `health_zones.geojson` | CRS84の424件、うち320件に一意ID。画面はHDXとGRID3を案内 | ローカル地図に再利用。元リリース、加工・面積算出の出典を要確認 |
| `health_zone_rwi.csv` | 412行。311件に一意ID。中央値・四分位・点数等あり | 中央値を再利用。一次製品候補はMeta。上流時点・集計重み・結合条件の来歴を要確認 |
| `monthly_flows.csv`、`destinations.csv` | ID間の月次移動と目的地情報。Flowminder / HDX の表示あり | 対象地域ペアの選別、移動／転居の定義、秘匿・欠測と利用条件を確認してから評価 |
| `air_adjustment.csv`、`scenarios.csv`、`uganda_*` | 既存の仮定・越境データ・シナリオ | 現基盤の入力対象外 |
| `cases_by_hz.csv`、`*report*`、`response_indicators.csv`、`contact_followup_by_province.csv`、`health_zone_activity_status.csv`、`international_cases.json`、`outbreak_zones.csv`、`sitrep_daily_notifications.csv` | エボラ報告、発生地域と対応系列。全国・州・ゾーンで対象時点や定義が異なる | モジュールに取り込む際に報告日と基準日、症例定義、地理・版を照合 |
| `rt_estimates.csv`、`cfr_estimates.csv`、`*forecast*`、`*projection*`、`true_infection_estimate.json` | 疾病固有の推定と予測出力 | 既存推定・予測の来歴を参照可能。基盤からは独立 |
| `scripts/import_*_report.py`、`update_to_n201.py`、`refresh_*.py` | 報告取込、既存データとダッシュボードの更新 | 報告日基準の来歴管理の参照 |
| `scripts/validate_public.py`、`scripts/build_site.py`、`.github/workflows/pages.yml` | 公開データの検査、静的成果物の構成、Pages 配信 | 公開成果物を限定する運用を採用 |

確認した断面では、人口387行中67 IDが境界に結合せず、67行がゼロだった。件数が同じでも原因は確定していない。境界側で人口・密度を表示できるのは各270件。RWIはIDで311件、両側ともIDが空のものを州名・ゾーン名の完全一致で101件結合し、計412件を表示できる。後者は未検証の候補結合であり、永続IDを付与していない。元データ・既存サイトの編集は作業対象外。
