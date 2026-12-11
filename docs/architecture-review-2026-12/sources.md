# 根拠資料・検索記録

確認日2026-12-11。外部コードの版は[evidence/frameworks.json](evidence/frameworks.json)。論文・公式文書の要約であり、外部の文章・コードを本リポジトリへ転載していない。

## 調査方法と範囲

候補を研究目的、モデル構造、入力、粒度、検証、計算環境、許諾、再利用、DRC適合で比較した。公式サイト・論文・リポジトリを優先。代表的検索語は `GLEAM model software`, `Mesa OpenABM Covasim FRED EMOD license`, `synthetic population IPF framework`, `public health digital twins review 2025`, `Starsim disease modeling MIT 2025`, `AI Scientist v2 Agent Laboratory co-scientist 2025`, `DRC Ebola conflict model`, `Vossler Ebola 6104188`, `WHO Ebola 2019 situation reports`, `DRC Ebola vaccine test negative 2024`。

採用：目的と構造が確認でき、コード／公式仕様／研究本文のいずれかに到達できるもの。優先順位は疫学用途・公開データ適合・DRCエボラ・2025年以降AI科学。除外／保留：出所不明の紹介、コードがあると称するだけのもの、対象が違い入力・検証を説明できないもの。患者DTは比較概念として含め、人口DTの実装実績には数えない。

網羅的データベース検索、二重スクリーニング、バイアス評価の正式ツール、全研究の再解析は実施していない。これは設計のための構造化スコーピング調査であり、システマティックレビューを完了したとの主張ではない。

## 基盤・方法論

| ID | 一次資料・公式コード | 確認範囲 |
|---|---|---|
| S01 | Van den Broeck et al. 2011 [doi:10.1186/1471-2334-11-37](https://doi.org/10.1186/1471-2334-11-37)、[GLEAMviz](https://www.gleamviz.org/) | 論文・公式client/server構造。engineライセンス未確認 |
| S02 | [Mesa docs](https://mesa.readthedocs.io/stable/)、[mesa/mesa](https://github.com/mesa/mesa) | root、README、Apache-2.0、固定head。現API全体の実行検証なし |
| S03 | [OpenABM-Covid19](https://github.com/BDI-pathogens/OpenABM-Covid19)、[論文 PMID34252083](https://pubmed.ncbi.nlm.nih.gov/34252083/) | root・README・GPL-3.0、疾病特化構造 |
| S04 | Kerr et al. 2021 [doi:10.1371/journal.pcbi.1009149](https://doi.org/10.1371/journal.pcbi.1009149)、[公式概要](https://docs.covasim.org/overview.html)、[変更履歴](https://docs.covasim.org/whatsnew.html) | 論文・公式docs。旧GitHub URLの取得はredirect処理で未完、現versionのライセンス記述は公式変更履歴を参照 |
| S05 | [FRED](https://fred.publichealth.pitt.edu/about)、[公開コード](https://github.com/PublicHealthDynamicsLab/FRED)、Grefenstette et al. 2013 [doi:10.1186/1471-2458-13-940](https://doi.org/10.1186/1471-2458-13-940) | root・README・現EULAを確認。商用版との違いを保持 |
| S06 | [EMOD公式](https://emod.idmod.org/)、[EMOD-Hub/EMOD](https://github.com/EMOD-Hub/EMOD) | root・README・MIT、保守注記。idmtoolsの個別コード取得は今回未完 |
| S07 | [Starsim docs](https://docs.starsim.org/)、[Starsim](https://starsim.org/)、[コード](https://github.com/starsimhub/starsim) | LICENSE、`starsim/run.py`、`tests/test_run.py`をcommit `2f4870faacddce84739687e821bb4b21607c3581`で確認。実行は未実施 |
| S08 | [SynthPops](https://github.com/synthpops/synthpops) | root・README・MIT、保守停止と対象地域の記載 |
| S09 | [UDST synthpop](https://github.com/UDST/synthpop) | root・README・BSD-3-Clause。現在環境での互換性未測定 |
| S10 | Schmidgall et al. [Agent Laboratory, arXiv:2501.04227v2](https://arxiv.org/abs/2501.04227v2)、[コード](https://github.com/SamuelSchmidgall/AgentLaboratory) | 2025年論文、root・README・MIT。臨床／疫学妥当性を確認した研究ではない |
| S11 | Yamada et al. [AI Scientist-v2, arXiv:2504.08066](https://arxiv.org/abs/2504.08066)、[コード](https://github.com/SakanaAI/AI-Scientist-v2) | 2025年論文、root・README・独自license。ML研究評価と疫学研究を区別 |
| S12 | Gottweis et al. [Co-Scientist, arXiv:2502.18864v2](https://arxiv.org/abs/2502.18864v2)、[Google公式紹介](https://research.google/blog/accelerating-scientific-breakthroughs-with-an-ai-co-scientist/) | 初出2025、v2は2026-06-29。論文・公式説明。再利用engineは未確認 |
| S13 | Cao, Zhou, Zhao. 2026. [Applications of digital twins in public health, doi:10.1016/j.mdmed.2026.100013](https://doi.org/10.1016/j.mdmed.2026.100013) | 公衆衛生DTのcritical review、公開abstract・概要。個別実装の再検証ではない |
| S14 | Tudor et al. 2025. [Human digital twins scoping review, doi:10.1038/s41746-025-01910-w](https://doi.org/10.1038/s41746-025-01910-w) | 患者DTレビューの方法・abstract。国全体の社会モデルとは対象が違う |

## エボラ

| ID | 出典 | 資料の利用区分 |
|---|---|---|
| E01 | [WHO DON 2019-08-29](https://www.who.int/emergencies/disease-outbreak-news/item/2019-DON187) | Zone表、21日窓、alert日付注記を確認。未抽出 |
| E02 | [WHO DON 2019-09-19](https://www.who.int/emergencies/disease-outbreak-news/item/2019-don324) | 週次件数と対応中断の記録を確認。未抽出 |
| E03 | [WHO DON 2019-12-05](https://www.who.int/emergencies/disease-outbreak-news/item/2019-DON224) | 発症週・区域図、欠測・遅延注記、alert/contact指標を確認。図の数値化未実施 |
| E04 | [WHO 2021-DON325](https://www.who.int/emergencies/disease-outbreak-news/item/2021-DON325)、[2021流行概要](https://www.who.int/emergencies/situations/ebola-2021-north-kivu)、[AFRO bulletin week18](https://iris.who.int/bitstream/handle/10665/341115/OEW18-2602052021.pdf) | 2–5月流行、定義・区域・時点。2021年全体とは呼ばない |
| E05 | [WHO/DRC After Action Review 2021](https://extranet.who.int/sph/sites/default/files/document-library/document/1.%20AAR%20EVD%20DRC%20Final%20Report%20June%202021_ENG.pdf) | 対応の過程評価資料。報告書の存在・概要を確認、全表の抽出は未実施 |
| E06 | Vossler et al. 2022. [doi:10.1038/s41598-022-09564-4](https://doi.org/10.1038/s41598-022-09564-4)、[公開本文](https://pmc.ncbi.nlm.nih.gov/articles/PMC8972744/)、[登録先Zenodo](https://doi.org/10.5281/zenodo.6104188) | 論文のdata/code availabilityを確認。Zenodo実体取得は失敗、内容・許諾未確認。個票は追加していない |
| E07 | [CDC outbreak history](https://www.cdc.gov/ebola/outbreaks/index.html) | 総括照合。2021年2流行を区別 |
| E08 | Wells et al. 2019. [doi:10.1073/pnas.1913980116](https://doi.org/10.1073/pnas.1913980116)、[PMID31636188](https://pubmed.ncbi.nlm.nih.gov/31636188/) | 問い・データ・伝播制御モデルの確認。再解析・コード実行未実施 |
| E09 | Meakin et al. 2024. [doi:10.1016/S1473-3099(24)00419-5](https://doi.org/10.1016/S1473-3099(24)00419-5)、[PMID39178866](https://pubmed.ncbi.nlm.nih.gov/39178866/) | test-negative設計・対象を確認。個票利用可否未確認 |
| E10 | [NEJM 2024, doi:10.1056/NEJMoa1904387](https://doi.org/10.1056/NEJMoa1904387) | ring接種後の評価。実体データ・コードの再利用未検証 |

Phase 2/3の元データの正確なURL、版、hashは既存`data/`のmanifest/lockと`docs/data-catalog.md`、`docs/phase3-data-quality.md`を参照する。今回新しい人口・地理原データを取得したとの主張はしない。研究資料として確認した候補と、取得・変換済み研究データを区別する。
