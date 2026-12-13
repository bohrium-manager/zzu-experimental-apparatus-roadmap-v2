---
name: experimental-apparatus-roadmap
description: 将论文、实验方案或技术资料中的装置组成、设备端口、物料/信号连接、步骤、阶段与可选 CSV 数据整理为有证据的可编辑 SVG 装置图或技术路线图，并导出真实 PDF/PNG。用户要求实验装置示意图、设备连接图、工艺流程图、仪器端口图、实验技术路线、装置图重绘或可追溯流程图时使用；不用于凭空设计实验装置、无来源科研绘图或通用装饰海报。
---

# 实验装置与技术路线图

以实际资料建立“来源—模型—SVG—验证—导出—终检”链。装置名称、数量、端口、步骤、介质、方向和数据必须有来源；排版位置可以推断，科学事实不能推断。

## 输入与交付

先读取用户资料和任务中的 `case.json`/`output_contract`，实际契约优先于示例。资料缺失、扫描件无文本、端口或方向不明时明确记录，不用常见装置结构补齐。

交付通常包括：

- `result.json`：保留原契约字段，状态只能是 `running`、`complete` 或 `partial`；
- 可编辑 SVG 与最终 JSON 模型；
- 实际生成的 PDF 和/或 300 dpi PNG；
- 来源索引、模型检查、SVG 验证、导出、视觉观察验证和结果契约报告。

## 1. 索引真实来源

只索引实际提供的文件，不为填满模型创建虚构论文、设备或测量值。文本逐行定位，PDF 按页定位；扫描 PDF 没有文本层时先 OCR 或声明限制。

```bash
WORK="$(mktemp -d)"
python scripts/source_index.py \
  --input ACTUAL_SOURCE [--input ANOTHER_SOURCE] \
  --out "$WORK/source-index.json"
```

有结果契约时先初始化，保留未知字段：

```bash
python scripts/init_result.py --case CASE.json --output "$WORK/output"
```

## 2. 建立结构化模型

按 [模型规范](references/model-schema.md) 编写 `model.json`。最小无图表示例为 `examples/minimal/model.json`，含 CSV 图表示例为 `examples/minimal/model-with-chart.json`。

每个实体、端口、连接、区域、定位、分组和图表都要引用实际 `source + locator + quote`。遵守以下约束：

- 同类多台设备使用不同 ID，不因标签相同而减少数量；
- `step` 来自资料，重复步骤拒绝，缺号不得自动补写；
- `transports` 和 `controls` 必须指向已声明端口并标明 `medium`；
- 双向、反向、回流和未知方向使用对应语义，不用箭头样式猜测；
- `side/offset/route` 只是图面布局，不代表真实安装方向或安全尺寸；
- 长标签完整保留，禁止用四行截断或省略号掩盖未显示内容。

检查模型及当前来源文件：

```bash
python scripts/model_check.py model.json \
  --index "$WORK/source-index.json" \
  --out "$WORK/model-check.json"
```

引文、来源哈希或端口关系不通过时先修模型或补充真实资料，不进入“成功导出”。

## 3. 可选 CSV 数据图表

只有模型声明 `datasets` 或 `charts` 时才解析 CSV；无图表旧模型保持原流程。CSV 必须进入同一来源索引，列名、物理行号、原始值、单位、系列和误差列均显式声明。

```bash
python scripts/make_schematic.py model.json \
  --source-index "$WORK/source-index.json" \
  --out "$WORK/figure.svg" --report "$WORK/layout.json"
python scripts/verify_svg.py model.json \
  --svg "$WORK/figure.svg" \
  --source-index "$WORK/source-index.json" \
  --out "$WORK/verification.json"
```

绘制器只映射来源值，不聚合、不补值、不把误差棒当作测量点。验证器独立回读图表和 SVG 数据属性；删点、改原始值或沿用旧索引均失败。字段或图表类型不受支持时停止并记录 blocker。

## 4. 渲染与局部编辑

无局部编辑时，上述命令已生成并验证 SVG。需要改标签、颜色、字号或线宽时，使用来源保留编辑器；步骤、端口、介质、方向等结构变化应修改模型后重新渲染。

```bash
python scripts/edit_svg.py \
  --svg "$WORK/figure.svg" --model model.json \
  --edits edits.json --out "$WORK/final.svg" \
  --model-out "$WORK/final-model.json" --report "$WORK/edit-report.json"
python scripts/model_check.py "$WORK/final-model.json" \
  --index "$WORK/source-index.json" --out "$WORK/model-check.json"
python scripts/verify_svg.py "$WORK/final-model.json" \
  --svg "$WORK/final.svg" --source-index "$WORK/source-index.json" \
  --out "$WORK/verification.json"
```

编辑器同步规范化模型哈希并检查未编辑元素保持不变。不能用直接改 SVG 文字的方式伪造合法模型更新。

## 5. 从当前文件重新导出

```bash
python scripts/export_svg.py \
  --svg "$WORK/final.svg" --model "$WORK/final-model.json" \
  --source-index "$WORK/source-index.json" \
  --verification "$WORK/verification.json" \
  --out "$WORK/output" --png --pdf
```

导出器先核对当前模型、来源索引、SVG 与验证报告哈希。预检失败时保留旧目标并停止；预检通过后删除本次请求的旧 PDF/PNG，再从当前 SVG 重新生成，不使用 mtime 判断新鲜度。每个工件记录自身 SHA-256 和 `source_svg_sha256`。

核心脚本使用 Python 标准库。CairoSVG 可选；不可用时尝试 LibreOffice→PDF→Poppler PNG，并如实记录后端、返回码、字体、页数和 DPI。工具缺失或产物不合规时不得声称导出完成。

## 6. 实际查看 PNG 与 PDF

自动检查不能替代逐图观察。必须打开当前 PNG；将当前 PDF 独立栅格化并查看，例如：

```bash
pdftoppm -png -r 120 -singlefile \
  "$WORK/output/figure.pdf" "$WORK/pdf-review"
```

检查标题、设备与端口、箭头端点、方向、标签遮挡、裁切、中文字体、图例及 CSV 数据点。Agent 按 [输出契约](references/output-contract.md) 的格式亲自写 `visual-observation.json`，包含：

- `reviewer="agent"`、`performed=true` 和当前 `svg_sha256`；
- 每个实际请求工件的导出路径、当前 `sha256`、`observed=true`；
- 非空的具体 `observations` 和真实 `issues`；未观察时不得填写 true。

验证已有观察，不让脚本代替看图：

```bash
python scripts/review_figure.py \
  --export-report "$WORK/output/export_report.json" \
  --review "$WORK/visual-observation.json" \
  --out "$WORK/visual-review.json"
```

发现遮挡、缺字或错误映射时，修复模型/布局并从相应步骤重跑。试验性美化若造成新遮挡，应撤回；不能删除不利观察来获取成功状态。

## 7. 终检与诚实状态

```bash
python scripts/finalize_result.py \
  --case CASE.json --result "$WORK/output/result.json" \
  --model "$WORK/final-model.json" \
  --source-index "$WORK/source-index.json" \
  --model-check "$WORK/model-check.json" \
  --verification "$WORK/verification.json" \
  --export-report "$WORK/output/export_report.json" \
  --editable-svg "$WORK/final.svg" \
  --edit-report "$WORK/edit-report.json" \
  --visual-review "$WORK/visual-review.json" \
  --require-visual-review
python scripts/check_result.py \
  --case CASE.json --result "$WORK/output/result.json" \
  --out "$WORK/output/result-check.json"
```

未做局部编辑时省略 `--edit-report`。正式终检必须传入 `--require-visual-review`，缺少当前 PDF/PNG 的真实观察或存在未解决 `issues` 时只能保留 `partial`。终检器重新读取当前模型、索引、SVG、验证报告和导出工件；旧伴生报告、模型漂移、SVG 篡改或导出后工件变化均阻止 `complete`，问题写入 `exceptions`。

终检保留直接字段映射、JSON-Schema 风格 `properties`、`fields` 对象及列表形式的原始 `output_contract`。顶层 `type` 为 `string/object/array/number/integer/boolean/null` 或类型列表时自动核对 JSON 类型；复杂嵌套结构仍须 Agent 逐项审核。内置映射无法确定的字段保持 `null` 并保留 `partial`。需要显式填写实际值时，将仅含原契约字段的审核对象写入 `$WORK/contract-values.json`，追加 `--values "$WORK/contract-values.json"`；未知字段、错误类型、改变 `case_id` 或与验证矛盾的状态会被拒绝，不能把猜测值写入该文件。

只有原契约字段有真实内容、类型合规、全部必要检查通过、当前哈希链一致且正式逐图审查无未决问题时才标记 `complete`。本地合成测试和预览不代表平台评分。

## 维护与边界

运行 `python scripts/self_test.py` 执行九项合成回归。维护要求见 [maintenance.md](references/maintenance.md)，结果字段与视觉观察格式见 [output-contract.md](references/output-contract.md)。

本技能生成来源支持的示意图，不生成实验结论，不替代工程 CAD、安装图或安全审查。不得虚构来源、实验数据、视觉观察、导出成功或评测成绩。
