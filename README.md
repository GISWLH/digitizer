<div align="center">

<img src="assets/brand/banner.svg" alt="Plotback — Figures in. Evidence out." width="100%">

### 把论文图里的曲线读回成数据，看不见的部分如实留空。

[![CI](https://github.com/GISWLH/plotback/actions/workflows/test.yml/badge.svg)](https://github.com/GISWLH/plotback/actions)
[![Release](https://img.shields.io/github/v/release/GISWLH/plotback?color=0089de&label=release)](https://github.com/GISWLH/plotback/releases)
![Python](https://img.shields.io/badge/python-3.11%2B-142723)
![License](https://img.shields.io/badge/software-MIT-d9f99d)
[![Agent skill](https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex-f54a8b)](SKILL.md)
[![Gallery](https://img.shields.io/badge/live-evidence%20gallery-0089de)](https://giswlh.github.io/plotback/)

**简体中文** · [English](README.en.md) · [日本語](README.ja.md)

[交互画廊](https://giswlh.github.io/plotback/) · [快速开始](#快速开始) · [工作原理](#工作原理) · [全部分数](#全部分数包括失败案例) · [Agent 技能](#在-ai-agent-中使用) · [边界](#能力边界)

</div>

<p align="center"><img src="assets/readme/hero.gif" alt="真实论文图：遮住图例，扫描线追踪实测 NEE 曲线，CSV 逐行生成，被遮挡的时刻显示为空行" width="100%"></p>

<p align="center"><sub>真实运行：Mayen et al. (2024) Fig. 5a（CC BY 4.0）。动画中每个蓝色采样点和每行 CSV 都来自已发布的 <a href="docs/cases/f05/data.csv">data.csv</a>。</sub></p>

大量已发表的实测数据只以论文图中的曲线形式存在。手工逐点点击太慢；自动描线工具又会悄悄补齐图例和交叉线背后的空白。**Plotback** 只提取看得见的像素，记录每一处缺口，每份 CSV 都附带可供复核的完整证据。既可作为命令行工具使用，也可作为 AI Agent 技能调用；底层基于 [THU Digitizer](https://github.com/Rimagination/thu-digitizer)。

<table>
<tr>
<td width="33%" valign="top">

**🎯 精细图例遮罩**<br>
矩形、多边形和按系列生效的排除区域，同时约束主提取与残余点检查，图例色块永远不会被当成数据。

</td>
<td width="33%" valign="top">

**🕳️ 看不见就留空**<br>
不插值、不生成式补图、不借用参考值。被其他曲线挡住的区段输出为空行，而不是猜测值。

</td>
<td width="33%" valign="top">

**🧾 完整证据包**<br>
CSV、原图、遮罩、覆盖图、CSV 重绘、并排对比、误差估计和 SHA-256 来源记录，每个数值都能追溯到像素。

</td>
</tr>
<tr>
<td valign="top">

**🌫️ 抗模糊与扫描退化** <sup>v1.0</sup><br>
纸色 + 墨色解混、抗旋转坐标框、逐日顶点拟合。留出压力测试：28.3% → 87.1%。

</td>
<td valign="top">

**🤖 原生 Agent 技能**<br>
仓库根目录就是技能包。让 Claude Code 或 Codex “数字化这张图”，即可拿到经过复核的 CSV 和证据。

</td>
<td valign="top">

**🎨 AI 填色，全程可审计**<br>
可用 GPT image / Nano Banana 分离单一系列；最终测量始终来自原图像素，不来自生成图。

</td>
</tr>
</table>

## 快速开始

> Plotback 在 2026 年 11 月之前名为 *digitizer*。命令行、Python 包（`digitizer_core`）和 Agent 技能名暂时仍为 `digitizer`。

```bash
git clone https://github.com/GISWLH/plotback.git && cd plotback
python3 -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
python -m pip install -e '.[dev,pdf]'

digitizer extract --config benchmarks/flux/f05/config.json --out runs/demo
# runs/demo/ → data.csv、overlay.png、comparison.png、legend-overlay.png、report.json
```

示例使用仓库自带的真实论文图，无需 API Key。处理自己的图：

```bash
digitizer render-pdf paper.pdf --page 4 --dpi 200 --out page4.png       # 仅 PDF 需要
digitizer inspect page4.png --plot-bounds 80,30,950,650 --out figure.json
# 复核 figure.json：坐标锚点、目标系列、图例排除区域 → "reviewed": true
digitizer extract --config figure.json --out runs/my-figure
```

`inspect` 只给出候选（可选本地 OCR：`pip install '.[ocr]'` 后使用 `inspect --ocr`）。坐标轴、系列和遮罩须由人或 Agent 确认后才会提取，这一复核步骤是有意设计的。参见[配置说明](references/configuration.md)。

## 工作原理

```mermaid
flowchart LR
    A["figure.png<br/>或 PDF 页面"] --> B["inspect<br/>坐标轴与图例候选"]
    B --> C{"复核<br/>锚点 · 系列 · 遮罩"}
    C --> D["extract<br/>只取可见墨迹"]
    D --> E[("data.csv<br/>缺口保持为空")]
    D --> F["覆盖图 · 重绘<br/>并排对比"]
    D --> G["report.json<br/>SHA-256 · 误差"]
```

每次运行都会生成这套证据。下图左侧是论文原图；右侧把 `data.csv` 叠画在淡化的原图之上，配准偏差一眼可见。粉色竖带是被留空的区段，空心圆是盲测专家的独立取点（见[栅格面板如何评分](#栅格面板如何评分)）。

<p align="center"><img src="docs/cases/f05/comparison.png" alt="f05 证据卡：论文原图与叠画在淡化原图上的 CSV 重绘，含图例遮罩、留空区段和专家取点" width="100%"></p>

## 全部分数，包括失败案例

<p align="center"><img src="assets/readme/scoreboard.png" alt="按参考类型分组的全部已发布分数条形图，含 90% 阈值线" width="100%"></p>

| 检验对象 | 分数 | 参考 |
|---|---:|---|
| 11 个冻结回归任务（8 个合成、3 个书稿） | **98.20%** 宏平均，11/11 ≥ 90% | 冻结的生成值 |
| Nature Medicine 热图，578 个数值单元 + 94 个饱和区间 | **98.79%** 舍入感知（原始 84.60%） | 作者补充数据表 |
| 真实 FLUX 累积 NEE 双曲线（f04） | **95.39%** | 独立 PDF 矢量路径 |
| 4 个仅有位图的盐沼面板（f05–f08） | **100%**，284/284（更严格的 ±0.25% 下为 80–96%） | 盲测专家重新数字化 · *新增* |
| 密集日序列 FLUX 面板（f01–f03），默认配置 | 52–64% · 困难案例 | 独立 PDF 矢量路径 |
| f02 / f03 开启 `vertex_step`（Stein，逐日） | **95.9% / 92.9%** | 独立 PDF 矢量路径 |
| 压力测试：17 类图形 × 13 种退化，留出种子 | 28.3% → **87.1%**（v1.0 选项） | 合成真值 |

折线以 y 轴量程 1% 内的采样点比例计分，漏点计入分母；散点使用一对一 F1。以上均为开发基准，不构成对任意论文图的保证。[测试协议](references/benchmark.md) · [FLUX 协议](references/flux-validation.md) · [鲁棒性研究](references/robustness.md) · [机器可读结果](benchmarks/results.json)

## 真实论文，也公开失败

FLUX 集包含 **2 篇论文的 8 个面板、12 条曲线**，失败案例同样公开。这些是数字化示范，不计为新站点；NEE、呼吸和光合分解量的语义分别记录。

<p align="center"><img src="docs/cases/f04/comparison.png" alt="f04 证据卡：两条累积 NEE 曲线由 CSV 重绘，对照 PDF 矢量路径得分 95.39%" width="100%"></p>

| 案例 | 参考 | 分数 | 数据 |
|---|---|---:|---|
| f01 · 泥炭草地 · 日 NEE | PDF 矢量路径 | 52.24% · 困难案例 | [CSV](docs/cases/f01/data.csv) · [证据卡](docs/cases/f01/comparison.png) |
| f02 · 泥炭草地 · 生态系统呼吸 | PDF 矢量路径 | 63.84% · 困难案例 | [CSV](docs/cases/f02/data.csv) · [证据卡](docs/cases/f02/comparison.png) |
| f03 · 泥炭草地 · 总生态系统光合 | PDF 矢量路径 | 53.87% · 困难案例 | [CSV](docs/cases/f03/data.csv) · [证据卡](docs/cases/f03/comparison.png) |
| f04 · 泥炭草地 · 累积碳交换 | PDF 矢量路径 | **95.39%** | [CSV](docs/cases/f04/data.csv) · [证据卡](docs/cases/f04/comparison.png) |
| f05 · 盐沼实测 NEE · 冬季 | 盲测专家 | **100% · 64/64** | [CSV](docs/cases/f05/data.csv) · [证据卡](docs/cases/f05/comparison.png) · [参考](benchmarks/flux/f05/expert_reference.csv) |
| f06 · 盐沼实测 NEE · 春季 | 盲测专家 | **100% · 74/74** | [CSV](docs/cases/f06/data.csv) · [证据卡](docs/cases/f06/comparison.png) · [参考](benchmarks/flux/f06/expert_reference.csv) |
| f07 · 盐沼实测 NEE · 夏季 | 盲测专家 | **100% · 75/75** | [CSV](docs/cases/f07/data.csv) · [证据卡](docs/cases/f07/comparison.png) · [参考](benchmarks/flux/f07/expert_reference.csv) |
| f08 · 盐沼实测 NEE · 秋季 | 盲测专家 | **100% · 71/71** | [CSV](docs/cases/f08/data.csv) · [证据卡](docs/cases/f08/comparison.png) · [参考](benchmarks/flux/f08/expert_reference.csv) |

泥炭草地日序列含缺测填补，Reco/GEP 为分解估算量，均不标为独立直接实测。

### 栅格面板如何评分

Mayen et al. (2024) 的 Fig. 5 只有位图，作者数据需另行索取，因此 f05–f08 和 a02 此前**未评分**。现在改用**盲测专家重新数字化**作为参考，这是缺少原始数据时的标准做法：

1. **盲测**：独立评审者（以数字化专家身份工作的另一个 AI Agent）从未接触提取器的配置、CSV、覆盖图或分数，只使用论文完整原图。
2. **独立标定**：坐标映射由图中刻度线与网格线自行拟合，每个面板单独标定（拟合残差 ≤ 0.36 像素，刻度线与网格线相差不超过 0.03 像素）。
3. **固定采样时刻**：每个面板在 0.25 h、0.50 h … 23.75 h 取点。每个取点都在 ≥ 4 倍放大的十字准星裁剪图上目视核验；蓝线被其他曲线或图例覆盖的位置标为 *hidden* 并留空。
4. **与其他案例同一规则**：提取值与专家值之差在 y 轴量程 1% 以内计为命中；专家可见而提取器留空的位置计为未命中；专家标记为 hidden 的位置不计分。

| 面板 | 专家可见 | 命中（±1%） | 误差中位数 | 最大误差 | ±0.25% 以内 | 专家判定遮挡 / 提取器在此输出值 |
|---|---:|---:|---:|---:|---:|---:|
| f05 · 冬季 | 64 | **64** | 0.015 | 0.054 | 95.3% | 31 / 23 |
| f06 · 春季 | 74 | **74** | 0.019 | 0.116 | 79.7% | 21 / 16 |
| f07 · 夏季 | 75 | **75** | 0.012 | 0.085 | 96.0% | 20 / 12 |
| f08 · 秋季 | 71 | **71** | 0.014 | 0.072 | 93.0% | 24 / 15 |

误差单位为 µmol m⁻² s⁻¹；±1% 容差为 0.16，1 像素约 0.028。专家可见的 284 个采样全部一致，误差中位数约半个像素。±1% 规则下的满分有一部分是天花板效应，因此 ±0.25%（约 1 像素）一列更能体现两次数字化的接近程度。专家把 96 个虚线部分覆盖蓝线的位置判为遮挡，提取器在其中 66 处仍给出了数值。这些数值都落在可见的蓝色墨迹上，没有一处取自虚线，但部分遮挡可能使中心偏移，因此这些位置无论对错都不计分。a02（同一面板的 AI 辅助路线）得分 **96.88%**：64 个采样中有 2 个留空，其余 62 个全部命中；直接提取 64 个全部命中。

该分数衡量的是**同一位图两次独立数字化之间的一致性**，不是相对作者原始数据的准确率，因此与 PDF 矢量路径分数分开报告。参考值、标定和评审笔记见 [`benchmarks/flux/expert/`](benchmarks/flux/expert/) 与各 `benchmarks/flux/f0x/expert_reference.csv`，并在 `provenance.json` 中以哈希固定；该目录中评审者的脚本可逐字节复现这些参考值。

## v1.0：抗模糊、压缩与歪斜扫描

论文图件常被模糊、JPEG 压缩、低分辨率渲染、印刷偏色或扫描旋转。四个**可选开启**的选项把留出压力测试分数从 **28.3% 提高到 87.1%**（≥ 90% 的用例 72 → 344 / 442），冻结回归分数保持 98.20% 不变。

| 选项 | 作用 |
|---|---|
| `colour_model: "unmix"` | 按“纸色 + α × 墨色”解混，自动校正到实际墨色；声明的系列按最大似然竞争像素；黑/灰轴线与文字永不计入彩色系列 |
| `[x像素, y像素, 数值]` 锚点 | 容忍旋转与剪切的坐标框标定，不重采样原图 |
| `audit_policy: "per_point"` | 散点审计只扣留可疑点本身 |
| `vertex_step` | 声明等间隔采样（如逐日）后，按“粗线渲染”为每个采样拟合一个值。f02/f03 Stein 逐日 1% 以内由 52.7%/35.6% 提高到 **95.9%/92.9%**；被遮挡的日期保持缺失 |

[协议、逐项结果与局限](references/robustness.md) · [配置说明](references/configuration.md#degradation-robust-options-opt-in) · `make stress`

## AI 填色提取（可选）

**清理图例与干扰 → 单一目标填红 → 原图像素复核 → THU 提取 → 网格 CSV。** [paper-figure-csv-ai 技能](skills/paper-figure-csv-ai/SKILL.md) 包含版本化 prompt、原图与返回图双哈希、坐标复核和离线回放。AI 只提供选区，所有数值都在原图上测量。

<p align="center"><img src="docs/ai/a02/process.png" alt="真实 FLUX：图例遮罩、AI 填色、原图复核、网格与 CSV 重绘" width="100%"></p>

| 案例 | 模型与目标 | AI 辅助 | 直接 THU | 过程与数据 |
|---|---|---:|---:|---|
| a01 · 同色散点与拟合线 | GPT · 蓝色圆点 | **96.77% F1**，15/16 | 96.77% | [过程](docs/ai/a01/process.png) · [CSV](docs/ai/a01/data.csv) |
| a02 · 真实盐沼 NEE（f05） | GPT · 蓝线与色带、估算线分离 | **96.88%, 62/64**（盲测专家） | 100%, 64/64 | [过程](docs/ai/a02/process.png) · [网格 CSV](docs/ai/a02/grid.csv) |
| a03 · 真实泥炭草地累积 NEE | Nano Banana Pro · Stein 蓝线 | **97.51%**，391/401 | 97.51% | [过程](docs/ai/a03/process.png) · [CSV](docs/ai/a03/data.csv) |

每个 prompt 仅一次真实生成（APIYI，2026-10-13），不构成模型排名，也不证明填色能提高准确率——在这些案例中并没有提高。这些分数不计入 11 例回归宏平均。

<details>
<summary><b>Prompt A/B、网格化提取与离线回放</b></summary>

<br>

旧写法“把目标改成红色，其余保持不变”会留下原有红色干扰。新 prompt 明确约束：**一个系列、原位几何、清除图例和无关曲线/色带/误差棒、保留校准标记、禁止补画缺失**。在相同输入的 A/B 中，原图目标色不支持的红色像素比例从 **34.81% → 18.87%**；这是清理诊断，**不是准确率**，有效列也从 788 降为 759。[新 prompt](docs/ai/a02/prompt.txt) · [旧 prompt](docs/ai/a02/legacy-prompt.txt)

![相同输入和模型的旧、新 prompt 对照](docs/ai/a02/prompt-ab.png)

曲线网格在固定 x 位置取最近原图列，绝不跨越遮挡插值。热图网格按 **32 × 21 = 672** 个单元保留行列标签、色标和饱和区间，直接读取原色。

![真实论文热图：原图、网格与逐单元提取](docs/ai/grid/process.png)

```bash
python -m pip install -e '.[ai,dev,pdf]'
python scripts/validate_ai.py --require-90        # 免费离线回放已保存的模型返回图
digitizer grid --config benchmarks/flux/f05/config.json --columns 49 --out runs/line-grid
digitizer grid --config benchmarks/cases/p01/config.json --out runs/heatmap-grid
# 新图的付费调用只在显式运行 ai-edit 时发生
```

[方法、真实调用与离线回放](references/ai-workflow.md) · [全部 AI 结果](benchmarks/ai/results.json)

</details>

## 在 AI Agent 中使用

仓库根目录就是技能包（[`SKILL.md`](SKILL.md)），技能名暂时仍为 `digitizer`。

```bash
git clone https://github.com/GISWLH/plotback.git ~/.claude/skills/digitizer   # Claude Code
git clone https://github.com/GISWLH/plotback.git ~/.codex/skills/digitizer    # Codex
```

然后这样提问：

> 用 $digitizer 提取这张论文图。核验坐标轴、系列与图例遮罩，导出 CSV 和对比图。被遮挡的数据留空，区分实测量和估算量；没有独立参考就不报告准确率。

## 能力边界

| 输入 / 图形 | 支持情况 |
|---|---|
| PNG / JPEG / PDF 面板 | PDF 先渲染；校准始终需要复核 |
| 折线 / 散点 | 可见像素追踪；完全重合或被遮挡的数据无法恢复 |
| 柱图 / 热图 | 沿用 THU 路线；柱图仅支持全局矩形排除，热图饱和端点保留为区间 |
| 自动化程度 | 人工或 Agent 视觉复核；不是零复核的全自动提取 |

`extraction_error` 是像素与校准不确定度估计，不是实测准确率。密集交叉的日序列误差仍然明显，作为[困难案例](#真实论文也公开失败)公开而非隐藏。

## 参与项目

最有价值的贡献是**附带独立参考值**的真实论文图，尤其是密集交叉曲线和同色系列。[提交论文图](https://github.com/GISWLH/plotback/issues/new?template=figure.yml) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)

## 引用、来源与许可

```bibtex
@software{plotback_2026,
  author  = {GISWLH},
  title   = {Plotback: legend-aware scientific figure digitization},
  version = {1.0.0},
  year    = {2026},
  url     = {https://github.com/GISWLH/plotback}
}
```

软件采用 MIT 许可，核心数字化引擎来自 THU Digitizer。图件许可独立：Mayen et al. (2024) 为 CC BY 4.0；Veenendaal et al. (2007) 图件及改编证据为 **CC BY-NC-SA 2.5**，不适用 MIT。请同时引用本软件及实际使用的论文。[图件来源](benchmarks/SOURCES.md) · [THU 致谢](THIRD_PARTY_NOTICES.md) · [CITATION.cff](CITATION.cff) · [视觉资产](design/README.md)

<div align="center">

<a href="https://star-history.com/#GISWLH/plotback&Date"><img src="https://api.star-history.com/svg?repos=GISWLH/plotback&type=Date" alt="Star history" width="560"></a>

<sub>如果 Plotback 帮你省下了一下午逐点点击的时间，点个 ⭐ 能帮助更多研究者找到它。</sub>

</div>
