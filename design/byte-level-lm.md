# 字节级 LM 方案（UTF-8 byte-level）

**状态** 已采用主路线；旧的选择性 tokenizer 已移除
**单位** UTF-8 字节（0..255），无 BPE / 无词表 / 无 Unicode 字符表
**实现** `typed_tokenizer/`（完整 tokenizer、wire adapter、反向解析、流式解码、生成约束）与 `analysis/byte_lm/`（typed units、hierarchical model、实验）；结果见 `analysis/byte_lm/results/`。早期字节-字符基线实验来自 `/tmp/unicode-exp/cmp_exp.py`（复现配置见 §6）

## 1. 目标与边界

本方案记录一条 tokenizer-free 的文本建模路线：模型直接读取 UTF-8 字节流，输出每个位置下一字节的 256 类分布，不建立 subword 词表，也不依赖字符级码点查表。

- 输出分类维度固定为 **256**（一个字节一类），天然覆盖全部 Unicode 文本；无需字符词表、BPE merge ranks、字节回退表或 `extension` 层。
- 旧的精确匹配/选择性 tokenizer 已从仓库移除；新路线成为默认 tokenizer，历史 Qwen4 标签库与 Web 标签浏览器不再参与 tokenizer 构建。
- 本方案不提供 `decode(encode(x))` 的词表不变量；编码就是 `text.encode("utf-8")`，解码是字节流按 UTF-8 还原。
- 与"把整个 chunk 直接铺成 hidden"不同：**每个字节占一个序列位置**，每个位置有独立 hidden 状态和独立 256 类输出；hidden 维与上下文长度解耦。

## 2. 文本表示与切块

```text
text
  → text.encode("utf-8")          # 字节序列，每项 0..255
  → 非重叠块，每块 p 字节
  → LM 任务：x = block[:-1]，y = block[1:]（逐位置预测下一字节）
```

当前实验配置：

- 语料：652,282 字符 → **871,895 字节**，平均 1.3386 字节/字符，实际出现 180 种字节值。
- 训练集：前 592,282 字符（792,851 字节）；验证集：最后 60,000 字符（79,044 字节）。
- 按字符边界切分前后分别 UTF-8 编码，再切字节块，不把多字节字符切穿。
- 块长 `p=171` 字节：等价于字符级 `p=128` 字符（128 × 1.3386 ≈ 171），用于对齐每步源文本曝光量。
- LM 输入/目标：每块 171 字节，输入前 170 字节，目标为后移 1 位的 170 字节；验证集 462 块 → 78,540 个下一字节预测位置（字符级对照为 468 块 → 59,436 个预测位置）。

## 3. 输入表示与前向

选定的输入表示是 **8-bit 特征 + 共享 MLP**，不是 256 项 embedding 表：

```text
byte b ∈ [0,255]
  → 8 个 ±1 特征：
       bit_k = ((b >> k) & 1) * 2 - 1,  k=0..7    形状 [B, P, 8]
  → Linear(8→512) → GELU → Linear(512→128)        形状 [B, P, 128]
  → 加可学习位置向量 pos_emb[0..p-1]（p=171）
  → L 层因果 Transformer block（pre-LN）
  → LN_f → Linear(128→256) → logits [B, P, 256]
```

每个 block（pre-LN，4 heads，因果注意力）：

```text
h = x
h = h + Linear(d,d)(causal_attn(Linear(d,3d)(LN1(h))))
h = h + FC2(GELU(FC1(LN2(h))))
```

选定模型配置（与字符级对照使用相同 hidden dim、曝光量和总参数预算）：

| 部件 | 配置 | 参数量 |
| --- | --- | ---: |
| 输入 MLP | 8 → 512 → 128 | 70,272 |
| 位置向量 | 171 × 128 | 21,888 |
| Block 1 | d=128, 4 heads, FFN=512 | 197,120 |
| Block 2 | d=128, 4 heads, FFN=1711 | 504,064 |
| Final LN | 128 | 256 |
| 输出头 | 128 → 256 + bias | 33,024 |
| **总计** | | **826,624** |

说明：256 类字节输出头只有 33,024 参数；字符级 2,626 类输出头为 338,754。为在相同总参数下比较，字节模型把节省出的容量放到第 2 层 FFN（`ffn_hidden=[512,1711]`）；字符级对照为 `ffn_hidden=[512,512]`，总参数 826,562（两者差 62 参数）。

### 3.1 输入编码与特殊标记：第一性抽象

当前实验模型只处理纯文本 UTF-8 字节（`V=256`），没有纳入任何特殊标记；这里的分析固定后续扩展的边界，不改变已记录结果。

#### 3.1.1 最小抽象：typed unit

序列的最小抽象不是"字节和特殊 token 的扁平词表"，而是带类型的单位：

```text
unit =
  Content(byte)        | 0..255 的 UTF-8 字节，文本内容
  Control(event)       | 语义事件：turn 结束、角色切换、工具边界、FIM 边界等
  Modality(vector)     | 图像/音频占位，输入来自外部编码器
```

序列是 `typed unit` 序列，另可有 span 级元数据（role、turn、channel）。模型不需要知道 `<|im_start|>` 这个字符串，只需知道"这里有一个 `ROLE_START(assistant)` 语义事件"；事件如何拼写成协议字符串是 wire format。

| 层 | 内容 | 责任方 |
| --- | --- | --- |
| L0 wire format | `<\|im_start\|>`、`</tool_call>`、零宽字符、UTF-8 字节、转义 | 外部 serializer / parser |
| L1 semantic units | 内容字节、语义控制事件、模态 slot、role 元数据 | 模型抽象接口 |
| L2 tensors | byte bits/MLP、control embedding、输出头 | 模型实现 |

模型工作在 L1/L2，不把 L0 的 marker 字符串当语义类别。用户内容里的 `<|im_start|>` 始终是 Content 字节；只有模板/API 发起的事件才进入 Control。

#### 3.1.2 本质复杂度与偶然复杂度

必须由模型学或接口表达的（本质复杂度）：

1. **内容分布**：下一字节/字符是什么；字节级用 256 类承载，不需要 subword 词表。
2. **边界决策**：继续内容，还是发生控制事件；仅当控制边界需要模型生成时才学习。
3. **事件身份**：发生哪个语义事件，来自协议需要的小型 closed set `K_events`。
4. **外部结构的条件化**：若 role/turn 由 prompt 模板决定，模型只需接收 span/role 条件向量；若由模型决定，才需要输出事件。
5. **模态 slot**：图像/音频位置需独立输入通道，不是字节或文本事件。
6. **度量拆分**：内容用 bits/byte 或 bits/char；控制事件单独统计事件准确率与协议合法性，不与字节 loss 混算。

不属于模型本质复杂度的（偶然复杂度，应留在外部协议层）：

- Qwen 配置中的 33 个 added token、276 个特殊/保留位及其具体 ID；
- `<|im_start|>`、`<|im_end|>`、含不可见字符的精确拼写；
- marker 字面串在用户输入中的歧义/注入；
- FIM/repo 等标记在 tokenizer 中的历史分类；
- 把 marker 展开为 8–12 个 UTF-8 字节，或把事件与字节扁平放进同一个 `256+K` softmax；
- 为兼容某个 tokenizer 保留的 ID 数值、顺序、别名。

协议拼写变化（例如 marker 从 `<|im_start|>` 改为 `[INST]`）应只换 serializer，不需要重训模型。

#### 3.1.3 控制是否进入模型序列的三种安排

| 安排 | 适用 | 模型看到什么 | 复杂度 |
| --- | --- | --- | --- |
| A. 外部结构 + segment metadata | prompt 的 role/turn 由模板已知，不由模型预测边界 | 内容字节 + 每段 role/type 条件，不占 marker 位置 | 最少，不学 marker |
| B. 模型生成事件 | 模型需决定 EOS、结束 turn、发起/结束工具调用 | 内容字节 + `Control(event)` + 事件输出头 | 学事件时机与 `K_events` 个语义事件 |
| C. 纯字节字面 marker | 极简 baseline，或 marker 本身即内容 | 字节流，marker 展开为 UTF-8 字节 | 无额外类别，但控制语义弱、长度膨胀、无法区分注入 |

当前纯字节实验属于 C 的纯内容形态；`256+K` 扁平分类属于 B 的一种实现。更符合本质的 B 使用分层输出：

```text
P(next) = P(continue | ctx) * P(byte | continue, ctx)
        + P(event | ctx)    * P(event_id | event, ctx)
```

- 字节头始终保持 256 类，不被稀疏事件类别稀释；
- `P(continue)`、`P(event)` 和 `P(event_id)` 学习控制结构；
- 协议状态机对允许位置的事件做 mask；
- serializer 把 `event_id` 渲染为具体 wire 字符串（含精确 marker 与不可见字符）。

输入侧：

- 内容字节：沿用 `8 bit → MLP(8→512→128)`；
- 控制事件：小的语义 `event_emb[K_events, d]`（不是文本词表；`K_events` 个控制符），或严格无查表时用 `type bit + event id bits → 共享 MLP`；
- 模态 slot：外部视觉/音频编码器输出投影到 `d` 维填入对应位置；
- role/turn 等外部已知结构：优先用 span 级 role/type embedding，不要求序列里出现 marker 位置。

#### 3.1.4 对当前方案的实施约束

- 纯文本预训练和评测保持 `V=256`，不要为 Qwen 的 33/276 个 marker 改模型；
- 需要 chat/EOS 时，先定义最小语义事件集（例如 `TURN_END`、`ROLE_START(role)`、`TOOL_START`、`TOOL_END`），由模板/数据管线直接发事件，不扫描用户字符串；
- 输出是否增加事件头由"是否需要模型生成控制"决定；输入事件与输出事件共用语义事件定义；
- 多模态占位标记单列 `Modality(vector)`，不纳入文本特殊编码；
- 若从当前 `V=256` 模型扩展到事件头，需要继续训练或重训并分别报告内容指标与事件指标；
- 抽象正确性检查：
  1. 协议拼写改变是否要求重训？不应要求，只换 serializer；
  2. 用户内容出现 marker 字面串是否被解释为控制？不应，内容始终是 Content；
  3. 模型是否需要记忆零宽字符与长 marker 字符串？不需要，只学语义事件；
  4. 稀疏事件是否污染字节分类头？分层输出不污染，字节头保持 256 类。

### 3.2 Lean 4 结构证明

`formalization/TypedUnitEncoding.lean` 形式化 §3.1 的结构，并已通过 `lean` 编译：

- `Unit` 的 `Content(byte)`、`Control(event)`、`Modality(slot)` 构造子互斥；`Unit.toText?` 明确把 Modality 排除在文本单位之外；
- `TextUnit` 的规范编码 `textCode`：内容字节为 `0..255`，控制事件从 `256` 开始；
  - `textCode_injective`：编码单射；
  - `textOfCode_textCode`：`textOfCode (textCode u) = some u` 往返；
  - `content_code_lt_256` / `control_code_ge_256`：字节与事件命名空间不重叠；
- `ControlEvent` 为 10 个语义事件；`eventCode_injective`、`eventCode_lt_10`、`eventOfCode_eventCode` 给出有限闭集与往返；
- `Decision`（`continueContent` / `emitEvent`）与 `NextSymbol`（`content` / `control`）互逆，且两类决策互斥；
- wire-format 字符串（如 `<|im_start|>`）刻意不出现在模型不变量中，只作为外部 serializer 的输出。

编译命令：

```bash
cd formalization
lean TypedUnitEncoding.lean
```

### 3.3 实现与单元检查

规范的 tokenizer 实现位于 `typed_tokenizer/`：

- `units.py`：`ContentUnit` / `ControlUnit` / `ModalityUnit`、10 个语义 `ControlEvent`、`Role`、规范文本 ID（`text_unit_id` / `text_id_to_unit`）、`template_messages`、tool/FIM 编码、`WireAdapter`（`render_bytes` 与反向 `parse_bytes/parse_text/parse`）；
- `runtime.py`：`UTF8State` 合法字节状态机、`IncrementalDecoder` 流式解码、`GenerationConstraint` 下一 token 约束；
- `tokenizer.py`：`TypedTokenizer`，提供 `encode_content` / `encode_wire` / `encode_messages` / `encode_tool_call` / `encode_fim`、`decode` / `decode_wire`、`parse_*`、`incremental_decoder`、`allowed_next_ids/mask`、`constrain_logits`；
- `test_tokenizer.py`：tokenizer 单元检查覆盖 marker 字面串保持 Content、结构化模板、wire 编解码往返、tool/FIM、事件白名单、UTF-8 状态机、生成约束、增量解码、special IDs、wire 反向解析。

模型与实验保留在 `analysis/byte_lm/`：

- `model.py`：`TypedByteLM`，输入支持内容字节（8-bit→共享 MLP）、控制事件（小型 event embedding）、模态 slot（外部特征投影）；输出支持 `flat`（`256+K`）与 `hierarchical`（`decision` + `256` 类 byte head + `K` 类 event head）；`loss_and_stats` 同时返回训练损失与分项统计；
- `experiment.py`：固定形状模板数据（user 32B → assistant 32B，每样本 2 条 record），在相同源内容曝光下比较 literal / flat / hierarchical 三种编码；支持 `--checkpoint_dir` 保存 checkpoint，以及 `--resume` 从 checkpoint 继续训练；
- `test_units.py`：9 项单元检查覆盖 marker 字面串保持 Content、模板只发语义事件、文本 ID 互斥与往返、Modality 不入文本 ID、wire adapter 改变不影响语义 ID、分层/扁平分部形状与损失、模态输入通道。

依赖见 `analysis/byte_lm/requirements.txt`（`torch>=2.2`）；本次实验使用 CPU torch 2.16。单元检查命令与结果：

```bash
python3 -m unittest typed_tokenizer.test_tokenizer -v
python3 -m unittest analysis.byte_lm.test_units -v
# Ran 13 + 9 tests ... OK
```

## 4. 训练目标与超参数

- 损失：逐位置 256 类交叉熵：

```python
loss = F.cross_entropy(logits.reshape(-1, 256), target.reshape(-1))
```

- 指标：
  - `bits/byte = CE_nats / ln(2)`；
  - 与字符级比较时折算 `bits/char ≈ bits/byte × (验证集 bytes/char)`，验证集为 1.3174 bytes/char；
  - 另报告总比特数 / 验证源字符数，避免单位混淆。
- 训练配置：
  - 10000 步，batch 16；每步采样 16 个 171 字节块，每步曝光 2736 字节 ≈ 2044 源字符；
  - AdamW，lr=3e-3，weight_decay=0.01，梯度裁剪 1.0；
  - 前 100 步 linear warmup，之后 cosine 衰减到 0.1×lr；
  - seed=0；
  - 验证集最后 60,000 字符对应的 UTF-8 字节。

## 5. 实验结果

10000 步最终结果（验证集同源尾段 60,000 字符）：

| 模型 | 输出 V | 参数 | nats/单位 | bits/单位 | 逐单位 top-1 | 折算 bits/char |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| UTF-8 字节级 L2 | 256 | 826,624 | 1.9267 / byte | 2.7797 / byte | 45.04% | ≈3.66 |
| 字符级 L2（对照） | 2,626 | 826,562 | 2.3449 / char | 3.383 / char | 45.20% | 3.38 |

要点：

- 字节级每字节 loss 更低，但一个源字符平均需要 1.3174 字节；折算到每字符后，字符级仍低约 **0.28 bits/char**（用总 bits / 60,000 字符也是 3.35 vs 3.64）。
- 1200 步时差距约 0.8 bits/char；随训练变长差距缩小，8000–10000 步稳定在约 0.27–0.30 bits/char。
- 10000 步时两边仍在缓慢下降（每 1000 步约 0.4–1%），属于**近似平台期**而非严格渐近收敛；差距已稳定。
- 逐字节 top-1（45%）不等于逐字符准确率：一个汉字通常需要连续 3 个 UTF-8 字节都正确。
- 对照实验还表明：相同参数预算下把字节级参数补到第二层（FFN 941 → 1711）比只加宽第一层 FFN 略好；但同预算、同 hidden、同曝光下字符级在 bits/char 上仍占优（字符级 V=2626 为当前语料字符集合，不是全 Unicode）。

### 5.1 typed-unit 控制事件实验（1200 步）

使用仓库内可复现语料（README、CHARTER、`design/*.md`、`formalization/*.lean`、`analysis/*.py`，403,013 字符 / 465,311 字节；训练 441,311 字节，验证尾段 24,000 字节），按固定模板构造 record：`ROLE_START_USER + 32 内容字节 + TURN_END + ROLE_START_ASSISTANT + 32 内容字节 + TURN_END`；每样本 2 条 record，源内容 128 字节。typed 序列长 136，literal 线格式序列长 246；所有模型在同一批 record 上训练/验证，对比 `source content byte` 口径的总 bits（含事件/决策/线格式 marker 成本）。

| 编码 | 参数 | 输出头 | total bits / 源内容字节 ↓ | content bits / 内容目标 | event bits / 事件目标 | decision acc | event acc |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| literal wire bytes | 529,280 | flat 256 | 3.6009 | 1.8813（线格式字节） | — | — | — |
| typed flat | 517,770 | flat 256+10 | 3.5860 | 3.5860 | 0.0010 | 1.0000（flat 判别） | 1.0000 |
| **typed hierarchical** | **518,028** | decision + byte 256 + event 10 | **3.5625** | **3.5620** | 0.0011 | **1.0000** | **1.0000** |

训练轨迹（total bits / 源内容字节）：

| step | literal | typed flat | typed hierarchical |
| ---: | ---: | ---: | ---: |
| 300 | 3.9351 | 3.8675 | 3.8668 |
| 600 | 3.7958 | 3.7391 | 3.7369 |
| 900 | 3.6839 | 3.6562 | 3.6133 |
| 1200 | 3.6009 | 3.5860 | 3.5625 |

要点：

- `hierarchical` 比 `flat` 低约 **0.0235 bits/内容字节**（0.65%），比 `literal` 低约 **0.0384 bits/内容字节**（1.07%）；三者源内容曝光和步数相同。`literal` 需要为 marker 字节付出更多单位位置（246 vs 136）；`flat` 让 10 个事件类与 256 字节类共享同一个 softmax，`hierarchical` 将 byte 头保持 256 类并把事件/决策分离，因此总 NLL 最低。
- 固定模板下事件位置和事件身份高度确定，`decision_accuracy` / `event_accuracy` 很快到 100%，`event_bits` 降到约 0.001；当前差异主要来自内容字节建模和线格式开销，事件头本身成本很低（这也符合“稀疏事件不污染字节头”的设计）。
- 验证时 `literal` 的 `content_accuracy` 66.4% 与 typed 内容字节 35.8% 不可直接比较：`literal` 的计数包含高而简单的 ASCII 线格式 marker 字节（45,815 个目标字节 vs typed 23,936 个内容字节），主比较口径是总 bits / 源内容字节。
- 限制：固定单一模板（user→assistant）、事件集合仅用到 `ROLE_START_USER` / `ROLE_START_ASSISTANT` / `TURN_END`、单 seed；1200 步尚未收敛，收敛训练见 §5.2。多模态只实现了接口和单元检查，未训练。后续可加入可变角色/工具事件模板。

### 5.2 收敛训练（20000 步）

在 §5.1 的 1200 步基础上，通过 checkpoint/resume 继续训练到 20000 步；末段 16000→20000 使用较低 base lr=`1e-3` 的 cosine 细调。验证集平台期统计（12000–20000 每 1000 步，nats/内容字节 → bits/内容字节）：

| 编码 | 参数 | 12k–20k 平台均值 bits/内容字节 | 平台 std | 最小 | 最终（20000） | decision acc | event acc |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| literal wire bytes | 529,280 | 2.4707 | 0.0212 | 2.4322 | 2.4931 | — | — |
| typed flat | 517,770 | 2.4328 | 0.0301 | 2.3994 | 2.4128 | 0.99996 | 1.0000 |
| typed hierarchical | 518,028 | **2.4146** | 0.0217 | **2.3740** | 2.4392 | 0.99992 | 1.0000 |

关键轨迹（total bits / 源内容字节）：

| step | literal | typed flat | typed hierarchical |
| ---: | ---: | ---: | ---: |
| 1000 | 3.6408 | 3.6192 | 3.5574 |
| 4000 | 2.8645 | 2.8491 | 2.6464 |
| 8000 | 2.5358 | 2.6755 | 2.4119 |
| 12000 | 2.4506 | 2.4872 | 2.3740 |
| 16000 | 2.4632 | 2.3994 | 2.4205 |
| 20000 | 2.4931 | 2.4128 | 2.4392 |

结论与限制：

- 12000 步后三条曲线进入平台带，12k–20k 均值分别约 2.47 / 2.43 / 2.41 bits/内容字节；验证噪声的每 1000 步波动约 0.02–0.03 bits，最后一步的排序（flat 2.4128 < hier 2.4392）受该噪声影响，**不能据此判定 flat 反超**。
- 按平台均值，typed flat / hierarchical 比 literal 线格式低约 0.038 / 0.056 bits/内容字节；`hierarchical` 与 `flat` 的差值约 0.018 bits，小于单次验证噪声（0.021–0.030），在当前固定模板和单 seed 下没有统计显著结论。
- `decision_accuracy` / `event_accuracy` 仍稳定在 ≥99.99% / 100%；事件头本身成本很低，总差异主要由内容字节建模和 literal 线格式 marker 开销造成。
- 当前结论只适用于该固定模板、单 seed、小模型（d=128, 2 层）和仓库文本语料；未做多 seed、更大语料或可变事件模板。checkpoint 文件在本次实验中保存到 `/tmp/byte_lm_checkpoints/`（未入库）。

### 5.3 实验登记

登记日期：2026-12-26。结果 JSON 位于 `analysis/byte_lm/results/`；sha256 为文件摘要前 16 位，用于确认登记的是同一份结果。

| 登记 ID / 结果文件 | mode | steps | params | 最终 bits/内容字节 | 12k–20k 平台均值 | sha256(short) |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `typed_literal_1200.json` | literal | 1200 | 529,280 | 3.6009 | — | `ed7029aa06a66178` |
| `typed_flat_1200.json` | flat | 1200 | 517,770 | 3.5860 | — | `a744fe8e4e5f3ba7` |
| `typed_hier_1200.json` | hierarchical | 1200 | 518,028 | 3.5625 | — | `fbc64aeaaff03a10` |
| `typed_literal_conv.json` | literal | 20000 | 529,280 | 2.4931 | 2.4707 ± 0.0212 | `10d7285e558d5abf` |
| `typed_flat_conv.json` | flat | 20000 | 517,770 | 2.4128 | 2.4328 ± 0.0301 | `6322cbccb1574942` |
| `typed_hier_conv.json` | hierarchical | 20000 | 518,028 | 2.4392 | 2.4146 ± 0.0217 | `c569be16b7fa797e` |

收敛 run 的训练轨迹：0→6000 与 6000→10000/12000/16000 使用 base lr=`3e-3` 的 cosine；16000→20000 使用 base lr=`1e-3` 的 cosine 细调。checkpoint 本次存于 `/tmp/byte_lm_checkpoints/`，未入库；结果 JSON 和日志均保存在仓库工作区。

验证登记：

- `cd formalization && lean TypedUnitEncoding.lean`：通过。
- `python -m unittest analysis.byte_lm.test_units -v`：9 tests OK。
- `python -m py_compile analysis/byte_lm/*.py`：通过。
- `design/byte-level-lm.md` 的 §3.1 抽象、§3.2 Lean 证明、§3.3 实现、§5.1/§5.2 实验与本节登记对应。

## 6. 推理与解码流程

训练时目标是数据中的真实下一字节，不做额外合法性约束；生成文本时必须处理 UTF-8 结构：

1. 维护最近最多 170 个字节的上下文（模型位置编码长度 p=171，LM 输入取 170）。
2. 前向得到最后位置的 256 类 logits；按温度采样或 `argmax` 得到下一字节。
3. 用增量 UTF-8 解码器跟踪当前多字节字符状态，并约束或拒绝非法续字节：
   - ASCII `0x00–0x7F` 直接成字符；
   - 2 字节首字节 `0xC2–0xDF`，3 字节 `0xE0–0xEF`，4 字节 `0xF0–0xF4`；
   - 续字节 `0x80–0xBF`；拒绝过长编码、surrogate、越界码点；
   - 可在 logits 上按当前状态 mask 合法下一字节范围，或采样后 `bytes.decode("utf-8", errors="strict")` 失败则丢弃重采。
4. 追加字节到滑动窗口，继续预测；最后用 `bytes(seq).decode("utf-8")` 还原文本。

## 7. 已知限制与后续

- 单 seed、单小模型、CPU 原型；语料仅 871,895 字节；未做更大模型/更多数据/多 seed 校验。
- 10000 步进入平台期但仍微降；严格渐近收敛与更长训练未测。结果是"当前预算下的近似收敛"。
- 256 类输出允许生成非法 UTF-8 序列；生成路径必须加入 UTF-8 约束解码或拒绝重采样，训练/验证 loss 本身不受影响。
- 与 256 项字节 embedding 相比，bits+MLP 是可解析输入；早前字节级实验里 embedding 与 bits 的 copy 都接近 100%，LM 上 embedding 略优，选定 bits 方案是为了不依赖查表。后续可对照 bits/embedding 的收敛差异。
- 实现已在仓库内：`typed_tokenizer/`（tokenizer）与 `analysis/byte_lm/`（模型/实验）；typed-unit 复现命令：
  - `python3 -m unittest typed_tokenizer.test_tokenizer -v`
  - `python3 -m unittest analysis.byte_lm.test_units -v`
  - `python3 -m analysis.byte_lm.experiment --model hierarchical --steps 1200 --batch 16`
  - `python3 -m analysis.byte_lm.experiment --model flat --steps 1200 --batch 16`
  - `python3 -m analysis.byte_lm.experiment --model literal --steps 1200 --batch 16`
- 早期字节级/字符级对照实验参数：`unit=byte, task=lm, d=128, p=171, mlp_hidden=512, layers=2, ffn_hidden=512,1711, steps=10000, batch=16, lr=3e-3, seed=0`；结果文件（临时）：`results/cmp6_byte_lm_d128_L2_10k.json`。typed-unit 结果保存在 `analysis/byte_lm/results/`。

## 8. 与旧选择性 tokenizer 的关系

- 旧的 `qwen4-selective` 分词器代码、生成配置、输出词表、设计文档和 Web Playground 已删除；新的默认实现是 `typed_tokenizer/`。
- Qwen4 标签数据库、迁移与 Web 标签浏览器作为历史研究工具保留，但不参与新 tokenizer 构建或训练/推理流程。
- 后续如需扩展事件集合或接入多模态，只需更新 `typed_tokenizer/units.py`、`runtime.py` 和对应的 Lean 结构证明，不再修改传统词表或 BPE 方案。