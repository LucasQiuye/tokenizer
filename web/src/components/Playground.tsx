import { For, Show, createMemo, createSignal, onSettled } from "solid-js";
import {
  loadSelectiveTokenizer,
  type SelectiveTokenizer,
  type Tier,
  type VocabRow,
} from "../lib/selectiveTokenizer";

const DEFAULT_TEXT = "你好，世界！Hello world — tokenization #check_assertions\n日本語 😀 ✅";

const PRESETS: Array<{ label: string; text: string }> = [
  { label: "中英混合", text: DEFAULT_TEXT },
  {
    label: "Lean 4",
    text: "#check_assertions linter.unusedVariables\ntheorem add_comm (a b : Nat) : a + b = b + a := by\n  exact Nat.add_comm a b",
  },
  {
    label: "Python",
    text: "def binary_search(items: list[int], target: int) -> int:\n    lo, hi = 0, len(items) - 1\n    return -1\n",
  },
  { label: "JSON", text: '{"name":"MNN-Pocket","vocab_size":65536,"on_device":true}' },
  {
    label: "Emoji 与日文",
    text: "🙂 😀 ✅ ✨ ⭐ 🚀 日本語のテキストを解析します。「テスト」〜…々",
  },
  { label: "特殊 token", text: "<|im_start|>user\nhello<|im_end|><|im_start|>assistant\n" },
];

const TEXT_LABEL = "token";
const TIER_LABELS: Record<Tier, string> = {
  source: "source",
  extension: "extension",
  byte: "byte",
  special: "special",
};

function displayToken(row: VocabRow): string {
  if (row.text === null) {
    return Array.from(
      row.bytes,
      (byte) => `\\x${byte.toString(16).toUpperCase().padStart(2, "0")}`,
    ).join("");
  }
  let out = "";
  for (const character of row.text) {
    if (character === " ") out += "␣";
    else if (character === "\n") out += "⏎";
    else if (character === "\t") out += "⇥";
    else if (character === "\r") out += "␍";
    else {
      const code = character.codePointAt(0) ?? 0;
      if (code < 0x20 || code === 0x7f) {
        out += `\\x${code.toString(16).toUpperCase().padStart(2, "0")}`;
      } else {
        out += character;
      }
    }
  }
  return out;
}

function rowTitle(row: VocabRow): string {
  const text = row.text === null ? `bytes ${row.hex}` : JSON.stringify(row.text);
  return `${text} · id ${row.id} · ${row.tier}${row.protected ? " · protected" : ""}`;
}

export default function Playground() {
  const [text, setText] = createSignal(DEFAULT_TEXT);
  const [specialMode, setSpecialMode] = createSignal(false);
  const [tokenizer, setTokenizer] = createSignal<SelectiveTokenizer | null>(null);
  const [loadError, setLoadError] = createSignal("");

  onSettled(() => {
    loadSelectiveTokenizer()
      .then((loaded) => setTokenizer(loaded))
      .catch((cause: unknown) => {
        setLoadError(cause instanceof Error ? cause.message : String(cause));
      });
  });

  const encoded = createMemo(() => {
    const current = tokenizer();
    if (!current) return { tokens: [], error: "" };
    try {
      const ids = current.encode(text(), { allowedSpecial: specialMode() });
      return {
        tokens: ids.map((id, index) => {
          const row = current.rows[id];
          return { index, row, display: displayToken(row) };
        }),
        error: "",
      };
    } catch (cause) {
      return {
        tokens: [],
        error: cause instanceof Error ? cause.message : String(cause),
      };
    }
  });

  const stats = createMemo(() => {
    const value = text();
    const bytes = new TextEncoder().encode(value).length;
    const tokens = encoded().tokens;
    return {
      chars: value.length,
      bytes,
      tokens: tokens.length,
      bytesPerToken: tokens.length ? bytes / tokens.length : 0,
      fallback: tokens.filter((item) => item.row.tier === "byte").length,
      protectedCount: tokens.filter((item) => item.row.protected).length,
    };
  });

  return (
    <section class="panel playground">
      <div class="panel-head">
        <div>
          <h2>输入文本</h2>
          <p class="muted pg-hint">
            使用生成的精确匹配词表（exact + 256 字节回退）实时拆分；空格显示为 ␣，换行 ⏎，Tab ⇥。
          </p>
        </div>
        <div class="pg-presets">
          <For each={PRESETS}>
            {(preset) => (
              <button type="button" onClick={() => setText(preset.text)}>
                {preset.label}
              </button>
            )}
          </For>
        </div>
      </div>

      <textarea
        class="pg-input"
        spellcheck={false}
        rows={5}
        value={text()}
        onInput={(event) => setText(event.currentTarget.value)}
        placeholder="在这里输入任意文本…"
      />

      <div class="pg-controls">
        <label class="switch pg-toggle">
          <input
            type="checkbox"
            checked={specialMode()}
            onChange={(event) => setSpecialMode(event.currentTarget.checked)}
          />
          <span>识别 special token</span>
        </label>
        <span class="muted pg-scope">
          {tokenizer()
            ? `${tokenizer()!.name} · ${tokenizer()!.total.toLocaleString()} 个 ID`
            : "加载词表…"}
        </span>
      </div>

      <Show when={loadError()}>
        <div class="notice error">
          <strong>词表加载失败</strong>
          <span>{loadError()}</span>
        </div>
      </Show>

      <Show when={!tokenizer() && !loadError()}>
        <div class="loading-bar" aria-label="加载词表" />
      </Show>

      <Show when={tokenizer()}>
        <div class="stats pg-stats">
          <article class="stat">
            <span>token 数</span>
            <strong>{stats().tokens.toLocaleString()}</strong>
            <small>
              {stats().chars.toLocaleString()} 字符 · {stats().bytes.toLocaleString()} 字节
            </small>
          </article>
          <article class="stat">
            <span>字节 / token</span>
            <strong>{stats().bytesPerToken ? stats().bytesPerToken.toFixed(2) : "—"}</strong>
            <small>越高越省 token</small>
          </article>
          <article class="stat">
            <span>字节回退</span>
            <strong>{stats().fallback.toLocaleString()}</strong>
            <small>未命中词表的单字节 token</small>
          </article>
          <article class="stat">
            <span>protected 命中</span>
            <strong>{stats().protectedCount.toLocaleString()}</strong>
            <small>Lean 4 目录精确 token</small>
          </article>
        </div>

        <h3 class="pg-title">拆分结果</h3>
        <Show when={encoded().error}>
          <div class="notice error">
            <strong>编码失败</strong>
            <span>{encoded().error}</span>
          </div>
        </Show>
        <Show when={!encoded().error && encoded().tokens.length === 0}>
          <div class="pg-empty muted">输入文本后在这里查看拆分结果。</div>
        </Show>
        <Show when={encoded().tokens.length > 0}>
          <div class="pg-tokens" aria-label="token 序列">
            <For each={encoded().tokens}>
              {(item) => (
                <span
                  class={`pg-token tier-${item.row.tier}${item.row.protected ? " is-protected" : ""}`}
                  title={rowTitle(item.row)}
                >
                  <span class="pg-token-text">{item.display}</span>
                  <span class="pg-token-id">{item.row.id}</span>
                </span>
              )}
            </For>
          </div>
        </Show>

        <div class="table-wrap pg-table-wrap">
          <table>
            <thead>
              <tr>
                <th class="num">#</th>
                <th>{TEXT_LABEL}</th>
                <th class="num">ID</th>
                <th>层</th>
                <th class="num">source rank</th>
                <th>选择器 / 来源</th>
                <th>bytes</th>
              </tr>
            </thead>
            <tbody>
              <For each={encoded().tokens}>
                {(item) => (
                  <tr>
                    <td class="num mono">{item.index}</td>
                    <td class="token-cell">
                      <code title={rowTitle(item.row)}>{item.display}</code>
                      <Show when={item.row.protected}>
                        <span class="badge protected-badge">protected</span>
                      </Show>
                    </td>
                    <td class="num mono">{item.row.id}</td>
                    <td>
                      <span class={`badge tier-badge tier-${item.row.tier}`}>
                        {TIER_LABELS[item.row.tier]}
                      </span>
                    </td>
                    <td class="num mono">{item.row.sourceRank ?? "—"}</td>
                    <td>
                      <div class="badges">
                        <For each={item.row.selectors}>
                          {(selector) => (
                            <span class="badge tag" title={selector}>
                              {selector}
                            </span>
                          )}
                        </For>
                        <Show when={item.row.selectors.length === 0}>
                          <span class="muted">
                            {item.row.origin ??
                              (item.row.tier === "byte"
                                ? "byte_fallback"
                                : item.row.tier === "special"
                                  ? "special"
                                  : "—")}
                          </span>
                        </Show>
                      </div>
                    </td>
                    <td class="mono pg-bytes">{item.row.hex}</td>
                  </tr>
                )}
              </For>
            </tbody>
          </table>
        </div>
      </Show>
    </section>
  );
}
