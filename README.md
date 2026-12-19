# tokenizer

Qwen4 tokenizer 的固定词表语义标签库、可复现的 DuckDB 构建流程，以及从 Qwen4 词表派生的小型选择性 tokenizer。

本项目不修改 Qwen4 原始词表：token 只能来自 vendored Qwen4 tokenizer；标签和派生 tokenizer 都建立在这些既有 token 上。

## 内容

| 路径 | 说明 |
| --- | --- |
| `assets/qwen4-35b-a3b/` | Qwen4 tokenizer 原始文件，固定 revision `849378c8db0d4537b7c6731738147378729d8920` |
| `analysis/` | DuckDB 构建、迁移、校验、标签统计和选择性 tokenizer 生成脚本 |
| `design/` | 标签体系、选择性 tokenizer、Lean 4、标点、Trim 等设计文档 |
| `formalization/` | 分类不变量和 DuckDB schema 的 Lean 4 证明 |
| `web/` | SolidJS + TypeScript 的 token 标签与表达式筛选页面 |
| `configs/qwen4-selective.toml` | 选择性 tokenizer 的选择器和特殊 token 配置 |
| `analysis/out/qwen4-selective/` | 生成的选择性 tokenizer 产物 |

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
- `analysis/out/qwen4-selective/`
- `web/server/data/tokens.json.gz`

构建结束会运行：

- `analysis/check_schema.py`：标签库结构和不变量检查
- `analysis/check_tokenizer_gate.py`：对照 Qwen4 原始 tokenizer 的逐 token 门禁
- `analysis/check_selective_tokenizer.py`：选择性 tokenizer 单 ID 解码、特殊 token、Lean 4 exact token 和 roundtrip 检查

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

# Lean 4 的 #check 和 #check_assertions 按最长匹配保留为 exact token
ids = tok.encode("#check_assertions")
assert len(ids) == 1
```

选择性 tokenizer 保留：

- 6,459 个严格英文单词 canonical token
- 128 个 ASCII 单字符 token
- 5,425 个单字符汉字
- 4,269 个简体中文可用单字
- 166 个单字符日文假名
- 17 个日文常用标点
- 7 个无前导空格 Emoji
- 459 个 Lean 4 目录项
- 256 个字节回退 token 及其 BPE 合并依赖
- Qwen4 的 33 个命名特殊 token
- 282 个 exact-match Lean 4 token

最终规模为 **17,519** 个 ID：17,204 个普通 token、33 个命名特殊 token、282 个 Lean 4 exact token。完整规则见 [`design/selective-tokenizer.md`](design/selective-tokenizer.md)。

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

页面支持递归 `AND`/`OR`/`NOT` 表达式、按标签/文字系统/ASCII 类/文本/rank 筛选，以及求交、求并和取反分组。详见 [`web/README.md`](web/README.md)。

## 数据与证据

- token 事实来源、不可变性和发布门禁见 [`CHARTER.md`](CHARTER.md)。
- 标签维度和分类规则见 [`design/tagging-scheme.md`](design/tagging-scheme.md)。
- DuckDB 表结构、视图、迁移和校验见 [`design/tag-database.md`](design/tag-database.md)。
- 当前语义覆盖率和剩余缺口见 [`analysis/semantic-coverage.md`](analysis/semantic-coverage.md)。

外部词典和名录只用于已有 token 的证据，不新增 token。数据库由源码和固定输入生成，不提交构建产物。

## 校验

```bash
python3 analysis/check_schema.py
python3 analysis/check_tokenizer_gate.py
python3 analysis/check_selective_tokenizer.py
```

形式化证明：

```bash
cd formalization
lean TokenTags.lean
```

分类相关的 Lean 文件还包括 `WhitespaceAsciiClassification.lean`、`ProgrammingLanguageClassification.lean`、`OperatorClassification.lean`、`Lean4Classification.lean`、`TrimTokenClassification.lean` 等。
