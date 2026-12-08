# 常用编程语言与语法关键字标签

**状态** v6.3 已登记并赋标  
**迁移** [11-programming-languages.sql](../analysis/migrate-v2/11-programming-languages.sql) · [12-programming-name-tokens.sql](../analysis/migrate-v2/12-programming-name-tokens.sql) · [13-programming-keywords.sql](../analysis/migrate-v2/13-programming-keywords.sql) · [15-shared-keywords.sql](../analysis/migrate-v2/15-shared-keywords.sql)  
**形式化证明** [formalization/ProgrammingLanguageClassification.lean](../formalization/ProgrammingLanguageClassification.lean)

## 范围

目录覆盖常用软件语言、脚本语言、GPU/着色器语言、硬件描述语言，以及常用的标记、数据、查询和构建语言。当前登记 138 个 `programming.*` 标签：137 个语言标签（原有 4 个 + 新增 133 个）和 1 个通用语法关键字标签，`catalog_version = 7`。

不包括所有方言、框架和构建工具；例如 Gradle、Maven、MSBuild 是构建系统或其 XML 配置，不作为独立语言登记。`Bash`、`Zsh`、`Fish` 作为具体 shell 单独登记，同时保留通用 `Shell`。

## 分类

| 类别 | 标签数 | 说明 |
| --- | ---: | --- |
| 软件语言 | 72 | 通用、系统、脚本、函数式、逻辑、合约与验证语言 |
| GPU / 着色器 | 10 | CUDA、OpenCL、SYCL、OpenACC 与着色器语言 |
| 硬件描述 | 16 | Verilog/VHDL/SystemC、HLS DSL、断言/约束格式 |
| 标记 / 样式 | 14 | HTML/XML/SVG、XSLT/XPath、Markdown/LaTeX、CSS 预处理器 |
| 数据 / IDL | 11 | JSON/YAML/TOML、Protobuf/Thrift/ASN.1、配置语言 |
| 查询 | 7 | SQL 及方言、GraphQL、Cypher、SPARQL、PromQL |
| 构建 / 配置 | 7 | Make/CMake/Meson/Ninja、Starlark、Dockerfile、Just |
| 语法关键字 | 1 | 通用 `programming.keyword` |
| 合计 | 138 | 137 个语言 + 1 个关键字标签 |

## 证据与赋标

- 所有可赋值的 `programming.*` 标签为 `assignable = true`、`evidence_class = lexical`、`scope = universal`，父标签为 `programming`。
- 这些标签描述 **tokenizer 词表 token**，不是语料中的出现位置。token 规范化后等于语言名称/别名或语法关键字，就可赋标；不需要代码语料。
- 名称匹配忽略大小写和首尾空白：`Python`、`python`、`PYTHON`、`py` 指向 `programming.python`；`Shell`、`shell`、`sh` 指向 `programming.shell`。
- 关键字匹配保留大小写：`SELECT` 是 SQL 关键字，`select` 同时是 Go/Shell/SQL 关键字；`def` 是 Python，`fn` 是 Rust，`func` 是 Go。
- 当前 **1017 个 token** 带 2210 条 `programming.*` 关联；82 个标签有命中，56 个语言标签暂无 token。名称部分 77 个标签、342 个 token；关键字部分 678 个 token，其中 1190 条语言关键字关联，18 个共享控制关键字只有通用标签。
- 典型结果：`programming.python` 66、`programming.sql` 248、`programming.cpp` 122、`programming.systemverilog` 120、`programming.vhdl` 101。
- 多义词是预期行为：`python` 也指蛇，`shell` 也指壳，`go` 也是动词，`if` 也是英文连词；一个 token 可同时有 `language.en`、`programming.keyword` 和具体语言标签。
- 共享控制流关键字只打 `programming.keyword`：`if`、`else`、`for`、`while`、`return`、`break`、`continue`、`switch`、`case`、`default`、`try`、`catch`、`finally`、`throw`。语言特定标签留给 `def`、`fn`、`func`、`SELECT`、`module`、`entity` 等特征关键字，避免 `if` 只标 VHDL 这类不一致。
- 20 个单字母语言名 token 已加入 `programming` 复核队列，状态 `needs_review`。

## 语法关键字

`programming.keyword` 当前命中 678 个 token。关键字目录登记 333 个词，279 个在词表中命中；一个 token 可同时带通用关键字标签和多个语言标签。例如：

| token | 标签 |
| --- | --- |
| `if` | `language.en`、`programming.keyword`（共享控制关键字不标具体语言） |
| `def` | `programming.keyword`、`programming.python` |
| `fn` | `programming.keyword`、`programming.rust` |
| `func` | `programming.keyword`、`programming.go` |
| `SELECT` | `programming.keyword`、`programming.sql` |
| `class` | `programming.keyword` 及 C++/Java/Python/JS/TS 等语言标签 |

## 目录

### 语法关键字（1）

| 标签 | 名称 |
| --- | --- |
| `programming.keyword` | 语法关键字 |

### 软件语言（72）

| 标签 | 名称 |
| --- | --- |
| `programming.c` | C |
| `programming.cpp` | C++ |
| `programming.rust` | Rust |
| `programming.go` | Go |
| `programming.zig` | Zig |
| `programming.d` | D |
| `programming.ada` | Ada |
| `programming.pascal` | Pascal |
| `programming.fortran` | Fortran |
| `programming.cobol` | COBOL |
| `programming.objective_c` | Objective-C |
| `programming.swift` | Swift |
| `programming.csharp` | C# |
| `programming.java` | Java |
| `programming.kotlin` | Kotlin |
| `programming.scala` | Scala |
| `programming.groovy` | Groovy |
| `programming.dart` | Dart |
| `programming.python` | Python |
| `programming.ruby` | Ruby |
| `programming.perl` | Perl |
| `programming.php` | PHP |
| `programming.javascript` | JavaScript |
| `programming.typescript` | TypeScript |
| `programming.tsx` | TSX |
| `programming.jsx` | JSX |
| `programming.lua` | Lua |
| `programming.r` | R |
| `programming.julia` | Julia |
| `programming.matlab` | MATLAB |
| `programming.haskell` | Haskell |
| `programming.ocaml` | OCaml |
| `programming.fsharp` | F# |
| `programming.elm` | Elm |
| `programming.clojure` | Clojure |
| `programming.scheme` | Scheme |
| `programming.erlang` | Erlang |
| `programming.elixir` | Elixir |
| `programming.prolog` | Prolog |
| `programming.tcl` | Tcl |
| `programming.awk` | Awk |
| `programming.sed` | Sed |
| `programming.shell` | Shell |
| `programming.bash` | Bash |
| `programming.zsh` | Zsh |
| `programming.fish` | Fish |
| `programming.powershell` | PowerShell |
| `programming.batch` | Batch |
| `programming.assembly` | Assembly |
| `programming.webassembly` | WebAssembly |
| `programming.v` | V |
| `programming.nim` | Nim |
| `programming.crystal` | Crystal |
| `programming.vala` | Vala |
| `programming.haxe` | Haxe |
| `programming.coffeescript` | CoffeeScript |
| `programming.purescript` | PureScript |
| `programming.idris` | Idris |
| `programming.agda` | Agda |
| `programming.coq` | Coq |
| `programming.lean` | Lean |
| `programming.isabelle` | Isabelle |
| `programming.tlaplus` | TLA+ |
| `programming.dafny` | Dafny |
| `programming.mercury` | Mercury |
| `programming.solidity` | Solidity |
| `programming.vyper` | Vyper |
| `programming.move` | Move |
| `programming.cairo` | Cairo |
| `programming.michelson` | Michelson |
| `programming.plutus` | Plutus |
| `programming.aiken` | Aiken |

### GPU / 着色器（10）

| 标签 | 名称 |
| --- | --- |
| `programming.cuda` | CUDA |
| `programming.opencl` | OpenCL |
| `programming.sycl` | SYCL |
| `programming.openacc` | OpenACC |
| `programming.glsl` | GLSL |
| `programming.hlsl` | HLSL |
| `programming.wgsl` | WGSL |
| `programming.spirv` | SPIR-V |
| `programming.metal` | Metal Shading Language |
| `programming.osl` | Open Shading Language |

### 硬件描述（16）

| 标签 | 名称 |
| --- | --- |
| `programming.verilog` | Verilog |
| `programming.systemverilog` | SystemVerilog |
| `programming.vhdl` | VHDL |
| `programming.systemc` | SystemC |
| `programming.chisel` | Chisel |
| `programming.bluespec` | Bluespec |
| `programming.myhdl` | MyHDL |
| `programming.amaranth` | Amaranth |
| `programming.spinalhdl` | SpinalHDL |
| `programming.verilog_ams` | Verilog-AMS |
| `programming.vhdl_ams` | VHDL-AMS |
| `programming.pss` | PSS |
| `programming.e` | e |
| `programming.systemrdl` | SystemRDL |
| `programming.sdc` | SDC |
| `programming.upf` | UPF |

### 标记 / 样式（14）

| 标签 | 名称 |
| --- | --- |
| `programming.html` | HTML |
| `programming.xml` | XML |
| `programming.xhtml` | XHTML |
| `programming.svg` | SVG |
| `programming.mathml` | MathML |
| `programming.xslt` | XSLT |
| `programming.xpath` | XPath |
| `programming.xquery` | XQuery |
| `programming.markdown` | Markdown |
| `programming.latex` | LaTeX |
| `programming.css` | CSS |
| `programming.scss` | SCSS |
| `programming.sass` | Sass |
| `programming.less` | Less |

### 数据 / IDL（11）

| 标签 | 名称 |
| --- | --- |
| `programming.json` | JSON |
| `programming.yaml` | YAML |
| `programming.toml` | TOML |
| `programming.protobuf` | Protocol Buffers |
| `programming.thrift` | Thrift |
| `programming.asn1` | ASN.1 |
| `programming.hcl` | HCL |
| `programming.nix` | Nix |
| `programming.dhall` | Dhall |
| `programming.jsonnet` | Jsonnet |
| `programming.cue` | CUE |

### 查询（7）

| 标签 | 名称 |
| --- | --- |
| `programming.sql` | SQL |
| `programming.plsql` | PL/SQL |
| `programming.tsql` | T-SQL |
| `programming.graphql` | GraphQL |
| `programming.cypher` | Cypher |
| `programming.sparql` | SPARQL |
| `programming.promql` | PromQL |

### 构建 / 配置（7）

| 标签 | 名称 |
| --- | --- |
| `programming.make` | Make |
| `programming.cmake` | CMake |
| `programming.meson` | Meson |
| `programming.ninja` | Ninja |
| `programming.starlark` | Starlark |
| `programming.dockerfile` | Dockerfile |
| `programming.just` | Just |

## 后续

1. 补充常见别名、缩写和大小写变体，保持语言名称 token 的召回。
2. 扩充各语言的完整关键字表，区分共享关键字和特征关键字。
3. 对单字母和多义词（`c`、`d`、`e`、`r`、`v`、`go`、`shell`、`python`、`if`）保留多标，由调用方按任务筛选。
