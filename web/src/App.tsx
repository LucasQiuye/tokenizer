import { For, Show, createEffect, createMemo, createSignal } from "solid-js";
import { client } from "./lib/orpc";
import {
  ExpressionBuilder,
  emptyGroup,
  semanticGroup,
  strictEnglishWordGroup,
} from "./components/ExpressionBuilder";
import Playground from "./components/Playground";
import type { ConditionExpr, GroupExpr, TokenList, TokenRow } from "./shared/contract";

type SortMode = "rank" | "rank-desc" | "text" | "tags";

const PAGE_SIZE = 50;
const SORTS: Array<{ value: SortMode; label: string }> = [
  { value: "rank", label: "排名 ↑" },
  { value: "rank-desc", label: "排名 ↓" },
  { value: "text", label: "词元 A–Z" },
  { value: "tags", label: "标签数量" },
];

export default function App() {
  const [search, setSearch] = createSignal("");
  const [expr, setExpr] = createSignal<GroupExpr>(emptyGroup());
  const [sort, setSort] = createSignal<SortMode>("rank");
  const [page, setPage] = createSignal(0);
  const [view, setView] = createSignal<"explorer" | "playground">("explorer");

  const [result, setResult] = createSignal<TokenList | null>(null);
  const [loading, setLoading] = createSignal(true);
  const [error, setError] = createSignal("");
  const emptyLabels: TokenList["meta"]["labels"] = { bases: {}, scripts: {}, ascii: {}, tags: {} };
  let requestId = 0;

  const query = createMemo(() => ({
    search: search().trim() || undefined,
    expr: expr(),
    limit: PAGE_SIZE,
    offset: page() * PAGE_SIZE,
    sort: sort(),
  }));

  createEffect(
    () => query(),
    (input) => {
      const id = ++requestId;
      setLoading(true);
      setError("");
      client.tokens
        .list(input)
        .then((next) => {
          if (id !== requestId) return;
          setResult(next);
        })
        .catch((cause: unknown) => {
          if (id !== requestId) return;
          setError(cause instanceof Error ? cause.message : String(cause));
        })
        .finally(() => {
          if (id === requestId) setLoading(false);
        });
    },
  );

  const totalPages = createMemo(() =>
    Math.max(1, Math.ceil((result()?.filtered ?? 0) / PAGE_SIZE)),
  );
  const items = createMemo(() => result()?.items ?? []);
  const baseFacets = createMemo(() => result()?.facets.bases ?? []);
  const scriptFacets = createMemo(() => result()?.facets.scripts ?? []);
  const asciiFacets = createMemo(() => result()?.facets.ascii ?? []);
  const tagFacets = createMemo(() => result()?.facets.tags ?? []);
  const maxBase = createMemo(() => Math.max(1, ...baseFacets().map((facet) => facet.count)));
  const labels = createMemo(() => result()?.meta.labels ?? emptyLabels);
  const options = createMemo(() => ({
    bases: baseFacets(),
    scripts: scriptFacets(),
    ascii: asciiFacets(),
    tags: tagFacets(),
  }));

  function label(kind: "bases" | "scripts" | "ascii" | "tags", value: string) {
    return labels()[kind][value] ?? value;
  }

  const isFiltered = createMemo(() => {
    const expression = expr();
    return (
      Boolean(search()) ||
      expression.children.length > 0 ||
      expression.not === true ||
      expression.op === "or" ||
      sort() !== "rank" ||
      page() !== 0
    );
  });

  function resetFilters() {
    setSearch("");
    setExpr(emptyGroup());
    setSort("rank");
    setPage(0);
  }

  function updateExpression(next: GroupExpr) {
    setExpr(next);
    setPage(0);
  }

  function appendCondition(condition: ConditionExpr) {
    setExpr((previous) => ({ ...previous, children: [...previous.children, condition] }));
    setPage(0);
  }

  return (
    <main class="shell">
      <header class="hero">
        <div class="eyebrow">QWEN4 分词器 · 标签浏览器 / 分词 Playground</div>
        <div class="hero-row">
          <div>
            <h1>{view() === "explorer" ? "Qwen4 词元标签浏览器" : "选择性分词 Playground"}</h1>
            <p class="lede">
              {view() === "explorer"
                ? "按词元文本、基础类别、文字系统、ASCII 类别和语义标签筛选全部词表条目。"
                : "输入任意文本，查看精确词表 + 256 字节回退的实时拆分、token ID、层与命中来源。"}
            </p>
          </div>
          <Show
            when={view() === "explorer"}
            fallback={
              <div class="scope-card">
                <span class="scope-label">词表</span>
                <strong>qwen4-selective-v2 · 12,753 IDs</strong>
                <span class="scope-source">analysis/out/qwen4-selective/vocab.jsonl</span>
              </div>
            }
          >
            <div class="scope-card">
              <span class="scope-label">范围</span>
              <strong>{result()?.meta.scope ?? "全部词表 token"}</strong>
              <span class="scope-source">
                {result()?.meta.source ?? "analysis/token-tags.duckdb"}
              </span>
            </div>
          </Show>
        </div>
        <nav class="view-tabs" aria-label="视图">
          <button
            type="button"
            class={view() === "explorer" ? "active" : ""}
            onClick={() => setView("explorer")}
          >
            标签浏览器
          </button>
          <button
            type="button"
            class={view() === "playground" ? "active" : ""}
            onClick={() => setView("playground")}
          >
            分词 Playground
          </button>
        </nav>
      </header>

      <Show when={view() === "explorer"}>
        <section class="stats" aria-label="概览">
          <article class="stat">
            <span>匹配词元</span>
            <strong>{result()?.filtered.toLocaleString() ?? "—"}</strong>
            <small>共 {result()?.total.toLocaleString() ?? "3,000"} 个词元</small>
          </article>
          <article class="stat">
            <span>带语义标签</span>
            <strong>{result()?.meta.semanticTokens.toLocaleString() ?? "—"}</strong>
            <small>非派生标签</small>
          </article>
          <article class="stat">
            <span>基础类别</span>
            <strong>{baseFacets().length}</strong>
            <small>标点 · 字母 · 混合 · …</small>
          </article>
          <article class="stat">
            <span>标签数</span>
            <strong>{tagFacets().length}</strong>
            <small>去重标签</small>
          </article>
        </section>

        <div class="workspace">
          <aside class="panel filters">
            <div class="panel-head">
              <h2>筛选</h2>
              <button
                class="text-button"
                type="button"
                onClick={resetFilters}
                disabled={!isFiltered()}
              >
                重置
              </button>
            </div>

            <label class="field">
              <span>搜索</span>
              <input
                type="search"
                placeholder="词元、排名或标签…"
                value={search()}
                onInput={(event) => {
                  setSearch(event.currentTarget.value);
                  setPage(0);
                }}
              />
            </label>

            <div class="preset-row">
              <button
                type="button"
                onClick={() => {
                  setExpr(emptyGroup());
                  setPage(0);
                }}
              >
                全部
              </button>
              <button
                type="button"
                onClick={() => {
                  setExpr(strictEnglishWordGroup());
                  setPage(0);
                }}
              >
                严格英文单词
              </button>
              <button
                type="button"
                onClick={() => {
                  setExpr(semanticGroup());
                  setPage(0);
                }}
              >
                有非派生标签
              </button>
            </div>

            <p class="expr-help">
              AND = 交集，OR = 并集，NOT 取反；分组可嵌套。空 AND 为真，空 OR 为假。
            </p>

            <ExpressionBuilder
              group={expr()}
              onChange={updateExpression}
              depth={0}
              labels={labels()}
              options={options()}
            />

            <label class="field">
              <span>排序</span>
              <select
                value={sort()}
                onChange={(event) => {
                  setSort(event.currentTarget.value as SortMode);
                  setPage(0);
                }}
              >
                <For each={SORTS}>
                  {(option) => <option value={option.value}>{option.label}</option>}
                </For>
              </select>
            </label>
          </aside>

          <section class="panel results-panel">
            <div class="results-head">
              <div>
                <h2>词元列表</h2>
                <p class="muted">
                  第 {page() + 1} / {totalPages()} 页 · {result()?.filtered.toLocaleString() ?? "0"}{" "}
                  个匹配
                </p>
              </div>
              <div class="pager">
                <button
                  type="button"
                  onClick={() => setPage((value) => Math.max(0, value - 1))}
                  disabled={page() === 0 || loading()}
                >
                  ← 上一页
                </button>
                <button
                  type="button"
                  onClick={() => setPage((value) => Math.min(totalPages() - 1, value + 1))}
                  disabled={page() >= totalPages() - 1 || loading()}
                >
                  下一页 →
                </button>
              </div>
            </div>

            <Show when={error()}>
              <div class="notice error">
                <strong>请求失败</strong>
                <span>{error()}</span>
              </div>
            </Show>

            <div class={loading() ? "table-wrap loading" : "table-wrap"}>
              <table>
                <thead>
                  <tr>
                    <th class="num">排名</th>
                    <th>词元</th>
                    <th>基础类别</th>
                    <th>文字系统</th>
                    <th>ASCII</th>
                    <th>语义标签</th>
                  </tr>
                </thead>
                <tbody>
                  <For
                    each={items()}
                    fallback={
                      <tr>
                        <td colspan="6" class="empty">
                          没有匹配的词元。
                        </td>
                      </tr>
                    }
                  >
                    {(token: TokenRow) => (
                      <tr>
                        <td class="num mono">{token.rank ?? "—"}</td>
                        <td class="token-cell">
                          <code title={token.text}>{token.display || " "}</code>
                        </td>
                        <td>
                          <button
                            class="badge base"
                            type="button"
                            title={token.base}
                            onClick={() => appendCondition({ type: "base", value: token.base })}
                          >
                            {label("bases", token.base)}
                          </button>
                        </td>
                        <td>
                          <div class="badges">
                            <For each={token.scripts}>
                              {(value) => (
                                <button
                                  class="badge script"
                                  type="button"
                                  title={value}
                                  onClick={() => appendCondition({ type: "script", value })}
                                >
                                  {label("scripts", value)}
                                </button>
                              )}
                            </For>
                          </div>
                        </td>
                        <td>
                          <div class="badges">
                            <For each={token.ascii}>
                              {(value) => (
                                <button
                                  class="badge ascii"
                                  type="button"
                                  title={value}
                                  onClick={() => appendCondition({ type: "ascii", value })}
                                >
                                  {label("ascii", value)}
                                </button>
                              )}
                            </For>
                          </div>
                        </td>
                        <td>
                          <div class="badges semantic">
                            <For each={token.tags}>
                              {(value) => (
                                <button
                                  class="badge tag"
                                  type="button"
                                  title={value}
                                  onClick={() => appendCondition({ type: "tag", value })}
                                >
                                  {label("tags", value)}
                                </button>
                              )}
                            </For>
                            <Show when={token.tags.length === 0}>
                              <span class="muted">—</span>
                            </Show>
                          </div>
                        </td>
                      </tr>
                    )}
                  </For>
                </tbody>
              </table>
              <Show when={loading()}>
                <div class="loading-bar" aria-label="加载中" />
              </Show>
            </div>
          </section>

          <aside class="panel insights">
            <h2>基础类别分布</h2>
            <div class="bars">
              <For each={baseFacets()}>
                {(facet) => (
                  <button
                    class="bar-row"
                    type="button"
                    onClick={() => appendCondition({ type: "base", value: facet.value })}
                  >
                    <span class="bar-label">{label("bases", facet.value)}</span>
                    <span class="bar-track">
                      <span
                        class="bar-fill"
                        style={{ width: `${(facet.count / maxBase()) * 100}%` }}
                      />
                    </span>
                    <span class="bar-count">{facet.count}</span>
                  </button>
                )}
              </For>
            </div>

            <h2 class="tags-title">热门标签</h2>
            <div class="tag-cloud">
              <For each={tagFacets().slice(0, 24)}>
                {(facet) => (
                  <button
                    class="tag-pill"
                    type="button"
                    title={facet.value}
                    onClick={() => appendCondition({ type: "tag", value: facet.value })}
                  >
                    {label("tags", facet.value)}
                    <span>{facet.count}</span>
                  </button>
                )}
              </For>
            </div>

            <div class="legend">
              <p>
                <span class="dot base" /> 基础类别
              </p>
              <p>
                <span class="dot script" /> 文字系统
              </p>
              <p>
                <span class="dot ascii" /> ASCII 类别
              </p>
              <p>
                <span class="dot tag" /> 语义标签
              </p>
            </div>
          </aside>
        </div>
      </Show>

      <Show when={view() === "playground"}>
        <Playground />
      </Show>
    </main>
  );
}
