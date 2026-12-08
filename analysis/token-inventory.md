# Qwen4 Token 分类盘点

> 本文件记录 v1 的盘点与 PDCA 过程。v2 表结构和迁移结果见 [design/tag-database.md](../design/tag-database.md) 与 [design/tagging-scheme.md](../design/tagging-scheme.md)。

上游基线为 `Qwen/Qwen4-35B-A3B` 的 `849378c8db0d4537b7c6731738147378729d8920`。基础盘点使用 [Python 脚本](token_inventory.py)和 Unicode 16.0.0，分类口径见 [标签分类设计](../design/token-tags.md)。运行 `python3 analysis/token_inventory.py` 可复算基础数量。

## DuckDB 标签库

[token-tags.duckdb](token-tags.duckdb)包含原词表、基础分类、已登记的语义标签和证据。最新库不提交到 git；运行 `./analysis/build_latest_db.sh` 可从固定输入生成最新 DuckDB、tokenizer 和 Web 数据。完整复现所需外部输入由 `analysis/fetch_v1_inputs.py` 下载并校验。

先运行 `PYTHONPATH=/tmp/duckdb_py python3 analysis/check_tokenizer_gate.py --database analysis/token-tags.duckdb` 可校验 DuckDB 的 token 与 Qwen4 tokenizer 逐 ID 一致：普通 token 字节/文本/rank、特殊 token 文本、source hash 和 revision 共 9 项门禁。

`tokens` 存储原始 ID、rank、字节、文本和复核记录。`tag_definitions` 存储标签定义及层级。`token_tags` 存储实际打标关系和证据，`tag_coverage` 提供聚合统计。[三表结构与数据流向](../design/tag-database.md) · [批量打标覆盖率](semantic-coverage.md)

### PDCA 扩展盘点

`token_dimension_assessment` 为每个 token 列出各维度的评估状态。使用 `WHERE token_id = …` 可检查单个 token，或按 `dimension, status` 聚合。文字系统标签按原始字符计算，语义覆盖率单独统计。每轮新增数量和剩余证据缺口见 [PDCA 记录](tag-pdca.md)。

复算时，在已有试标和长度标签的库上运行 `python3 analysis/refine_token_tags.py --cedict <CC-CEDICT.gz> --wordnet <wordnet.zip> --sources <目录>`。目录需要下列输入，记录的证据包含对应版本或文件摘要。

| 文件名 | 用途及来源 |
| --- | --- |
| `JMdict_e.gz` | 日语词头、词形、词性和字数。数据来自 EDRDG 的 [JMdict](https://www.edrdg.org/jmdict/j_jmdict.html)，按 [EDRDG 字典许可](https://www.edrdg.org/edrdg/licence.html)使用。 |
| `Scripts.txt` | 字符文字系统属性。 [Unicode 16.0.0 数据](https://www.unicode.org/Public/16.0.0/ucd/Scripts.txt) |
| `TokenKinds.def` | Clang 20.1.8 识别的 C 和 C++ 词法项。 [LLVM 源码](https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-20.1.8/clang/include/clang/Basic/TokenKinds.def) |
| `scanner.ts` | TypeScript 5.9.3 扫描器的关键字映射。 [TypeScript 源码](https://raw.githubusercontent.com/microsoft/TypeScript/v5.9.3/src/compiler/scanner.ts) |
| `rust-keywords.html` | Rust 语言参考的严格关键字。 [Rust Reference](https://doc.rust-lang.org/reference/keywords.html#strict-keywords) |

### 批量语义打标

在三表库上运行 `python3 analysis/batch_semantic_tags.py --cedict <CC-CEDICT.gz> --wordnet <wordnet.zip>`。脚本以事务追加新的标签与证据，重复运行同一份输入会跳过已有证据。新建的库先载入项目试标，再运行此脚本可重建批量标签。数据库由 DuckDB 1.5.0 写入，并采用 1.5.0 存储格式。

- 中文用 [CC-CEDICT](https://cc-cedict.org/editor/editor.php?handler=Download) 的汉字词头，按词典中简繁配对分配子标签。条目支持多种写法关系时仅补入上级「中文」。地市和区县、人名及政治词汇依据释义中的明确模式选取。CC-CEDICT 数据依据 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 使用。证据保留词头与源文件摘要。
- 英文用 [Princeton WordNet 3.0](https://wordnetcode.princeton.edu/3.0/) 的单词词形索引，为小写或首字母大写的全词记「英文」与「完整词」。本批读取 [NLTK 分发的 WordNet 压缩包](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip)，归档内含 Princeton 许可说明。
- 省级区划按[行政区划名录](https://www.locpg.gov.cn/2022-06/07/c_1211652713.htm)匹配全称。编程语言只覆盖代码中的关键字样例，JSON 仅匹配 [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html#section-3) 中的三个文字字面量。标点和花括号没有据此获得 JSON 标签。
- 匹配时允许去掉首尾 ASCII 空格，原 token 的字节、文本和 rank 照原样保存。统计反映该批证据覆盖，词片段等类别仍需语料或专门的规则。
- v7.0 在 WordNet 之外补入英文功能词、WordNet 不规则屈折、系统词典常见词和全大写缩写；词频门槛使用 Qwen `source_rank`。详见 [design/english-lexicon.md](../design/english-lexicon.md)。

中文语义批次完成后，运行 `python3 analysis/tag_chinese_length.py` 即可按汉字个数加标签，并刷新覆盖率。脚本只给已有中文证据的普通 token 打标，计数依据与基础「汉字」类别一致。

运行 `python3 analysis/tag_language_lengths.py --wordnet <wordnet.zip>` 可添加韩文和日文字数、英文单词数标签。韩文和日文按 [Unicode 正规化](https://www.unicode.org/reports/tr15/)的 NFC 形式计数。英文支持按空白或驼峰大小写拆分，例如 `getValue → get + Value`，每个词都用同一份 WordNet 词表验证。数据库同时保留原始文本和打标依据。

```sql
SELECT t.source_rank, t.token_text
FROM tokens AS t
JOIN token_tags AS tags USING (token_id)
WHERE tags.tag_id IN ('formation.compound.noun', 'entity.organization.university')
GROUP BY t.source_rank, t.token_text
HAVING count(DISTINCT tags.tag_id) = 2
ORDER BY t.source_rank;
```

## 基础分类

上游 **248,320 个 ID 全部有基础类别**。每个普通 token 只计入一个类别，命名特殊项和保留槽按 ID 计数。

| 基础类别 | 数量 |
| --- | ---: |
| 混合文本 | 132,175 |
| 其他字母 | 58,730 |
| 汉字 | 53,426 |
| 标点 | 1,802 |
| 字节片段（无法单独解码为 UTF-8） | 944 |
| 空白 | 440 |
| 组合标记 | 247 |
| 符号 | 217 |
| 其他字符 | 32 |
| 数字类字符 | 31 |
| **普通 token 小计** | **248,044** |
| 已命名特殊 token | 33 |
| 保留槽 | 243 |
| **总计** | **248,320** |

混合文本中，最常见的是其他字母与空白的组合（103,433 项），其次是其他字母与标点（17,722 项）。基础类别保留前导空白，后续词典匹配是否允许去掉边界空白，应作为单独的规则记录。

汉字类按 CJK 统一及兼容表意文字的 Unicode 名称和 `〇` 判定。此前 DuckDB 摸底用的是 `Script=Han` 正则，两次统计采用的字符范围不同。256 项单字节 token 分布在多个基础类别中。

## 语义标签

首轮 [精确匹配试验](qwen4-token-profile.sql)覆盖 **3 个普通 token、11 条样例标签**。下表是首轮结果，随后扩展的教育词汇见补盘。

| 维度 | 已有样例 | 批量判定所需证据 |
| --- | --- | --- |
| 人类语言 | 中文 3 项，其中 2 项有简体子标签 | 语种词典、简繁规则、上下文 |
| 编程语言 | 待盘点 | 语法词表、带语种标识的代码语料 |
| 数据格式 | 待盘点 | 格式词表或可识别的结构上下文 |
| 实体 | 省级行政区划 1 项，大学名 2 项。人名待盘点 | 行政区划及高校名录、人名词典或上下文 |
| 领域 | 待盘点 | 带领域标注的词表或语料 |
| 词汇属性 | 专有名词 3 项 | 可核查的实体名录或词典 |
| 词形 | 待盘点 | 词典、词法边界或相邻 token 的上下文 |
| 词汇构成 | `清华大学` 同时命中复合词、复合名词 | 复合词判定标准和对应词典 |

试验命中的三个 token 为 `北京`（98116）、`清华大学`（112616）和 `北京大学`（114006）。各维度的命中数可以重叠，例如同一个大学名也计入专有名词。

### 教育机构名称与同结构复合名词补盘

用[教育部全国高等学校名单](https://www.moe.gov.cn/jyb_xxgk/s5743/s5744/A03/202606/t20260618_1441074.html)中的 2,952 所普通高校与 244 所成人高校的正式名称精确匹配原始 token。另查看以「大学／大學、学院／學院、学校／學校」结尾、有前缀且整个 token 为汉字的词条。名称证据、原始 rank、匹配标签和复核状态见 [教育词汇补盘数据](education-compound-tags.json)。

| 结论 | Token 数 | 示例 |
| --- | ---: | --- |
| 教育部名录精确命中的大学全称 | 17 | 清华大学、北京大学、复旦大学、上海交通大学 |
| 另有来源支持的大学或科研机构名 | 2 | 哈佛大学、中国科学院 |
| 可独立作称谓的普通复合名词 | 51 | 职业学校、管理学院、専門学校 |
| 句法串 | 15 | 上大学、在学校、我们学校 |
| 待复核的疑似片段或简称 | 3 | 科大学、航空航天大学、工程大学 |
| **合计** | **88** | **70 项同时标为复合词、复合名词** |

学校名称中共有 18 个 token 带「大学名」。其中 17 个来自教育部名录，「哈佛大学」另据[北京大学的访问记录](https://news.pku.edu.cn/xwzh/2367cff58d514ccdb730edbc95c046ba.htm)。中国科学院的机构类别、日语的「専門学校」和「大学院」分别有[中国科学院机构简介](https://www.cas.cn/zz/yk/202511/t20251104_5087407.shtml)和[日本文部科学省](https://www.mext.go.jp/a_menu/shougai/senshuu/1280736.htm)的资料支持。

这次补盘的范围是教育机构名称及相关称谓。其他领域的复合名词、未收录的高校译名和别名、以及带标点等混合形式仍待独立盘点。
