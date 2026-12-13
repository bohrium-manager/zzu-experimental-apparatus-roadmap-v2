# Experimental apparatus / technical-route Skill v2

将论文、实验方案、部件清单、工艺说明和图稿工作单组织为有来源的实验装置图或技术路线图。输出分层可编辑 SVG、真实 PDF/300-dpi PNG、最终模型、页/行级证据以及编辑、导出和视觉检查记录。本目录只含 Skill 和必要文本资源，不含正式案例答案、对照白板或平台成绩。

## 运行环境与调用顺序

评测安装路径为 `/skills/weekly-skill`；实际工作单来自 `/input/case.json`、`/input/task.md` 和案例实际列出的材料。中间文件写入 `/app/work`，最终文件写入 `/app/output`。先完整读取 `SKILL.md`，按以下顺序执行：

1. 保留原 `output_contract` 和 `case_id`，初始化 `result.json`，索引实际文件并记录 SHA-256 与页/行定位。
2. 以实体—端口—步骤—流向建立 `experimental-apparatus-route/v1` 模型；存在真实 CSV 图表时显式声明原始行、列、系列与误差含义。
3. 校验模型，生成 SVG，独立回读端口连接、无关设备穿越、图例和数据点。没有可信资料的关系不补齐。
4. 需要局部编辑时使用来源保留编辑器；步骤、端口、方向、介质等结构变化须改模型后重绘。
5. 从当前模型和 SVG 重新导出 PDF/PNG，检查文件签名、300-dpi 元数据、字体和当前文件哈希链。
6. 实际查看 PNG，并独立栅格化 PDF 后查看。Agent 写下真实观察，脚本只验证观察与当前工件绑定。
7. 正式终检传入 `--require-visual-review`，保留原字段及类型；未解决限制和视觉问题必须进入 `partial`。

核心脚本使用 Python 3.10+ 标准库。PDF 读取依赖 Poppler；真实导出优先使用可选 CairoSVG，缺少时记录 LibreOffice + Poppler 回退。字体检查使用 `fc-match` 和 `pdffonts`，参数见 `requirements.txt` 与 `SKILL.md`。

## 最小合成示例与验证

```bash
cd experimental-apparatus-roadmap-v2
python scripts/self_test.py
```

`examples/minimal/` 中的设备、连接与 CSV 数值均为 interface-only 合成数据，不是实验方案、正式案例或测试结果。逐步调用见 `examples/minimal/README.md`；含 CSV 示例为 `model-with-chart.json`。

九组回归覆盖来源/哈希篡改、重复步骤、缺失与错位端口、无关设备穿越、来源保留编辑、陈旧导出拒绝、CSV 原始值回读、长标签、原契约类型绑定、正式视觉检查缺失降级及当前报告失败回读。另一次含 CSV 最小案例实际导出 PNG/PDF，经逐图查看后，`visual-review`、正式终检及 `result-check` 均通过；这些结果不推断隐藏案例表现或平台分数。

## 资源说明

- `source_index.py`：文本/PDF 页行索引、文件哈希及环境检查。
- `model_check.py`：实体、步骤、端口、区域、分组、介质、证据和 CSV 映射校验。
- `make_schematic.py`：分层 SVG、端口与步骤显示、外侧回流/控制路由、短相邻连接标签布局。
- `chart_data.py`、`chart_svg.py`：来源 CSV 到原生 SVG 图表，区分测量点与布局派生刻度。
- `verify_svg.py`：独立回读连接端点、端口、步骤、图例、区域包含及数据点来源。
- `edit_svg.py`：有依据的局部样式/标签编辑及未触碰对象保留。
- `export_svg.py`：真实 PDF/PNG 导出、字体/DPI/签名和后端记录、陈旧文件拒绝。
- `review_figure.py`：Agent 实际观察与当前 SVG/PDF/PNG 的覆盖及哈希绑定。
- `init_result.py`、`finalize_result.py`、`check_result.py`：原契约字段、顶层类型、显式 `--values` 绑定与诚实状态。
- `references/`：模型、交付契约、测试和维护规则；`symbols/`：可复用连接规范。

## 适用边界与异常处理

脚本只验证 Agent 提供的显式模型，不从关键词推断装置，也不证明工程安全或科学合理性。材料缺失、扫描件无文本、参数或端口歧义、未知介质/方向、重复步骤、缺字体、转换失败、中文方框和画布裁切必须分别报告。复杂三维结构、任意自由曲线、多页工业 CAD 及未经证明的自动关系解析不属于当前完成保证。

公开链接以根目录 `GITHUB_URL.txt` 为准。提交前须匿名打开并比对公开内容与本目录；公开页面不可访问时不能先用不可核验链接代替。许可证见 `LICENSE`。
