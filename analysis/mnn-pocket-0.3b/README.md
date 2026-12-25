# MNN-Pocket-0.3B Tokenizer 分析

对 `taobao-mnn/MNN-Pocket-0.3B`（revision `48fae9c0be6ec505e80f36f69b8ba21097f9f822`，Apache-2.0）tokenizer 的静态分析与裁剪谱系验证。本目录是一次独立分析，不进入 `token-tags.duckdb`；标签库仍只镜像 Qwen4 词表（见 [CHARTER.md](../../CHARTER.md)）。

上游模型卡已取回为 [`MODEL-CARD.md`](MODEL-CARD.md)。运行 [`analyze_tokenizer.py`](analyze_tokenizer.py) 可复算本文全部数字。

## 结论

- 词表是 **Qwen3-0.6B tokenizer 的 43% 裁剪版**，不是重新训练的 BPE：65,510 个基础 token、65,254 条 merge 和 26 个 added token 全部逐项存在于 Qwen3 词表，merge 相对顺序不变，仅重新打包 ID。
- 裁剪按类别的保留率极不均衡：汉字 52.1%、字母 37.3%、标点 45.8%，但 **符号只剩 6.5%**、emoji 单 token 从 1,255 降到 13。这是端侧词表的取舍：保常用中英词，牺牲稀有字符和表情。
- 常见中英文文本的压缩率与 Qwen3 完全相同；JSON 多 6.9% token，Emoji 多 38.1%，GB2312 二级汉字单字平均 **1.965 token**（Qwen3 为 1.04）。
- 与我们的词表相比：Qwen4（248k）压缩上限最高但 896 维 embedding 要 222.5M 参数；选择性 v2（13.2k）embedding 仅 11.9M，Lean 4 459 个目录串中 339 个保持单 token（120 个复合项拆成 piece），但通用文本需要 559 token（MNN 为 297）。MNN 的 65k 是端侧通用模型的折中。
- 26 个特殊 token 与 Qwen3 一致（比 Qwen4 少 7 个 audio/tts）；无 BOS/UNK，`pad=<|endoftext|>`，`eos=<|im_end|>`，其中 12 个 added token 标记为 `special=false`。
- 配置缺陷：`model_max_length=1,010,000`，而实际位置编码只有 40,960；`use_cache=false`。

## 文件与结构

| 文件 | 大小 | 用途 |
| --- | ---: | --- |
| `tokenizer.json` | 4.7 MB | 完整 BPE 规格，分析的唯一事实来源 |
| `tokenizer_config.json` | 5.3 KB | 特殊 token、`model_max_length`、`tokenizer_class` |
| `special_tokens_map.json` / `added_tokens.json` | 0.6 / 0.7 KB | 特殊 token 映射 |
| `vocab.json` / `merges.txt` | 1.1 MB / 0.65 MB | 旧式两文件视图，与 `tokenizer.json` 逐项一致 |
| `config.json` | 1.4 KB | Qwen3 架构、65,536 词表、40,960 位置 |
| `chat_template.jinja` | 2.6 KB | ChatML 模板，含工具调用格式 |
| `qwen3-0.6b-tokenizer.json` | 11 MB | 对照基线，revision `c1899de289a04d12100db370d81485cdf75e47ca` |

来源校验：`tokenizer.json` sha256 前缀 `466e9968103aed7c`，`merges.txt` 前缀 `d460bb2e8972ecbc`；Qwen3 基线前缀 `aeb13307a71acd8f`。

脚本对三份视图做一致性断言，全部通过：

| 检查 | 结果 |
| --- | --- |
| `vocab.json` 与 `tokenizer.json` 的 `model.vocab` | 完全相等 |
| `merges.txt`（含 `#version: 0.2` 头）与 `model.merges` | 完全相等 |
| 基础 ID 连续 | 0 – 65,509，共 65,510 |
| `vocab_size` = 256 字节 token + merge | 65,510 = 256 + 65,254 |
| 每条 merge 的产物 ID | 恰为 `256 + merge_rank`，65,254/65,254 |
| 单字节 token | 256/256；可打印 ASCII 单字符 95/95 |
| added token ID | 65,510 – 65,535，共 26，无占用基础 ID |

## Tokenizer 规格

| 项 | 值 |
| --- | --- |
| 类型 | ByteLevel BPE（GPT-2 字节映射） |
| 基础词表 / merge / added | 65,510 / 65,254 / 26 |
| 总 ID / 模型词表 | 65,536 / 65,536（无保留槽） |
| 归一化 | NFC |
| 预分词 | Qwen2 风格正则：`(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}| ?[^\s\p{L}\p{N}]+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+` |
| 解码 | ByteLevel |
| unk / bos / eos / pad | `None` / `None` / `<|im_end|>` (65,512) / `<|endoftext|>` (65,510) |
| `tokenizer_class` | `Qwen2Tokenizer`（模型 `model_type` 为 `qwen3`） |
| `model_max_length` | 1,010,000（配置实际为 40,960） |

ID 布局：`0–255` 单字节，`256–65,509` merge 产物，`65,510–65,535` added token。

## 词表构成

按 token 解码后的 UTF-8 文本分类（每项只计一个主类）：

| 类别 | MNN-Pocket | Qwen3-0.6B | 保留率 |
| --- | ---: | ---: | ---: |
| 混合文本 | 34,207 | 76,937 | 44.5% |
| 字母 | 16,127 | 43,185 | 37.3% |
| 汉字 | 13,224 | 25,378 | 52.1% |
| 标点 | 822 | 1,794 | 45.8% |
| 字节片段（非法 UTF-8） | 703 | 1,448 | 48.5% |
| 空白 | 189 | 441 | 42.9% |
| 符号 | 154 | 2,353 | **6.5%** |
| 其他 | 30 | 33 | 90.9% |
| 数字 | 28 | 31 | 90.3% |
| 组合标记 | 26 | 43 | 60.5% |
| **合计** | **65,510** | **151,643** | **43.2%** |

其他形态统计：

- 42.8% 的 token（28,049 个）带前导空格（`Ġ`）。
- 80 个纯空格 token，最长 128 个空格；另有 747 个含换行 token。长空白串很便宜。
- 字节长度分布峰值在 6 字节（14,330 个）；最长 token 是 128 空格，其后是 91/87/83 空格和 80 个 `-`。
- 34,207 个混合类 token 中，`字母+空白` 27,294、`字母+标点` 5,300。

## 谱系：Qwen3-0.6B 词表的裁剪

与 Qwen3-0.6B（151,643 基础 token、151,387 merge、26 added）逐项比对：

| 检查 | 结果 |
| --- | --- |
| 基础 token 在 Qwen3 词表中 | 65,510/65,510（100%） |
| merge 在 Qwen3 merge 表中 | 65,254/65,254（100%） |
| merge 相对顺序 | 严格保持（Qwen3 rank 单调递增） |
| added token 内容与 `special` 标志 | 26/26 完全一致 |
| 归一化、预分词正则、解码器、后处理器 | 与 Qwen3 一致 |
| merge 保留比例 | 65,254 / 151,387 = 43.1% |
| 保留槽 | Qwen3 有 267 个（151,669–151,935），MNN 为 0 |

**ID 不可互换。** 只有 725 个基础 token 沿用 Qwen3 的原 ID，因为 ID 是重排后的 merge rank：

- 普通 token：`new_id = 256 + 保留 merge 中 Qwen3 rank 小于它的条数`（不是固定偏移）。
- added token：`new_id = old_id - 86,133`（151,643 → 65,510，26 个全部一致）。

因此不能复用 Qwen3 的 embedding 行或 token id 表，只能用本仓库的 `tokenizer.json` 重新映射。

裁剪不是简单截断：保留的 merge 在 Qwen3 rank 的十个分位中分布为 `[14445, 11958, 9338, 6785, 4819, 3345, 7649, 6358, 298, 259]`，尾部（后 20%）几乎全丢，但中段仍有大量保留，说明选择依据是训练语料频率而非原 rank 前缀。

## 中文与字符覆盖

| 指标 | MNN-Pocket | Qwen3-0.6B |
| --- | ---: | ---: |
| 单汉字 token | 3,253 | 9,004 |
| GB2312 一级字（3,755）有单字 token | 3,114（82.9%） | 3,753（99.9%） |
| GB2312 二级字（3,008）有单字 token | 133（4.4%） | 2,888（96.0%） |
| 一级字平均 token/字 | 1.171 | 1.001 |
| 二级字平均 token/字 | **1.965** | 1.040 |

常见词仍以整词 token 保留（`人工智能`、`语言`、`模型`、`软件`），丢的是低频单字。例如 `詹`、`獭` 要 3 个 token；二级字 `鏖`、`鎏` 也是 3 个 token，而 Qwen3 至多 2 个。

Emoji 是最大的退化点：emoji-only token 仅 13 个（Qwen3 为 1,255）。

| 输入 | MNN-Pocket | Qwen3 |
| --- | ---: | ---: |
| 👍 | 2 | 1 |
| 🚀 | 3 | 1 |
| 😀 | 3 | 1 |
| 🇨🇳 | 6 | 2 |
| 👨‍👩‍👧‍👦 | 12 | 10 |

## 压缩率

固定样本，括号内为 bytes/token（越大越省）。`vs Qwen3` 为 token 数相对变化。

| 样本 | 字节 | MNN-Pocket | Qwen3-0.6B | Qwen4 | 选择性 v2 | vs Qwen3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 英文段落 | 179 | 37 (4.84) | 37 (4.84) | 37 (4.84) | 79 (2.27) | +0.0% |
| 中文段落 | 168 | 30 (5.60) | 30 (5.60) | 29 (5.79) | 56 (3.00) | +0.0% |
| 聊天气泡 | 94 | 19 (4.95) | 19 (4.95) | 17 (5.53) | 23 (4.09) | +0.0% |
| Python 代码 | 303 | 92 (3.29) | 92 (3.29) | 97 (3.12) | 225 (1.35) | +0.0% |
| JSON | 104 | 31 (3.35) | 29 (3.59) | 29 (3.59) | 52 (2.00) | +6.9% |
| 数字与日期 | 40 | 40 (1.00) | 40 (1.00) | 40 (1.00) | 40 (1.00) | +0.0% |
| Emoji | 53 | 29 (1.83) | 21 (2.52) | 33 (1.61) | 50 (1.06) | +38.1% |
| 组合附加符号 | 11 | 6 (1.83) | 6 (1.83) | 8 (1.38) | 11 (1.00) | +0.0% |
| 空白缩进 | 38 | 13 (2.92) | 12 (3.17) | 12 (3.17) | 23 (1.65) | +8.3% |
| **合计** | **990** | **297 (3.33)** | **286 (3.46)** | **302 (3.28)** | **559 (1.77)** | **+3.8%** |

自然中英文样本与 Qwen3 完全一致；退化只出现在被裁掉的 merge 上，例如 JSON 里的 `vocab` 被拆成 `v` + `ocab`、`":["` 被拆开，缩进样本少了一条空白 merge。数字仍按 `\p{N}` 逐位切分，与 Qwen3/Qwen4 相同。

与 Qwen4 的 248,044 基础词表有 `64,418/65,510`（98.3%）逐字节相同；MNN 独有 1,092 项，主要是 `律师事务`、`全国人大`、`重要意义` 这类 Qwen4 未收录的中文词和 `---\n` 变体。反向只有 25.97%，符合 43% 裁剪比例。

## 与我们的 Qwen4 / 选择性词表对比

三个词表定位不同：Qwen4 追求压缩上限，MNN-Pocket 是端侧通用模型，选择性 v2（[design/selective-tokenizer.md](../../design/selective-tokenizer.md)）是为标签语料和 Lean 4 定制的精确匹配词表（词表本身无 BPE merge ranks）。

| 项 | Qwen4 | 选择性 v2 | MNN-Pocket |
| --- | ---: | ---: | ---: |
| 总 ID | 248,320 | 13,235 | 65,536 |
| 非 special token | 248,044 | 13,202 | 65,510 |
| 命名特殊 token | 33 | 33 | 26 |
| 保留槽 / catalog extension | 243 保留 | 658 extension | 0 |
| merge ranks | 247,788 | 0 | 65,254 |
| 单汉字 token | 5,425 | 5,425 | 3,253 |
| 多汉字 token | 48,001 | 0 | 9,971 |
| 单假名 token（U+3040–30FF） | 166 | 166 | 26 |
| GB2312 一级字单字 | 3,646 | 3,646 | 3,114 |
| GB2312 二级字单字 | 577 | 577 | 133 |
| Emoji_Presentation（token/去重） | 11 / 7 | 7 / 7 | 8 / 8 |
| 字节以空格开头的 token | 105,380 | 1（仅空格字节本身） | 28,049 |
| 最长普通 token（字节） | 128 | 15 | 128 |

在同样的 896 维 tied embedding 下，词表本身的大小：

| 词表 | embedding 参数 | 占 0.3B 模型 |
| --- | ---: | ---: |
| Qwen4 | 222.5M | — |
| MNN-Pocket | 58.7M | 19.6% |
| 选择性 v2 | 11.9M | 4.0% |

选择性 v2 的 13,202 个非 special token 中，12,544 个是 Qwen4 源 token，658 个是目录 extension（183 个 Lean 4 目录项 + 475 个英文小写补充词）；其中 8,220 个（62.3%）也出现在 MNN 词表中。ID 基本不通用：compact ID 重排后只有 94 个 ID 与 Qwen4 相同。

### Lean 4 的表现

| 编码器 | 整段 Lean 4 代码 | 459 个目录串 | 单 token 覆盖 |
| --- | ---: | ---: | ---: |
| MNN-Pocket | 84 | 915 | 166/459 |
| Qwen3-0.6B | 81 | 780 | 250/459 |
| Qwen4 | 81 | 889 | 177/459 |
| 选择性 v2 | 115 | **710** | **339/459** |

`459` 个目录串中，339 个在选择性词表里是单 token（175 个 Qwen4 源 token + 164 个 extension，全部 protected）；其余 120 个复合项按 `camel_words` 拆成 371 个 piece（166 个唯一 token：141 个源 token + 25 个 extension）。例如 `#check_assertions` → `#` `check` `_` `assertions`（4 个 ID），`linter.unusedVariables` → `linter` `.` `unused` `Variables`（4 个 ID），而 `<$>`、`:=`、`⁻¹` 等纯符号项保持 1 个 ID。整段 Lean 4 样例为 115 token（Qwen4 为 81），差距来自空格与拆分后的 piece 数；通用语料下压缩率仍显著低于 Qwen4。

这个选择也解释了通用文本的差距：`559` token 对 MNN 的 `297 token`，主要来自两处设计。

- 只保留 canonical 英文单词（6,957，含 475 个补充小写 extension），没有 ` word` 前导空格变体；唯一“以空格开头”的 token 就是单空格字节 token，真正的空格前缀词为 0。英文段落 `79 vs 37`，多出的 token 几乎正好是词间空格。数据库 surface 口径有 22,250 项，比源码 canonical 多 15,293。
- 中文只保留单字，没有多汉字词。中文段落 `56 vs 30`，但单字覆盖率反而更高（GB2312 二级字 `577 vs 133`）：这是“能编码”与“编码快”的取舍。单字符标点（中文全角 `，` `：` `；` `“”` `《》`、日文标点等）与单字符空白（空格、换行、NBSP、全角空格等）均已单 token 化。
- 精确词表没有 BPE 合并：词表之外的片段（多字符 Emoji、未收录子词）直接按字节回退，Emoji 样本 `50 vs 21`。
- 日文假名补到与 Qwen4 相同的 166 个单 token（MNN-Pocket 只有 26 个）；111 个单字符标点与 12 个单字符空白同样为单 token。

如果选择性词表要当通用 LM 词表使用，应补 surface 英文与常用多字中文；如果只服务 Lean 4/标签语料，保持现状更省 embedding，但应把代码中的空格并入标识符或在模板层规范化。三套 tokenizer 的 ID 互不兼容，不能混用 embedding 或 id 表。`analyze_tokenizer.py` 通过 `SelectiveTokenizer` 公共接口读取 `vocab.jsonl`，并从 `lean4.jsonl` 读取目录项拆分记录。

## 特殊 token 与聊天模板

26 个 added token 与 Qwen3 完全一致，比 Qwen4 少 7 个 audio/tts token（`<|audio_start|>`、`<|audio_end|>`、`<|audio_pad|>`、`<tts_pad>`、`<tts_text_bos>`、`<tts_text_eod>`、`<tts_text_bos_single>`）。

| 类别 | token |
| --- | --- |
| `special=true`（14） | `<|endoftext|>`、`<|im_start|>`、`<|im_end|>`、`<|object_ref_start|>`、`<|object_ref_end|>`、`<|box_start|>`、`<|box_end|>`、`<|quad_start|>`、`<|quad_end|>`、`<|vision_start|>`、`<|vision_end|>`、`<|vision_pad|>`、`<|image_pad|>`、`<|video_pad|>` |
| `special=false`（12） | `<tool_call>`、`</tool_call>`、`<|fim_prefix|>`、`<|fim_middle|>`、`<|fim_suffix|>`、`<|fim_pad|>`、`<|repo_name|>`、`<|file_sep|>`、`<tool_response>`、`</tool_response>`、`<think>`、`</think>` |

- `additional_special_tokens` 只列 13 个，不含 `<|endoftext|>`（但它是 `special=true`），与 Qwen3 相同。
- 12 个 `special=false` 的 added token 不会被 `skip_special_tokens=True` 删除；解码训练输出时工具/思考标签会留在文本里。
- 词表带 vision token，但这是纯文本模型；不要据此认为支持图像。
- 模板是 ChatML：`<|im_start|>role\ncontent<|im_end|>\n`，工具签名放在 system 消息的 `<tools>` XML 中，调用体包在 `<tool_call>` 里；`add_generation_prompt=True` 追加 `<|im_start|>assistant\n`。

## 使用风险

1. **不要混用 Qwen3 的 ID/embedding**：仅 725 个基础 ID 相同，added token 整体偏移 86,133。
2. `model_max_length=1,010,000` 是错误值；`config.json` 的位置编码上限是 40,960，模型卡建议部署 32K。截断请用 40,960 或更小。
3. `pad=<|endoftext|>`、`eos=<|im_end|>`：padding 与停止符不同 ID，批处理时别把 `pad_token_id` 当 eos。
4. 无 BOS、无 UNK；未知字节走 256 个单字节 token，解码仍是字节级无损。
5. `config.json` 的 `use_cache=false` 会关闭 HF 生成缓存，推理慢且显存/内存换时间；部署时按需覆盖。
6. 归一化是 NFC：分解输入（如 `e` + U+0301）会先合成 `é` 再编码。
7. 稀有汉字、emoji、符号成本高：GB2312 二级字约 2 token/字，常见 emoji 2–6 token、家庭组合 12 token，端侧预算要按最坏情况留余量。

## 复现

```bash
python3 analysis/mnn-pocket-0.3b/analyze_tokenizer.py
```

依赖 `regex` 与 `tiktoken`（见 [`analysis/requirements.txt`](../requirements.txt)），无需 `transformers`。脚本内置纯 Python ByteLevel BPE，并对 `tokenizer.json`/`vocab.json`/`merges.txt` 三视图、Qwen3 谱系、Qwen4 词表重叠和编码往返做断言。Qwen4 对照使用 [`assets/qwen4-35b-a3b/tiktoken.model`](../../assets/qwen4-35b-a3b/tiktoken.model)。

纯 Python 编码器已用 Rust `tokenizers` 23.3 在固定样本、特殊 token 边界和 400 条随机字符串（共 430 例）上逐 ID 对照，无差异。该对照需要额外安装 `tokenizers`，不属于仓库常规依赖，脚本本身不导入它。
