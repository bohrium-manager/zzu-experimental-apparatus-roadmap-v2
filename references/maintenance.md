# 维护、验证和复用边界

本作品使用已测试的索引、SVG 基础布局、来源保留编辑、导出和结果契约核心，新增了面向工程图的不同 IR 与回读层。并非通用关系示意图或生物通路目录的复制：`experimental-apparatus-route/v1` 重点是有证据的 equipment ports、步骤显示、介质和无关设备穿越拒绝。

## 九项合成回归

`python scripts/self_test.py`：

1. 5 个设备/步骤、10 个端口和介质/模型的完整通过；短相邻连接的关系标签位于框体下方，只有相向短连接端口内移，其他左右端口仍避免覆盖长设备名。
2. 篡改引文和源文件 hash 分别拒绝。
3. 重复步骤、缺少连接端口的模型拒绝。
4. 移动端口标记、错位连接端点分别被独立 SVG 回读识别。
5. 局部标签/颜色编辑后，篡改 SVG 并沿用旧验证报告必须拒绝；合法更新模型、SVG 和报告后才重新导出，新图题进入 PDF，前后 PNG hash 变化；在同一交付目录验证契约。
6. 删除控制线外侧路由，检测连接穿越非端点部件。
7. 一个 CSV 数据集生成两组折线、四个数据点和误差棒，独立回读原始值；篡改 SVG 数据属性必须拒绝。
8. 索引后来源变化必须拒绝；长标签不再四行截断，中文跨行标签按原语义回读。
9. JSON-Schema 风格原契约与显式 `--values` 对象正常绑定；正式 `--require-visual-review` 缺观察必须为 `partial`；当前 `experimental-apparatus-*` 报告被改成 `ok=false` 后 `check_result.py` 必须拒绝。测试不替 Agent 生成视觉观察。

合成接口例子只运行于开发/测试，无固定论文、真实设备或评分结果。`self_test.py` 每次自动清理临时资源，不能把旧截图固定为“预期成功产物”而忽略重新看图。

## 维护约定

- 新增设备类型时更新 kind 文档、SVG attrs、几何回读和故障用例，不按 dictionary 中的既有标签猜其端口。
- 新增介质时同步符号图例、可见说明和 data-medium；不要说箭头颜色本身代表统计量。
- 新增线路样式需提供 independent geometry/border/nonmember intersection 检查及实际 PDF/PNG 查看；复合自由曲线当前需要显式视觉复核。
- `side/offset` 只属于图面布局，除非输入明确描述，不宣称真实接管方向、标准安装尺寸或装置安全。
- 更换导出器保留真实 backend/return code/pdf fonts 和 DPI 相关信息。必须同时测试 PDF 文本变化和 PNG 像素产物 hash，不是只覆盖其中一个文件。是否刷新由当前文件 SHA-256 绑定决定，禁止恢复 mtime 新鲜度判断。
- 模型、来源索引、SVG、验证报告和导出工件任何一层变化，都必须沿工作流重跑后续报告。`finalize_result.py` 的当前文件审计是最小 fail-closed 保障，不替代逐图视觉审查。
- 资源变更后移除旧 biology/PPT 示例和__pycache__，测试一遍最小运行；UTF-8 文本文件数上限 50，单文件 ≤500KB、总 ≤2MB、无 symlink，GitHub 目录与本地提交逐字节一致。

## 运行与复用

Python 3.10+，推荐官方 Python 3.12 环境。`requirements.txt` 只列可选 CairoSVG，系统工具按需检测。核心由标准库提供，PDF/Office 工具缺失时必须真实记录。资源均为文本，SVG/PDF/PNG 等二进制由运行时生成而非提交。

公开开源版本应指向本作品子目录、根 `SKILL.md`，不在此仓库的根目录改写其他作品链接。提交前用户将本目录上传到 GitHub，匿名取得公开提交与归档后逐文件比对；有任何未解决开源或公开内容不一致问题则不能先提交。正式结果应查询平台 Attempt 返回状态/scorecard，不根据本地 self_test 推断成绩。

## 日志与证据

保留真实用户确认、下载状态、工具错误、渲染检视与修复过程。设备授权、Access Key、Playground Token不得进入提交资源或公开 archive。不能伪造原生 agent trace 或 benefit 数据；资源的有效 JSONL 属于脱敏 conversation record，实际平台评测 trace 持独立状态。