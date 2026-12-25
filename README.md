# tokenizer

Qwen4 tokenizer 的固定词表语义标签库、可复现的 DuckDB 构建流程，以及从 Qwen4 词表派生的小型选择性 tokenizer。

本项目不修改 Qwen4 原始词表：标签库 token 只能来自 vendored Qwen4 tokenizer；选择性 tokenizer 额外提供显式的 `extension` 层，用于物化源词表外的目录项（如 Lean 4 目录、英文小写补充词）。

## 内容

| 路径 | 说明 |
| --- | --- |
| `assets/qwen4-35b-a3b/` | Qwen4 tokenizer 原始文件，固定 revision `849378c8db0d4537b7c6731738147378729d8920` |
| `analysis/` | DuckDB 构建、迁移、校验、标签统计和选择性 tokenizer 生成脚本 |
| `design/` | 标签体系、选择性 tokenizer、Lean 4、标点、Trim 等设计文档 |
| `formalization/` | 分类不变量和 DuckDB schema 的 Lean 4 证明 |
| `web/` | SolidJS + TypeScript 的 token 标签与表达式筛选页面 |
| `configs/qwen4-selective.toml` | 选择性 tokenizer 的谓词选择器、目录和特殊 token 配置 |
| `analysis/out/qwen4-selective/` | 生成的选择性 tokenizer 产物（`vocab.jsonl` 为唯一事实源） |

DuckDB 数据库不进入 git。`analysis/token-tags*.duckdb` 和 `analysis/.cache/` 由构建脚本在本地生成。

## 快速开始

### 依赖

- Python 3.11+
- DuckDB CLI：`duckdb` 命令需在 `PATH` 中
- Node.js 20+（仅 Web 页面需要）

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r analysis/requirements.txt
```

### 生成数据库和 tokenizer

```bash
# 下载并校验固定的 CC-CEDICT、WordNet、JMdict、Unicode Scripts 等输入
# 然后生成 v1、执行全部迁移、校验并生成 tokenizer 与 Web 数据
DUCKDB=duckdb ./analysis/build_latest_db.sh
```

构建产物：

- `analysis/token-tags.duckdb`
- `analysis/out/qwen4-selective/`（`vocab.jsonl`、`manifest.json`、`lean4.jsonl`、`english_lowercase.jsonl`）
- `web/server/data/tokens.json.gz`
- `web/public/selective-vocab.json`（分词 Playground 词表快照）

构建结束会运行：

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

### 使用选择性 tokenizer

```python
from pathlib import Path

from analysis.selective_tokenizer_runtime import SelectiveTokenizer

tok = SelectiveTokenizer.load(Path("analysis/out/qwen4-selective"))

ids = tok.encode("hello 世界")
assert tok.decode(ids) == "hello 世界"

# Lean 4 复合目录项按 camel_words 拆成词/符号 piece
ids = tok.encode("#check_assertions")
assert [tok.decode([i]) for i in ids] == ["#", "check", "_", "assertions"]

# 未拆分的 Lean 4 目录项仍是 protected 精确 token
ids = tok.encode("theorem")
assert len(ids) == 1

# special token 仅在显式允许时识别；否则按普通字节编码
tok.encode("<|im_start|>", allowed_special="all")
```

这是一个**精确匹配词表 + 256 字节回退**的 tokenizer：编码按最少 token 数分段，解码直接拼接字节；没有 BPE merge ranks 或合并闭包。词表外的 OOV 文本由单字节 token 无损回退。Lean 4 目录的复合项按 `camel_words` 拆成词/符号 piece（snake_case、点号、前缀、camelCase），纯词、单字符与纯符号运算符保持整 token。

词表构成（共 **13,235** 个 ID）：

- `source` 层 12,392：6,480 个严格英文单词 canonical token、Lean 4 目录相关的源 token（175 个未拆分目录项 + 141 个拆分后复用的 piece，去重）、5,425 个单字符汉字、7 个无前导空格 Emoji、166 个单字符日文假名、111 个单字符标点（中文全角标点如 `，` `：` `；` `“”` `《》`、日文标点及其他文字系统的单字符标点）、12 个单字符空白（空格、换行、Tab、NBSP、全角空格等）、95 个可打印 ASCII 单字符（字母、数字、符号，去重后并集）
- `extension` 层 658：Lean 4 目录扩展 183（164 个未拆分精确项 + 19 个新增 piece token）+ 英文小写补充词表 475（无源小写配对的 `language.en.word` 大写 token 的小写形式；配对来源记录在 `english_lowercase_tokens.details` 的 `paired_token` / `paired_token_id`）
- `byte` 层 152：其余单字节回退 token（全部 256 字节均存在；可打印 ASCII 与 ASCII 空白控制单字节均已由选择器命中）
- `special` 层 33：Qwen4 命名特殊 token，位于词表末尾

Lean 4 目录共 459 项：339 项保持精确单 token（175 源 + 164 extension，全部 protected）；120 个复合项拆成 371 个 piece（166 个唯一 token：141 个源 token + 25 个 extension）。

完整规则与不变量见 [`design/selective-tokenizer.md`](design/selective-tokenizer.md)。

### 启动 Web 筛选页

```bash
cd web
npm install
npm run dev
# http://127.0.0.1:5173
```

生产构建：

```bash
cd web
npm run build
npm run preview
```

页面包含两个视图：**标签浏览器**支持递归 `AND`/`OR`/`NOT` 表达式、按标签/文字系统/ASCII 类/文本/rank 筛选，以及求交、求并和取反分组；**分词 Playground**可输入任意文本，实时查看选择性 tokenizer 的拆分结果、token ID、分层、source rank、选择器/来源与字节，并可切换是否识别 special token。详见 [`web/README.md`](web/README.md)。

## 数据与证据

- token 事实来源、不可变性和发布门禁见 [`CHARTER.md`](CHARTER.md)。
- 标签维度和分类规则见 [`design/tagging-scheme.md`](design/tagging-scheme.md)。
- DuckDB 表结构、视图、迁移和校验见 [`design/tag-database.md`](design/tag-database.md)。
- 当前语义覆盖率和剩余缺口见 [`analysis/semantic-coverage.md`](analysis/semantic-coverage.md)。

外部词典和名录只用于标签库中已有 token 的证据，不新增标签库 token。数据库由源码和固定输入生成，不提交构建产物。选择性 tokenizer 的目录扩展（Lean 4 目录、英文小写配对）是独立的派生层（`extension`），只存在于选择性词表产物中。

## 校验

```bash
python3 analysis/check_schema.py
python3 analysis/check_tokenizer_gate.py
python3 analysis/check_selective_tokenizer.py
python3 analysis/mnn-pocket-0.3b/analyze_tokenizer.py
python3 web/scripts/export-selective-vocab.py
```

形式化证明：

```bash
cd formalization
lean TokenTags.lean
```

分类相关的 Lean 文件还包括 `WhitespaceAsciiClassification.lean`、`ProgrammingLanguageClassification.lean`、`OperatorClassification.lean`、`Lean4Classification.lean`、`TrimTokenClassification.lean` 等。
