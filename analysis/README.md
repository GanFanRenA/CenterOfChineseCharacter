# 中文字形重心：字体选择与可行性验证

## 结论

基准字体已固定为 **思源黑体 Regular / Noto Sans SC Regular（wght=400）**。
两者是同一套设计（Adobe Source Han Sans，Google 发行名 Noto Sans SC），SIL OFL 1.1 授权，
可自由分发与复现。正式文件、哈希和完整流程见根目录
[WORKFLOW.md](../WORKFLOW.md) 与 [font-manifest.json](../assets/fonts/font-manifest.json)。
官方文件为 `assets/fonts/NotoSansSC-VF.ttf`（Version 2.004-H2，
SHA-256 `a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da`）。

> 注意：这个可变字体的默认字重是 **Thin（wght=100）**，计算前必须显式设置为 400。
> 本目录的原型最早使用本机 Windows 中的 Noto 文件；官方固定文件在 wght=400 下对 9 个抽样字
> 的复现结果完全一致。

若研究目标必须贴合中国大陆用户的默认界面观感，可另加 **微软雅黑 Regular** 做对照，
但它受微软授权限制、Windows 各版本文件不同，不适合作为唯一基准。
宋体因衬线和细横画，面积重心对栅格化/字体版本更敏感，不建议作为首选。

## 物理模型与坐标

字形看作均匀密度的二维薄板，墨迹覆盖率 alpha 就是质量：

```
x_c = Σ m_ij * (j + 0.5) / Σ m_ij
y_c = Σ m_ij * (i + 0.5) / Σ m_ij
m_ij = coverage_ij ∈ [0, 1]      # 抗锯齿灰度 / 255，线性覆盖率
```

像素中心取 `+0.5`。坐标约定：

- x：相对“字身/advance 盒”的水平中线（advance/2），右为正。
- y：相对基线，上为正。Noto Sans SC 的 OS/2 typo 上升/下伸为 880 / -120（unitsPerEm=1000），
  因此字身框竖直中心在基线上方 380 单位 = **38% em**。
- 图 `centroid_examples.png` 和正文中的偏移按字身框中心报告（y 减去 38% em）。
- CSV 中的 `*_y` 是**相对基线**的值；减去 38 即得 Noto 字身框中心偏移。

公式与物理上的质心完全一致，只需令 `dm = ρ * dA` 且把 ρ 归一化。

## 精度要点：必须关闭 hinting

推荐用 FreeType 的灰度渲染并关闭 grid-fitting：

```
FT_LOAD_RENDER | FT_LOAD_NO_HINTING | FT_LOAD_NO_BITMAP | FT_LOAD_NO_AUTOHINT
```

实测（Noto Sans SC Regular，64 → 2048 ppem）关闭 hinting 后，256 ppem 的结果已稳定到
约 0.01% em；打开 hinting（Pillow 默认行为）会在 256–512 ppem 引入最高约 0.1% em 的
随字号漂移（例如“一”的 x 偏移：hinted 0.292% em vs unhinted 0.192% em）。

另：直接对各轮廓套用鞋带公式（Green 定理）在这套可变字体上会因**轮廓重叠**而重复计面积，
误差可达约 2% em。因此栅格化+覆盖率（遵循 nonzero winding 的填充规则）是本项目更稳妥的路线；
若走解析路线，必须先把轮廓做并集/去重叠。

## 实测结果（GB2312 一级 3755 字，256 ppem，关闭 hinting）

- 3755 字 × 2 字体，单线程 27.0 s ≈ 3.6 ms/字形。只保存重心结果时数据量很小。
- Noto Regular：x 均值 +0.230% em，σ=2.05，范围 [-14.71, +14.00]；
  y（相对基线）均值 38.087% em（≈ 字身框中心 38%），σ=2.25，范围 [25.83, 52.28]。
- 跨字体（Noto vs 微软雅黑）相关：x 0.898，y 0.918；绝对坐标因字体/基线设计而不同，
  所以基准字体必须固定。
- 重心与墨迹包围盒中心不是一回事：“卜”的包围盒中心明显偏右，但重心几乎在字身中线上。

示例（相对字身框中心，% em，x 右为正、y 上为正）：

| 字 | x | y |
|---|---|---|
| 中 | -0.05 | +4.21 |
| 心 | -1.35 | -10.06 |
| 下 | +3.31 | +12.05 |
| 书 | +6.98 | +3.43 |
| 厂 | -14.71 | +14.28 |
| 飞 | +14.00 | +6.86 |

## 文件

- `unhinted_convergence.py`：关闭 hinting 的精度收敛验证（含 hinted/unhinted 对比）。
- `corpus_unhinted.py`：GB2312 一级 3755 字重心统计，输出 `gb2312_unhinted_centroids.csv`。
- `make_examples_figure.py`：生成标注字身框、字身框中心和重心的示例图。
- `centroid_demo.py`：最早的 Pillow 快速原型（默认开启 hinting，仅作演示，正式结果不要用它）。
- `analysis/_libs/`：本地安装的 `freetype-py`、`fonttools`；脚本会把该目录加入 `sys.path`。
- `output_corpus.txt`：语料统计的运行日志。

运行环境：Python 3.11，numpy、Pillow、freetype-py（fonttools 用于核对字体度量）。
本目录是可行性原型，脚本中的字体路径仍为原型时的本机路径；正式实现必须以
`assets/fonts/NotoSansSC-VF.ttf` 和 `WORKFLOW.md` 为准。
