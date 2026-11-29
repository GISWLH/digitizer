<div align="center">

<img src="assets/brand/banner.svg" alt="Plotback — Figures in. Evidence out." width="100%">

### 論文の図から数値を読み戻す。見えない部分は、空のまま残す。

[![CI](https://github.com/GISWLH/plotback/actions/workflows/test.yml/badge.svg)](https://github.com/GISWLH/plotback/actions)
[![Release](https://img.shields.io/github/v/release/GISWLH/plotback?color=0089de&label=release)](https://github.com/GISWLH/plotback/releases)
![Python](https://img.shields.io/badge/python-3.11%2B-142723)
![License](https://img.shields.io/badge/software-MIT-d9f99d)
[![Agent skill](https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex-f54a8b)](SKILL.md)
[![Gallery](https://img.shields.io/badge/live-evidence%20gallery-0089de)](https://giswlh.github.io/plotback/)

[简体中文](README.md) · [English](README.en.md) · **日本語**

[ギャラリー](https://giswlh.github.io/plotback/) · [クイックスタート](#クイックスタート) · [仕組み](#仕組み) · [全スコア](#全スコア失敗例も含めて) · [エージェント](#ai-エージェントから使う) · [制約](#できないこと)

</div>

<p align="center"><img src="assets/readme/hero.gif" alt="実際の論文図：凡例をマスクし、走査線が実測 NEE 曲線を追跡して CSV 行が埋まっていく。隠れた時刻は空行になる" width="100%"></p>

<p align="center"><sub>実際の実行例：Mayen et al. (2024) Fig. 5a（CC BY 4.0）。青い標本点と CSV の各行は、公開済みの <a href="docs/cases/f05/data.csv">data.csv</a> そのものです。</sub></p>

公表された実測データの多くは、論文の図の中の曲線としてしか存在しません。手作業で点を拾うのは遅く、自動トレーサーは凡例や交差線の裏の空白を黙って埋めてしまいます。**Plotback** は見えている画素だけを抽出し、すべての欠損を記録します。CSV には、検証に必要な証拠一式が必ず付きます。CLI としても AI エージェントのスキルとしても使え、基盤は [THU Digitizer](https://github.com/Rimagination/thu-digitizer) です。

<table>
<tr>
<td width="33%" valign="top">

**🎯 凡例を意識したマスク**<br>
矩形・多角形・系列別の除外領域を、抽出と残存点の検査の両方に適用します。凡例の色見本がデータになることはありません。

</td>
<td width="33%" valign="top">

**🕳️ 隠れた部分は隠れたまま**<br>
補間・生成的な補修・参照値による穴埋めをしません。他の線に隠れた区間は、推測値ではなく空行になります。

</td>
<td width="33%" valign="top">

**🧾 証拠一式を出力**<br>
CSV、原図、マスク、重ね合わせ図、CSV からの再描画、比較図、誤差推定、SHA-256 による出典記録。すべての数値を画素まで遡れます。

</td>
</tr>
<tr>
<td valign="top">

**🌫️ 劣化したスキャンにも強い** <sup>v1.0</sup><br>
紙色とインクの分解、回転に強い座標枠、日単位の頂点フィット。ホールドアウトのストレス評価は 28.3% → 87.1%。

</td>
<td valign="top">

**🤖 エージェント対応**<br>
リポジトリのルートがそのままスキルです。Claude Code や Codex に「この図をデジタイズして」と頼めば、確認済みの CSV と証拠が返ります。

</td>
<td valign="top">

**🎨 AI 着色も監査可能**<br>
GPT image / Nano Banana で 1 系列だけを分離できます。測定値は常に原図の画素から取り、生成画像からは取りません。

</td>
</tr>
</table>

## クイックスタート

> Plotback は 2026 年 11 月まで *digitizer* という名前でした。コマンド、Python パッケージ（`digitizer_core`）、エージェントスキル名は当面 `digitizer` のままです。

```bash
git clone https://github.com/GISWLH/plotback.git && cd plotback
python3 -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
python -m pip install -e '.[dev,pdf]'

digitizer extract --config benchmarks/flux/f05/config.json --out runs/demo
# runs/demo/ → data.csv、overlay.png、comparison.png、legend-overlay.png、report.json
```

デモは同梱の実論文図を使い、API キーは不要です。自分の図で試すには：

```bash
digitizer render-pdf paper.pdf --page 4 --dpi 200 --out page4.png       # PDF のみ
digitizer inspect page4.png --plot-bounds 80,30,950,650 --out figure.json
# figure.json を確認：軸アンカー、対象系列、凡例の除外領域 → "reviewed": true
digitizer extract --config figure.json --out runs/my-figure
```

`inspect` は候補を提案するだけです（任意のローカル OCR：`pip install '.[ocr]'` の後 `inspect --ocr`）。軸・系列・マスクを人かエージェントが確認してから抽出が走ります。この確認ステップは意図的な設計です。詳しくは[設定](references/configuration.md)を参照してください。

## 仕組み

```mermaid
flowchart LR
    A["figure.png<br/>または PDF ページ"] --> B["inspect<br/>軸と凡例の候補"]
    B --> C{"確認<br/>アンカー · 系列 · マスク"}
    C --> D["extract<br/>見えるインクのみ"]
    D --> E[("data.csv<br/>欠損は空のまま")]
    D --> F["重ね合わせ · 再描画<br/>比較図"]
    D --> G["report.json<br/>SHA-256 · 誤差"]
```

実行のたびにこの証拠一式が出力されます。下のカードの左は論文の原図です。右は薄くした原図の上に `data.csv` を描き直したもので、位置合わせのずれが一目でわかります。ピンクの帯は空のまま残した区間、白抜きの丸はブラインド専門家が独立に拾った点です（[ラスター図の採点方法](#ラスター図の採点方法)を参照）。

<p align="center"><img src="docs/cases/f05/comparison.png" alt="f05 の証拠カード：論文の原図と、薄くした原図に重ねた CSV の再描画。凡例マスク、空の区間、専門家の取得点を表示" width="100%"></p>

## 全スコア、失敗例も含めて

<p align="center"><img src="assets/readme/scoreboard.png" alt="公開済みの全スコアを参照の種類ごとにまとめた棒グラフ。90% のしきい値線付き" width="100%"></p>

| 検証対象 | スコア | 参照 |
|---|---:|---|
| 凍結回帰 11 タスク（合成 8・原稿 3） | **98.20%** マクロ平均、11/11 ≥ 90% | 凍結された生成値 |
| Nature Medicine のヒートマップ、578 数値セル + 94 飽和区間 | **98.79%** 丸め考慮（生 84.60%） | 著者の補足データ表 |
| 実 FLUX 累積 NEE、2 曲線（f04） | **95.39%** | 独立した PDF ベクターパス |
| ラスターのみの塩性湿地パネル 4 枚（f05–f08） | **100%**、284/284（より厳しい ±0.25% では 80–96%） | ブラインド専門家の再デジタイズ · *新規* |
| 密な日別 FLUX パネル（f01–f03）、既定設定 | 52–64% · 困難事例 | 独立した PDF ベクターパス |
| f02 / f03 に `vertex_step`（Stein、日単位） | **95.9% / 92.9%** | 独立した PDF ベクターパス |
| ストレス評価：17 種の図 × 13 種の劣化、ホールドアウト | 28.3% → **87.1%**（v1.0 オプション） | 合成の真値 |

折れ線は、y 軸範囲の 1% 以内に入った標本の割合で採点し、欠損も分母に数えます。散布図は 1 対 1 の F1 です。いずれも開発用ベンチマークであり、任意の図での精度を保証するものではありません。[評価プロトコル](references/benchmark.md) · [FLUX プロトコル](references/flux-validation.md) · [頑健性の研究](references/robustness.md) · [機械可読な結果](benchmarks/results.json)

## 実際の論文、失敗も公開

FLUX セットは **2 本の論文から 8 パネル・12 曲線**で構成され、失敗例も公開しています。いずれもデジタイズの実演であり、新規観測サイトとしての登録ではありません。NEE、呼吸、分解された光合成量は意味を区別して記録しています。

<p align="center"><img src="docs/cases/f04/comparison.png" alt="f04 の証拠カード：累積 NEE の 2 曲線を CSV から再描画、PDF ベクターパスに対して 95.39%" width="100%"></p>

| 事例 | 参照 | スコア | データ |
|---|---|---:|---|
| f01 · 泥炭草地 · 日別 NEE | PDF ベクターパス | 52.24% · 困難事例 | [CSV](docs/cases/f01/data.csv) · [カード](docs/cases/f01/comparison.png) |
| f02 · 泥炭草地 · 生態系呼吸 | PDF ベクターパス | 63.84% · 困難事例 | [CSV](docs/cases/f02/data.csv) · [カード](docs/cases/f02/comparison.png) |
| f03 · 泥炭草地 · 総生態系光合成 | PDF ベクターパス | 53.87% · 困難事例 | [CSV](docs/cases/f03/data.csv) · [カード](docs/cases/f03/comparison.png) |
| f04 · 泥炭草地 · 累積 NEE | PDF ベクターパス | **95.39%** | [CSV](docs/cases/f04/data.csv) · [カード](docs/cases/f04/comparison.png) |
| f05 · 塩性湿地の実測 NEE · 冬 | ブラインド専門家 | **100% · 64/64** | [CSV](docs/cases/f05/data.csv) · [カード](docs/cases/f05/comparison.png) · [参照](benchmarks/flux/f05/expert_reference.csv) |
| f06 · 塩性湿地の実測 NEE · 春 | ブラインド専門家 | **100% · 74/74** | [CSV](docs/cases/f06/data.csv) · [カード](docs/cases/f06/comparison.png) · [参照](benchmarks/flux/f06/expert_reference.csv) |
| f07 · 塩性湿地の実測 NEE · 夏 | ブラインド専門家 | **100% · 75/75** | [CSV](docs/cases/f07/data.csv) · [カード](docs/cases/f07/comparison.png) · [参照](benchmarks/flux/f07/expert_reference.csv) |
| f08 · 塩性湿地の実測 NEE · 秋 | ブラインド専門家 | **100% · 71/71** | [CSV](docs/cases/f08/data.csv) · [カード](docs/cases/f08/comparison.png) · [参照](benchmarks/flux/f08/expert_reference.csv) |

泥炭草地の日別系列には欠測補完が含まれ、Reco/GEP は分解推定量です。どちらも独立した直接観測とは表示していません。

### ラスター図の採点方法

Mayen et al. (2024) の Fig. 5 はラスター画像しかなく、著者データも依頼ベースでしか入手できません。そのため f05–f08 と a02 はこれまで**未採点**でした。現在は、元データがない場合の標準的な検証方法である**ブラインド専門家による再デジタイズ**を参照にしています。

1. **ブラインド**：独立した評価者（デジタイズ専門家として作業する別の AI エージェント）は、抽出器の設定・CSV・重ね合わせ図・スコアを一切見ていません。使ったのは論文の図全体だけです。
2. **独立した校正**：軸の対応関係は図の目盛りとグリッド線からパネルごとに独自に当てはめました（当てはめ残差 ≤ 0.36 画素、目盛りとグリッド線の差は 0.03 画素以内）。
3. **固定の標本時刻**：各パネルを 0.25 h、0.50 h … 23.75 h で標本化しました。すべての点を 4 倍以上に拡大した十字線付きの切り出し画像で目視確認しています。青線が他の線や凡例に覆われた位置は *hidden* として空のままにしました。
4. **他の事例と同じ規則**：抽出値が専門家の値から y 軸範囲の 1% 以内なら命中です。専門家には見えているのに抽出器が空にした点は不命中、専門家が hidden とした点は採点から除外します。

| パネル | 専門家に見える点 | 命中（±1%） | 誤差の中央値 | 最大誤差 | ±0.25% 以内 | 専門家が hidden / そこで抽出器が出した値 |
|---|---:|---:|---:|---:|---:|---:|
| f05 · 冬 | 64 | **64** | 0.015 | 0.054 | 95.3% | 31 / 23 |
| f06 · 春 | 74 | **74** | 0.019 | 0.116 | 79.7% | 21 / 16 |
| f07 · 夏 | 75 | **75** | 0.012 | 0.085 | 96.0% | 20 / 12 |
| f08 · 秋 | 71 | **71** | 0.014 | 0.072 | 93.0% | 24 / 15 |

誤差の単位は µmol m⁻² s⁻¹ です。±1% の許容幅は 0.16、1 画素は約 0.028 にあたります。専門家に見える 284 点はすべて一致し、誤差の中央値は約半画素でした。±1% での満点には天井効果も含まれるため、±0.25%（約 1 画素）の列のほうが 2 回のデジタイズの近さをよく表しています。専門家は、破線が青線の一部を覆う 96 か所を hidden と判定しました。抽出器はそのうち 66 か所で値を出しています。これらの値はすべて見えている青いインク上にあり、破線から取ったものは 1 つもありません。ただし部分的な遮蔽で中心がずれている可能性があるため、こうした位置は正誤を問わず採点しません。a02（同じパネルを AI 支援で抽出したもの）は **96.88%** で、64 点のうち 2 点が空、残り 62 点はすべて命中でした。通常の抽出では 64 点すべてが命中しています。

このスコアは**同じラスター図に対する独立した 2 回のデジタイズの一致度**であり、著者データに対する精度ではありません。そのため PDF ベクターパスのスコアとは分けて報告しています。参照値・校正・評価メモは [`benchmarks/flux/expert/`](benchmarks/flux/expert/) と各 `benchmarks/flux/f0x/expert_reference.csv` にあり、`provenance.json` でハッシュ固定しています。同フォルダの評価者スクリプトで、参照値をバイト単位で再現できます。

## v1.0：ぼけ・JPEG・傾いたスキャンに強い抽出

論文の図には、ぼけ、JPEG 圧縮、低解像度、印刷による色ずれ、傾いたスキャンがつきものです。4 つの**オプトイン**設定により、ホールドアウトのストレス評価は **28.3% から 87.1%** に向上しました（90% 以上の事例 72 → 344 / 442）。凍結回帰スコアは 98.20% のままです。

| オプション | 内容 |
|---|---|
| `colour_model: "unmix"` | 画素を「紙色 + α × インク」として分解し、実際のインク色へ補正します。宣言した系列は最尤で画素を取り合い、黒・灰色の軸や文字は有彩色の系列に数えません。 |
| `[x画素, y画素, 値]` アンカー | 元画像を再標本化せずに、回転とせん断に強い座標枠校正を行います |
| `audit_policy: "per_point"` | 散布図の監査で、疑わしい点だけを保留します |
| `vertex_step` | 等間隔の標本化（日単位など）を宣言すると、太い折れ線を描画して標本ごとに 1 値を当てはめます。f02/f03 の Stein は日単位 1% 以内が 52.7%/35.6% から **95.9%/92.9%** に向上しました。隠れた日は欠測のままです。 |

[プロトコル・事例別結果・制約](references/robustness.md) · [設定](references/configuration.md#degradation-robust-options-opt-in) · `make stress`

## AI 着色による抽出（任意）

**凡例と邪魔な要素をマスク → 対象 1 系列を赤に着色 → 原図の画素で照合 → THU で抽出 → グリッド CSV。** [paper-figure-csv-ai スキル](skills/paper-figure-csv-ai/SKILL.md)には、バージョン管理されたプロンプト、入出力画像のハッシュ、確認済みの位置合わせ、オフライン再生が含まれます。AI が担うのは選択範囲の提示だけで、数値はすべて原図上で測ります。

<p align="center"><img src="docs/ai/a02/process.png" alt="実 FLUX：凡例マスク、AI 着色、原図照合、グリッド、CSV 再描画" width="100%"></p>

| 事例 | モデルと対象 | AI 支援 | THU 直接 | 過程とデータ |
|---|---|---:|---:|---|
| a01 · 同色の散布点と近似線 | GPT · 青い点 | **96.77% F1**、15/16 | 96.77% | [過程](docs/ai/a01/process.png) · [CSV](docs/ai/a01/data.csv) |
| a02 · 実際の塩性湿地 NEE（f05） | GPT · 青線を帯・推定線から分離 | **96.88%, 62/64**（ブラインド専門家） | 100%, 64/64 | [過程](docs/ai/a02/process.png) · [グリッド CSV](docs/ai/a02/grid.csv) |
| a03 · 実際の泥炭草地の累積 NEE | Nano Banana Pro · Stein の青線 | **97.51%**、391/401 | 97.51% | [過程](docs/ai/a03/process.png) · [CSV](docs/ai/a03/data.csv) |

プロンプトごとに実際の生成は 1 回だけです（APIYI、2026-10-13）。モデルの順位付けでも、着色で精度が上がることの証明でもありません。実際、これらの事例では上がっていません。スコアは 11 事例の回帰マクロ平均には含めていません。

<details>
<summary><b>プロンプト A/B、グリッド抽出、オフライン再生</b></summary>

<br>

旧プロンプト「対象を赤にして、他はそのまま」では、元からある赤い紛らわしい要素が残ります。新プロンプトは **1 系列のみ、形状は固定、凡例と無関係な曲線・帯・誤差棒は除去、校正用の目印は保持、隠れたデータは描き足さない**と明示します。同一入力での A/B では、原図の対象色に裏付けられない赤画素の割合が **34.81% → 18.87%** に下がりました。これは除去の診断値であり、**精度ではありません**。数値列も 788 から 759 に減っています。[新プロンプト](docs/ai/a02/prompt.txt) · [旧プロンプト](docs/ai/a02/legacy-prompt.txt)

![同一入力・同一モデルでの旧・新プロンプト比較](docs/ai/a02/prompt-ab.png)

曲線グリッドは固定 x 位置で最も近い原図の列を取り、遮蔽をまたいで補間しません。ヒートマップのグリッドは **32 × 21 = 672** セルについて行・列ラベル、カラーバー校正、飽和区間を保持し、原図の色から読み取ります。

![実論文ヒートマップ：原図、校正済みグリッド、セル抽出](docs/ai/grid/process.png)

```bash
python -m pip install -e '.[ai,dev,pdf]'
python scripts/validate_ai.py --require-90        # 保存済みモデル出力の無料オフライン再生
digitizer grid --config benchmarks/flux/f05/config.json --columns 49 --out runs/line-grid
digitizer grid --config benchmarks/cases/p01/config.json --out runs/heatmap-grid
# 新しい図での有料呼び出しは、ai-edit を明示的に実行したときだけ発生します
```

[手法・実際の呼び出し・オフライン再生](references/ai-workflow.md) · [AI の全結果](benchmarks/ai/results.json)

</details>

## AI エージェントから使う

リポジトリのルートがスキルパッケージです（[`SKILL.md`](SKILL.md)）。スキル名は当面 `digitizer` のままです。

```bash
git clone https://github.com/GISWLH/plotback.git ~/.claude/skills/digitizer   # Claude Code
git clone https://github.com/GISWLH/plotback.git ~/.codex/skills/digitizer    # Codex
```

あとは次のように依頼します：

> $digitizer でこの論文図を抽出してください。軸、系列、凡例マスクを確認し、CSV と比較画像を出力。隠れたデータは欠損のままにし、実測量と推定量を区別し、独立した参照がなければ精度を報告しないでください。

## できないこと

| 入力 / 図 | 対応状況 |
|---|---|
| PNG / JPEG / PDF パネル | PDF は先にレンダリングし、校正は必ず確認します |
| 折れ線 / 散布図 | 見えている画素の追跡。完全に重なった・隠れたデータは復元できません。 |
| 棒グラフ / ヒートマップ | THU の経路を継承。棒グラフは全体の矩形除外のみ対応し、ヒートマップの飽和端は区間として残します。 |
| 自動化の程度 | 人またはエージェントによる目視確認が前提。確認なしの完全自動抽出ではありません。 |

`extraction_error` は画素と校正の不確かさの推定値であり、実測した精度ではありません。密に交差する日別系列には今も大きな誤差があり、隠さずに[困難事例](#実際の論文失敗も公開)として公開しています。

## 貢献

最も価値のある貢献は、**独立した参照値付き**の実際の論文図です。特に密な交差曲線と同色の系列を歓迎します。[図を投稿](https://github.com/GISWLH/plotback/issues/new?template=figure.yml) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)

## 引用・出典・ライセンス

```bibtex
@software{plotback_2026,
  author  = {GISWLH},
  title   = {Plotback: legend-aware scientific figure digitization},
  version = {1.0.0},
  year    = {2026},
  url     = {https://github.com/GISWLH/plotback}
}
```

ソフトウェアは MIT ライセンスで、中核のデジタイズエンジンは THU Digitizer に由来します。図のライセンスは別扱いです。Mayen et al. (2024) は CC BY 4.0、Veenendaal et al. (2007) の図とそれを改変した証拠は **CC BY-NC-SA 2.5** で、MIT は適用されません。ソフトウェアと、実際に使った論文の両方を引用してください。[図の出典](benchmarks/SOURCES.md) · [THU の帰属表示](THIRD_PARTY_NOTICES.md) · [CITATION.cff](CITATION.cff) · [ブランド素材](design/README.md)

<div align="center">

<a href="https://star-history.com/#GISWLH/plotback&Date"><img src="https://api.star-history.com/svg?repos=GISWLH/plotback&type=Date" alt="Star history" width="560"></a>

<sub>Plotback で点を拾う午後が一つ浮いたら、⭐ が他の研究者の目に留まる助けになります。</sub>

</div>
