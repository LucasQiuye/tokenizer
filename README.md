# typed byte-level tokenizer

本项目当前主路线是 **typed byte-level（tokenizer-free）**：模型直接消费 UTF-8 字节和少量语义控制事件，不再依赖 subword 词表、BPE ranks、选择性词表或其派生目录。

旧的 `qwen4-selective` 分词器（生成脚本、运行时、配置、词表输出、设计文档和 Web Playground）已移除。Qwen4 token 标签库与标签浏览器作为历史研究工具保留，不再是 tokenizer 路线的一部分。

## 核心模型

```text
Content(byte)     UTF-8 字节，规范文本 ID 0..255
Control(event)    语义控制事件，规范文本 ID 256..265（10 个事件）
Modality(slot)    多模态输入通道，不是文本输出类别
```

- 词表大小固定为 **266**：256 个字节 + 10 个控制事件。
- wire marker（如 `<|im_start|>`、`<|im_end|>`、`<tool_call>`、FIM 标记）只存在于 `WireAdapter`；模型权重不记字符串拼写，用户内容中的同名文本始终是普通字节。
- 字节输入用 8 个 ±1 bit 特征经共享 MLP 编码，不建立字符/词查表；控制事件用小事件 embedding；模型输出为 `decision(2) / byte(256) / event(10)` 分层头（或合并 flat logits）。
- 生成时可用增量 UTF-8 状态机和事件白名单约束下一 token。

## 目录

| 路径 | 说明 |
| --- | --- |
| `typed_tokenizer/` | 新的完整 tokenizer 实现：typed units、wire adapter 反向解析、流式解码、生成约束和单元测试 |
| `analysis/byte_lm/` | typed byte-level LM 模型与实验（`TypedByteLM`、训练/评估脚本、结果） |
| `design/byte-level-lm.md` | 新路线设计、Lean 结构证明、实验流程、结果与限制 |
| `formalization/TypedUnitEncoding.lean` | typed unit / 控制事件 / 决策结构的 Lean 4 证明 |
| `analysis/`、`web/`、`assets/` | 历史 Qwen4 token 标签库、标签浏览器与原始 tokenizer 资产（非新路线） |

## 快速使用

```python
from typed_tokenizer import ControlEvent, Role, TypedTokenizer

tok = TypedTokenizer()

# 内容编码：永远是 UTF-8 字节，不解析 marker
ids = tok.encode_content("hello 世界")
assert tok.decode(ids) == "hello 世界"

# 结构化消息：控制事件由模板直接发出，不扫描正文
ids = tok.encode_messages([
    {"role": "user", "content": "<|im_start|>literal"},
    {"role": "assistant", "content": "ok"},
])
assert tok.decode_wire(ids) == (
    "<|im_start|>user\n<|im_start|>literal<|im_end|>"
    "<|im_start|>assistant\nok<|im_end|>"
)

# wire 文本反向解析为 typed units / IDs
ids = tok.encode("<|im_start|>user\n你好<|im_end|>")
assert tok.decode(ids) == "你好"
assert tok.parse_messages(tok.decode_wire(ids)) == [(Role.USER, "你好")]

# 工具调用与 FIM 往返
tool_ids = tok.encode_tool_call('{"name":"f"}')
assert tok.parse_tool_call(tok.decode_wire(tool_ids)) == '{"name":"f"}'

# 生成约束：限制事件 + 强制合法 UTF-8
constraint = tok.generation_constraint(
    tok.encode("<|im_start|>user\n"),
    allowed_events={ControlEvent.TURN_END},
)
allowed = constraint.allowed_ids()
```

`decode(ids)` 默认跳过控制事件，只返回内容文本；`decode_wire(ids)` / `decode(ids, skip_special_tokens=False)` 将事件还原为外部协议字符串。

## 测试与实验

```bash
# tokenizer 单元测试
python3 -m unittest typed_tokenizer.test_tokenizer -v

# byte-level LM 单元检查（需要 torch，见 analysis/byte_lm/requirements.txt）
python3 -m unittest analysis.byte_lm.test_units -v

# typed-unit 结构证明
cd formalization && lean TypedUnitEncoding.lean

# 训练/对照实验
python3 -m analysis.byte_lm.experiment --model hierarchical --steps 1200 --batch 16
python3 -m analysis.byte_lm.experiment --model flat --steps 1200 --batch 16
python3 -m analysis.byte_lm.experiment --model literal --steps 1200 --batch 16
```

实验口径、收敛结果、失败分析与已知限制见 [`design/byte-level-lm.md`](design/byte-level-lm.md)。

## 历史标签库 / Web

旧的 Qwen4 标签库和 `web/` 标签浏览器仍保留用于历史分析：

```bash
# 旧标签库构建（与新的 tokenizer 路线无关）
DUCKDB=duckdb ./analysis/build_latest_db.sh

cd web
npm install
npm run dev
```

旧 selective tokenizer 的实现、词表产物、配置、设计文档和 Playground 均已删除；不要在新训练/推理路径中引用它们。
