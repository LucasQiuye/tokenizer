# typed-tokenizer Constitution

本文件是仓库治理的规范文本；与设计文档冲突时以本文件为准。

## Core Principles

### I. 内容与协议分离（NON-NEGOTIABLE）

文本内容始终是 UTF-8 字节流；wire marker（协议字符串）只存在于 `WireAdapter`，不属于模型语义 ID。

- 模型词表固定为 256 个字节 + 少量语义控制事件。
- 用户内容中的 marker 字面串必须按普通字节处理，不得被解析成控制事件。
- 控制事件只能由结构化模板、工具/FIM 适配器或白名单精确匹配产生。
- 修改协议拼写只改 serializer/adapter，不得要求重训模型。

### II. 规范 ID 不可变

`ContentUnit(byte)` 映射到 `0..255`，`ControlUnit(event)` 映射到 `256..256+K-1`；`ModalityUnit` 不进入文本 ID 空间。

- 新增控制事件必须追加 ID，不得重排已有事件。
- wire 字符串、marker 拼写、tokenizer 历史词表不得进入语义 ID 或模型权重。
- 修改 ID 映射必须同步更新 Lean 证明、tokenizer 实现和测试。

### III. 可逆与合法性

- 编码/解码必须可逆；wire 文本解析必须拒绝未授权事件和格式错误。
- 增量解码必须维护合法 UTF-8 状态，不能输出半个多字节字符。
- 生成约束必须能枚举下一 token 合法集合，并强制 UTF-8 合法性与事件白名单。

### IV. 证明与测试门禁

任何 tokenizer 或模型接口变更发布前，必须通过：

1. `python3 -m unittest typed_tokenizer.test_tokenizer -v`
2. `python3 -m unittest analysis.byte_lm.test_units -v`
3. `cd formalization && lean TypedUnitEncoding.lean`
4. 相关 Python 文件的 `py_compile`

任一门禁失败即阻断发布；不得删除检查或放宽测试来通过。

### V. 最小变更

- 优先修改 `typed_tokenizer/`、`analysis/byte_lm/`、`design/byte-level-lm.md` 和 `formalization/TypedUnitEncoding.lean`。
- 不重新引入 subword 词表、BPE ranks、选择性词表、标签数据库或旧 tokenizer 资产。
- 文档必须描述实际实现与验证结果，不记录实现细节之外的会话叙事。

## Governance

### 修订程序

1. 提出变更理由、影响范围和验证计划。
2. 更新本文件、相关设计文档和 Lean 证明（如涉及结构不变量）。
3. 重跑全部门禁。
4. 由项目批准者确认后生效。
