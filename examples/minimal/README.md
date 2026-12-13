# 装置最小合成接口说明

FT-01、P-01、R-01、W-01 和 C-01 为**虚构设备**，此例只检验来源—端口—步骤—介质—导出接口，不是实际装置设计、操作条件或固定案例。

## 最小执行

从本 Skill 根目录执行；临时目录负责中间文件和最终产物，不把它们写入资源包。

```bash
WORK="$(mktemp -d)"
python scripts/source_index.py \
  --input examples/minimal/sources.txt --out "$WORK/source_index.json"
python scripts/init_result.py \
  --case examples/minimal/case.json --output "$WORK/output"
python scripts/model_check.py examples/minimal/model.json \
  --index "$WORK/source_index.json" --out "$WORK/model-check.json"
python scripts/make_schematic.py examples/minimal/model.json \
  --source-index "$WORK/source_index.json" \
  --out "$WORK/figure.svg" --report "$WORK/layout.json"
python scripts/edit_svg.py \
  --svg "$WORK/figure.svg" --model examples/minimal/model.json \
  --edits examples/minimal/edits.json --out "$WORK/final.svg" \
  --model-out "$WORK/final-model.json" --report "$WORK/edit-report.json"
python scripts/model_check.py "$WORK/final-model.json" \
  --index "$WORK/source_index.json" --out "$WORK/final-model-check.json"
python scripts/verify_svg.py "$WORK/final-model.json" \
  --svg "$WORK/final.svg" --source-index "$WORK/source_index.json" \
  --out "$WORK/final-svg-check.json"
python scripts/export_svg.py \
  --svg "$WORK/final.svg" --model "$WORK/final-model.json" \
  --source-index "$WORK/source_index.json" \
  --verification "$WORK/final-svg-check.json" \
  --out "$WORK/output" --png --pdf
# 实际打开 PNG；将 PDF 独立栅格化并查看。
# 按 references/output-contract.md 的格式，由 Agent 写下真实观察到
# $WORK/visual-observation.json，含当前 SVG/工件 hash；验证器不会代写观察。
python scripts/review_figure.py \
  --export-report "$WORK/output/export_report.json" \
  --review "$WORK/visual-observation.json" \
  --out "$WORK/visual-review.json"
python scripts/finalize_result.py \
  --case examples/minimal/case.json --result "$WORK/output/result.json" \
  --model "$WORK/final-model.json" --source-index "$WORK/source_index.json" \
  --model-check "$WORK/final-model-check.json" \
  --verification "$WORK/final-svg-check.json" \
  --export-report "$WORK/output/export_report.json" \
  --editable-svg "$WORK/final.svg" --edit-report "$WORK/edit-report.json" \
  --visual-review "$WORK/visual-review.json" --require-visual-review
python scripts/check_result.py \
  --case examples/minimal/case.json --result "$WORK/output/result.json" \
  --out "$WORK/output/result-check.json"
```

`final-model.json` 只改变有证据的设备名称/颜色，5 个步骤和 10 个端口均保留。若改动步骤、端口、介质或管线方向，必须重新编辑结构化模型并重绘，不能只改 SVG。实际 `case.json` 使用非默认契约字段或显式类型时，`finalize_result.py` 支持 `properties`、`fields` 对象与 `--values` 审核绑定；示例未提供的未知值不能补写。

## 可选 CSV 图表

`model-with-chart.json` 增加虚构来源 `measurements.csv`、一个数据集和一张两组折线图，仍不包含真实实验结果。无需局部编辑时，可从 Skill 根目录运行：

```bash
WORK="$(mktemp -d)"
python scripts/source_index.py \
  --input examples/minimal/sources.txt \
  --input examples/minimal/measurements.csv \
  --out "$WORK/source-index.json"
python scripts/model_check.py examples/minimal/model-with-chart.json \
  --index "$WORK/source-index.json" --out "$WORK/model-check.json"
python scripts/make_schematic.py examples/minimal/model-with-chart.json \
  --source-index "$WORK/source-index.json" \
  --out "$WORK/final.svg" --report "$WORK/layout.json"
python scripts/verify_svg.py examples/minimal/model-with-chart.json \
  --svg "$WORK/final.svg" --source-index "$WORK/source-index.json" \
  --out "$WORK/verification.json"
```

检查报告应有 `datasets=1`、`charts=1`、`chart_points=4`；SVG 数据点对应 CSV 物理行 2–5，保留两组原始值和 SD 列。后续导出、逐图观察与终检同上。没有 `datasets/charts` 的旧模型不会触发 CSV 解析。

## 快速回归

```bash
python scripts/self_test.py
```

八项测试含正/反例：错引文或 hash、重复步骤、缺端口、错位端口、无关设备穿越、陈旧验证报告与导出、CSV 数据回读、索引后来源变化、长文本和中文换行。合成测试通过不是平台成绩；禁止把例子删去 synthetic 标识后当作正式答案。