# 装置/技术路线的输出契约

实际 `/input/case.json` 中 `output_contract` 是字段事实来源；`init_result.py` 先保留所有键。默认接口：

| 字段 | 应有真实内容 |
|---|---|
| case_id | 任务、IR 和最终 SVG 一致标识 |
| status | running / complete / partial |
| editable_source | SVG 与已更新模型，容器/步骤/关系/端口/图例独立可编辑 |
| export_artifact | 真正 PDF/PNG 的路径、大小、hash、尺寸、DPI、后端和检查结果 |
| content_map | 设备 kind/step，端口位置/证据，连接的 source_port/target_port、medium 和 route |
| compliance_checks | 实际模型、SVG、编辑、导出检查报告及 ok 状态 |
| exceptions | 未知接口/介质、回流/侧线路由、字体替代或实际失败信息 |

这并非替代原契约；未知字段继续保留，并说明尚未映射或实际填写的值。契约可为直接字段映射、JSON-Schema 风格 `properties`、`fields` 对象或字段名称/记录列表。`init_result.py` 和 `check_result.py` 都按实际字段名读取，不把 `properties`、`type` 等 schema 关键词误当作结果字段。

顶层声明 `type` 时，终检核对 `string/object/array/number/integer/boolean/null` 及类型列表；嵌套对象的内部语义仍需 Agent 审核。内置语义映射类型不符或未知字段保持 `null`，状态为 `partial`。确有实际工件可绑定时，可用 `--values reviewed-values.json` 传入仅含原契约字段的 JSON 对象；未知字段、错误类型、改变 `case_id` 或矛盾状态直接拒绝。

## 目录与交付规则

典型最终目录：

```text
/app/output/
  result.json
  result-check.json
  figure.svg
  final-model.json
  source_index.json
  final-svg-check.json
  figure.pdf
  figure_300dpi.png
  export_report.json
```

文件真实命名随执行输入/导出记录确定。结果 JSON 所在目录必须是最终可编辑源、预览和导出件的同一 `/app/output`，不然 `check_result.py` 会拒绝完整状态。模型与 SVG 必须是最终编辑后同一版本，不是编辑前缓存。

SVG 不是整图位图，node 的图形与文字分开，端口和连线带 data attributes。PNG 是真实像素渲染且 pHYs 接近 300 dpi；PDF 检查实际页数、尺寸与可用时字体嵌入。回退工具输出的实际 backend 必须保留。

## 当前文件绑定与强制刷新

局部修改后不能只覆盖 PDF，也不能用 mtime 证明产物新鲜：

1. `model_check.py` 复核当前来源文件哈希；模型检查、SVG 验证和导出报告均记录模型文件哈希、规范化模型哈希、来源索引哈希及当前 SVG 哈希。
2. `export_svg.py` 在预检中比对当前文件与验证报告；任何绑定不符都在删除旧目标前拒绝导出。
3. 预检通过后，删除本次明确请求的 PDF/PNG 目标并从当前 SVG 重新生成；不得因为同名文件存在或 mtime 较新而跳过。
4. 导出工件记录 `source_svg_sha256` 和自身 SHA-256；`finalize_result.py` 再次读取当前文件，拒绝旧报告、模型漂移、SVG 篡改和导出后工件变化。
5. 回归测试同时检查 PDF 文本和 PNG hash 的变化；开发测试中的篡改 SVG 必须先被拒绝，而不是经合法更新模型后进入交付。

## 真实视觉观察

`review_figure.py` 只验证 Agent 已经写下的观察，不会自行看图或把 `performed` 改为 true。PNG 必须实际打开；PDF 应独立栅格化后查看。观察 JSON 的最小结构：

```json
{
  "schema_version":"experimental-apparatus-visual-review/v1",
  "reviewer":"agent",
  "performed":true,
  "svg_sha256":"当前 SVG 的 64 位小写哈希",
  "artifacts":[{
    "path":"与 export_report.json 完全相同的工件路径",
    "sha256":"当前工件哈希",
    "observed":true,
    "observations":["实际可见内容、字体、数据点、遮挡或裁切"],
    "issues":["尚未解决的图面问题；无问题则为空数组"]
  }]
}
```

运行 `python scripts/review_figure.py --export-report EXPORT --review OBSERVATIONS --out VISUAL_REVIEW`。验证器检查实际路径、当前哈希、请求工件覆盖和观察字段；它不证明科学正确性。将成功的验证报告通过 `finalize_result.py --visual-review` 绑定到终检，正式交付同时传入 `--require-visual-review`，缺少观察时不得进入 `complete`。

## complete 与 partial

`complete` 需要原字段有真实值且顶层类型合规、源模型/SVG 检查通过、源保留编辑通过、目标导出实际存在合规、当前文件哈希链一致；提供视觉审查时，验证必须成功且所有已观察工件的 `issues` 为空。其余保留 partial，并为未生成、判断未知与工具失败分别给原因。正式终检必须提供 `--visual-review` 和 `--require-visual-review`，不能因为旧接口的兼容省略路径而跳过审查。

`exceptions` 不删除回流/未知道路、转换器 fallback、视觉验证问题或实际观察到的图面缺陷。`null_reasons` 说明每个缺失字段，而不编造更宽松的完成词。未渲染预览、中文方框、方向不明、连接穿越、端口证源不足都不能用完整层次图形掩盖。