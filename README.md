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

- `analysis/token-tags.duckdb`
- `analysis/out/qwen4-selective/`（`vocab.jsonl`、`manifest.json`、`lean4.jsonl`、`english_lowercase.jsonl`）
- `web/server/data/tokens.json.gz`
- `web/public/selective-vocab.json`（分词 Playground 词表快照）

# 工具调用与 FIM 往返
tool_ids = tok.encode_tool_call('{"name":"f"}')
assert tok.parse_tool_call(tok.decode_wire(tool_ids)) == '{"name":"f"}'

- `analysis/check_schema.py`：标签库结构和不变量检查
- `analysis/check_tokenizer_gate.py`：对照 Qwen4 原始 tokenizer 的逐 token 门禁
- `analysis/check_selective_tokenizer.py`：选择性 tokenizer 词表不变量、单 ID 编码、OOV 字节回退、special、Lean 4 / 英文小写目录记录和 roundtrip 检查
- `web/scripts/export-selective-vocab.py`：导出分词 Playground 的词表快照

只重建数据库、手动执行迁移时：

```bash
cd analysis
DUCKDB=duckdb SOURCE=<v1.duckdb> TARGET=<latest.duckdb> ./rebuild-v2.sh
python3 check_schema.py --database <latest.duckdb>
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

词表构成（共 **13,235** 个 ID）：

- `source` 层 12,392：6,480 个严格英文单词 canonical token、Lean 4 目录相关的源 token（175 个未拆分目录项 + 141 个拆分后复用的 piece，去重）、5,425 个单字符汉字、7 个无前导空格 Emoji、166 个单字符日文假名、111 个单字符标点（中文全角标点如 `，` `：` `；` `“”` `《》`、日文标点及其他文字系统的单字符标点）、12 个单字符空白（空格、换行、Tab、NBSP、全角空格等）、95 个可打印 ASCII 单字符（字母、数字、符号，去重后并集）
- `extension` 层 658：Lean 4 目录扩展 183（164 个未拆分精确项 + 19 个新增 piece token）+ 英文小写补充词表 475（无源小写配对的 `language.en.word` 大写 token 的小写形式；配对来源记录在 `english_lowercase_tokens.details` 的 `paired_token` / `paired_token_id`）
- `byte` 层 152：其余单字节回退 token（全部 256 字节均存在；可打印 ASCII 与 ASCII 空白控制单字节均已由选择器命中）
- `special` 层 33：Qwen4 命名特殊 token，位于词表末尾

Lean 4 目录共 459 项：339 项保持精确单 token（175 源 + 164 extension，全部 protected）；120 个复合项拆成 371 个 piece（166 个唯一 token：141 个源 token + 25 个 extension）。
```bash
# 旧标签库构建（与新的 tokenizer 路线无关）
DUCKDB=duckdb ./analysis/build_latest_db.sh

cd web
npm install
npm run dev
```

旧 selective tokenizer 的实现、词表产物、配置、设计文档和 Playground 均已删除；不要在新训练/推理路径中引用它们。
