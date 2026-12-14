# 固定工作流程 v1

本文件是项目的执行契约：字体、算法、坐标系、输出格式都以这里为准。
实现位于 `char_centroid/` 包，入口为 `python -m char_centroid`。
标为“锁定”的内容不能通过命令行临时改动；需要改时必须建立新基准并重新跑验收。

## 0. 锁定项

| 项目 | 固定值 |
|---|---|
| 基准字体 | Noto Sans SC Regular（思源黑体同设计，Google 发行名） |
| 字体文件 | `assets/fonts/noto-sans-sc-400/NotoSansSC-VF.ttf` |
| 字体 SHA-256 | `a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da` |
| 版本 | 2.004-H2 |
| 字重 | `wght=400`（文件是可变字体，默认实例是 Thin，必须显式设为 400） |
| 渲染 | FreeType 灰度位图，256 ppem，关闭 hinting / autohint / bitmap |
| 像素质量 | 线性覆盖率 `coverage / 255`，不做 gamma 修正、不缩放 |
| 模型 | 均匀密度二维薄板；像素覆盖率即质量 |
| 默认字集 | 字体 cmap 中所有 CJK UNIFIED IDEOGRAPH + U+3007，共 27,777 字 |
| x 参考 | advance 盒水平中心（advance/2） |
| y 参考 | 基线；另输出相对字身框中心的偏移（Noto：基线上方 38% em） |
| 主输出 | `output/<字体id>/centroids.csv` |
| 异常输出 | `output/<字体id>/exceptions.csv` |
| 算法版本 | `centroid-v1` |

## 1. 怎么找字体（只做一次，之后永远用仓库里的文件）

官方来源只有一个：

- 仓库：<https://github.com/google/fonts/tree/main/ofl/notosanssc>
- 字体：`NotoSansSC[wght].ttf`
- 许可证：`OFL.txt`
- 直链：<https://raw.githubusercontent.com/google/fonts/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf>

每个字体占用 `assets/fonts/<字体id>/` 一个子目录，内含三样东西：

```
assets/fonts/
  noto-sans-sc-400/
    NotoSansSC-VF.ttf        # 字体（原文件名记录在 manifest.source.path）
    OFL.txt                  # 许可证
    font-manifest.json       # 来源、版本、哈希、字重、度量等
```

步骤：

1. 从官方仓库下载字体和许可证；不要从 Windows 字体目录、系统字体列表或第三方镜像取文件。
2. 校验 SHA-256，必须等于
   `a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da`；
   同时确认版本为 `2.004-H2`、大小 17,772,300 字节。
3. 放入对应 `<字体id>` 子目录，并写好 `font-manifest.json`（`file` 字段相对该子目录）。
4. 计算时**禁止联网、禁止扫描系统字体、禁止自动升级字体**。程序只认 manifest 里这个文件和哈希。
5. 若官方仓库以后给出不同哈希：停止，不要覆盖；这属于新基准，需要人工确认并重新生成 golden。

字体关键事实（已写入 manifest）：

- 可变轴 `wght` 范围 100–900，**默认 100（Thin）**；本项目固定 400。
- unitsPerEm = 1000；OS/2 typo ascender/descender = 880 / -120。
- 字身框竖直中心在基线上方 380 单位，即 38% em。
- 字体共 31,036 个 glyph、30,890 个 cmap 码点；其中 CJK 统一表意文字 27,776 个、CJK 兼容表意文字 124 个（默认排除）。
- 默认字集数：27,776 + U+3007「〇」= 27,777。

## 2. 字表

- **默认（生产）字集**：从固定字体的 cmap 动态生成，取所有 Unicode 名称为 `CJK UNIFIED IDEOGRAPH-*` 的码点，再加 U+3007。
  不手工维护字表，不依赖外部字符清单；结果即“该字体里的每一个统一汉字”。
- **自定义子集**：可选 `--charset <文件>` 覆盖默认字集。文件为 UTF-8，每行恰好一个 Unicode 字符；空行忽略；不允许多字符行、不接受注释。重复字符保留首次出现顺序去重。
- 兼容表意文字（CJK Compatibility Ideographs）、部首、标点、假名等不进入默认字集。
- 每个码点输出一行，即使两个码点映射到同一个 glyph；行内保留 `glyph_id` 供追溯和去重统计。

## 3. 程序做什么

入口固定为：

```text
python -m char_centroid list-fonts
python -m char_centroid compute [--font <id> | --all] [--charset <file>] [--out <dir>]
python -m char_centroid validate [--font <id> | --all] [--out <dir>]
```

- `list-fonts`：列出 `assets/fonts/` 下所有已配置字体。
- `compute`：计算一个或全部字体的重心，结果写到 `--out/<字体id>/`。
  不指定 `--font`/`--all` 且只有一个字体时，默认就用那一个。
- `validate`：对一个或全部字体做验收检查，结果写到 `--out/<字体id>/validation.json`。

`compute` 的执行步骤：

1. 预检：读取 manifest，校验字体文件 SHA-256、版本、字重、fvar 的 wght 轴；
   任何一项不符立即失败退出，不产生结果。
2. 读取字集：默认按第 2 节从 cmap 生成；或读取 `--charset`。
3. 用 FreeType 打开字体，设置 `wght=400`、`256 ppem`。
4. 对每个字：
   - 通过 cmap 取得 glyph，缺失的写入异常表并继续；
   - 用 `FT_LOAD_RENDER | FT_LOAD_NO_HINTING | FT_LOAD_NO_BITMAP | FT_LOAD_NO_AUTOHINT` 渲染灰度位图；
   - 位图为空/全零（例如空白字符）写入异常表并继续；
   - 取 8 位灰度 `m = coverage / 255`，按 `(j+0.5, i+0.5)` 像素中心计算：
     - `x_c = Σ m·x / Σ m`，`y_c = Σ m·y / Σ m`（y 向上，基线为 0）；
   - 换算并输出下文所列坐标。
5. 结果和日志先写临时文件，全部成功后原子替换正式文件。
6. 程序**不做**字体选择、字体下载、字表选择以外的业务判断；不读系统字体，不联网，不自动修正数据。

`validate`：

- 重新校验字体哈希和关键度量；
- 用固定 golden 字集对比结果；
- 用 12 个抽样字在 256 / 512 ppem 检查收敛性（见第 5 节）；
- 验证主结果的行数、唯一性、数值范围；
- 写出 `validation.json`，失败返回非零退出码。

失败策略：

- 字体哈希/版本不符 → 退出码 2，不写任何结果文件。
- 单个字符缺字形或为空 → 不算致命错误，写入 `exceptions.csv`，继续。
- 最终没有任何有效行 → 退出码 1。
- `validate` 失败 → 退出码 3。

## 4. 坐标、字段与产出

所有坐标单位均为 **% em**，保留 4 位小数；y 向上为正。
`ink_area_em2` 单位为 em²，保留 4 位小数。

- `x_center_pct = 100 × (x_c − advance/2) / 256`
- `y_baseline_pct = 100 × y_c / 256`
- `y_center_pct = y_baseline_pct − 38.0`（Noto 字身框中心在基线上方 38% em）

文字解释：

- `x_center_pct`：墨迹重心相对 advance 盒水平中线的偏移，右为正；
- `y_baseline_pct`：相对基线的偏移，上为正；
- `y_center_pct`：相对字身框竖直中心的偏移，上为正（主指标）；
- `ink_area_em2`：墨迹总面积（即总质量归一化后的面积）。

输出目录按字体分类：

```
output/
  index.json                     # 已计算字体的索引（id -> 元信息）
  noto-sans-sc-400/
    centroids.csv                # 主数据，仅含成功行
    exceptions.csv               # 异常
    summary.json                 # 统计
    run.json                     # 溯源
    validation.json              # 验收结果
```

`output/<字体id>/centroids.csv`（主数据，UTF-8 with BOM）：

| 列 | 含义 |
|---|---|
| `char` | 字符本身 |
| `codepoint` | `U+XXXX` 形式 |
| `glyph_id` | 该字体中的 glyph 索引 |
| `advance_em` | advance / em（CJK 通常为 1.0） |
| `x_center_pct` | 相对 advance 盒中心，% em |
| `y_baseline_pct` | 相对基线，% em |
| `y_center_pct` | 相对字身框中心，% em |
| `ink_area_em2` | 墨迹面积，em² |

`output/<字体id>/exceptions.csv`（UTF-8 with BOM；没有异常时也生成，仅含表头）：

| 列 | 含义 |
|---|---|
| `char` | 字符 |
| `codepoint` | `U+XXXX` |
| `glyph_id` | 可取得则为索引，否则为空 |
| `reason` | `no_glyph` / `empty_bitmap` / `invalid_input` |

`output/<字体id>/summary.json`：

- `font_id`、`total_input`、`ok`、`exceptions`；
- 主指标 `x_center_pct`、`y_center_pct`、`y_baseline_pct`、`ink_area_em2` 的 `n`、`mean`、`std`、`min`、`max`；
- 按 `|x_center_pct|`、`|y_center_pct|` 排序的前 10 个字符及数值。

`output/<字体id>/run.json`（溯源，不参与主数据比较）：

- `algorithm_version`: `centroid-v1`；
- 时间戳；
- 字体 id、文件名、SHA-256、版本、wght、variable；
- 渲染引擎及版本、ppem=256、hinting=false、autohint=false、grayscale；
- 字集来源（`font-cmap` 或文件路径）、期望数、成功数、异常数；
- Python / numpy 版本；
- 参考系说明与字身框中心值。

`output/<字体id>/validation.json`：

- `status`: `pass` / `fail`；
- 各项检查名、期望值、实际值、最大值/偏差、是否通过。

主数据文件 `centroids.csv` 不写时间戳，同一环境、同一字体、同一字集重复运行时应字节一致。
CSV 按字集顺序输出；默认字集按码点升序。

## 5. 验收标准与 golden 值

以下数值来自已固定字体文件在 `wght=400`、256 ppem、关闭 hinting 下的结果，作为验收 golden（单位 % em）：

| 字 | x_center_pct | y_baseline_pct | y_center_pct |
|---|---:|---:|---:|
| 中 | -0.053 | 42.212 | 4.212 |
| 永 | -1.951 | 34.798 | -3.202 |
| 卜 | -0.136 | 38.325 | 0.325 |
| 下 | 3.313 | 50.046 | 12.046 |
| 心 | -1.352 | 27.937 | -10.063 |
| 一 | 0.192 | 39.014 | 1.014 |
| 书 | 6.983 | 41.434 | 3.434 |
| 厂 | -14.710 | 52.276 | 14.276 |
| 飞 | 14.003 | 44.864 | 6.864 |

验收门槛：

1. 字体 SHA-256 与 manifest 完全一致。
2. 上表 golden 与程序结果最大偏差 ≤ 0.01% em。
3. 12 个抽样字（中、永、卜、下、心、一、人、刀、力、木、书、山）在 256 / 512 ppem 下，
   256 与 512 的最大坐标差 ≤ 0.02% em；256 ppem 为生产分辨率。
4. 默认字集应得到 27,777 行成功结果；若异常数 > 0，必须在 `exceptions.csv` 中逐条可见。
5. 主结果每行 codepoint 不重复；CSV 行数 = 成功数；数值落在合理范围。
6. 默认全量单线程在本机（Python 3.12、numpy、freetype-py 2.13.2）参考耗时约 100 秒，
   不作为硬性通过条件。

## 6. 基准变更规则

- 字体文件/哈希、版本、字重、ppem、hinting 开关、覆盖率定义、坐标系、字集定义，任一项改变：
  属于**新基准**。必须更新 manifest、生成新 golden、重跑 `validate` 和全量结果；
  不能和旧结果混在一起解读。
- 算法行为改变时，`algorithm_version` 递增（`centroid-v2` …）。
- 旧基准的输出用不同 `--out` 目录保留，不覆盖。
- `validate` 未通过的结果不得作为正式产出。

## 7. 实现状态

- 已实现：`char_centroid` 包（`compute` / `validate` / `list-fonts`）。
- 已固定：`assets/fonts/noto-sans-sc-400/`（字体 + OFL + manifest）。
- 已 vendored：`vendor/freetype-py`；`numpy` 由运行环境提供。
- 运行：`python -m char_centroid compute` → `python -m char_centroid validate`。
