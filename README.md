# CenterOfChineseCharacter

计算一个中文字体中每个汉字的墨迹重心（物理质心），并按字体分别输出结果。
完整契约见 [WORKFLOW.md](WORKFLOW.md)。

## 快速开始

```bash
python -m char_centroid list-fonts
python -m char_centroid compute
python -m char_centroid validate
```

- `compute` 默认计算字体 cmap 中所有 CJK 统一表意文字（含 `〇`），有多少算多少。
- 结果输出到 `output/<字体id>/`，不同字体互不干扰：

```
output/
  index.json                     # 已计算字体的索引
  noto-sans-sc-400/
    centroids.csv                # 主数据
    exceptions.csv               # 异常
    summary.json                 # 统计
    run.json                     # 溯源
    validation.json              # 验收结果
```

## 环境

- 依赖：`numpy`、`freetype-py`（见 `requirements.txt`）。
- `vendor/` 内已 vendored `freetype-py`（运行时）和 `fonttools`（仅用于
  `tools/gen_manifests.py`）；程序启动时自动把 `vendor/` 加入 `sys.path`，
  `numpy` 由运行环境提供（项目所附 Python 运行时已包含）。

## 新增字体

1. 在 `assets/fonts/<字体id>/` 下放入字体文件（`.ttf`/`.otf`/`.ttc`），可同时放入许可证；
2. 生成清单：

   ```bash
   python tools/gen_manifests.py
   ```

   它会读取字体并写出 `font-manifest.json`（sha256、版本、度量、覆盖字数等）。
3. `python -m char_centroid list-fonts` 确认可见，然后 `compute` / `validate`。

已有的字体：`noto-sans-sc-400`（Noto Sans SC）以及 `assets/fonts/` 下若干用户提供的
"Aa" 系列书法/手写/装饰字体。
