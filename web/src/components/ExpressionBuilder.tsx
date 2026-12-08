import { For, Show } from "solid-js";
import type { ConditionExpr, Expr, GroupExpr, TokenList } from "../shared/contract";

type Facet = { value: string; count: number };
type LabelMaps = TokenList["meta"]["labels"];
type Options = {
  bases: Facet[];
  scripts: Facet[];
  ascii: Facet[];
  tags: Facet[];
};

type Props = {
  group: GroupExpr;
  onChange: (next: GroupExpr) => void;
  depth: number;
  onRemove?: () => void;
  labels: LabelMaps;
  options: Options;
};

const CONDITION_TYPES: Array<{ value: ConditionExpr["type"]; label: string }> = [
  { value: "tag", label: "标签" },
  { value: "base", label: "基础类别" },
  { value: "script", label: "文字系统" },
  { value: "ascii", label: "ASCII 类别" },
  { value: "text", label: "文本" },
  { value: "rank", label: "排名" },
  { value: "semantic", label: "非派生标签" },
];

export function emptyGroup(): GroupExpr {
  return { type: "group", op: "and", not: false, children: [] };
}

export function strictEnglishWordGroup(): GroupExpr {
  return {
    type: "group",
    op: "and",
    not: false,
    children: [
      { type: "tag", value: "language.en.word" },
      { type: "tag", value: "language.en.length.1" },
      { type: "tag", value: "form.leading_space", not: true },
      { type: "tag", value: "form.trailing_space", not: true },
    ],
  };
}

export function semanticGroup(): GroupExpr {
  return { type: "group", op: "and", not: false, children: [{ type: "semantic" }] };
}

function defaultCondition(type: ConditionExpr["type"]): ConditionExpr {
  switch (type) {
    case "tag":
    case "base":
    case "script":
    case "ascii":
      return { type, value: "" };
    case "text":
      return { type: "text", op: "contains", value: "" };
    case "rank":
      return { type: "rank", op: "gte", value: 0 };
    case "semantic":
      return { type: "semantic" };
  }
}

function label(kind: "bases" | "scripts" | "ascii" | "tags", value: string, labels: LabelMaps) {
  return labels[kind][value] ?? value;
}

export function ExpressionBuilder(props: Props) {
  function update(patch: Partial<GroupExpr>) {
    props.onChange({ ...props.group, ...patch });
  }

  function updateChild(index: number, next: Expr) {
    const children = props.group.children.slice();
    children[index] = next;
    update({ children });
  }

  function removeChild(index: number) {
    update({ children: props.group.children.filter((_, i) => i !== index) });
  }

  function addCondition() {
    update({ children: [...props.group.children, { type: "tag", value: "" }] });
  }

  function addGroup() {
    update({ children: [...props.group.children, emptyGroup()] });
  }

  return (
    <div class={`expr-group expr-depth-${Math.min(props.depth, 3)}`}>
      <div class="expr-head">
        <div class="segmented">
          <button
            class={props.group.op === "and" ? "active" : ""}
            type="button"
            title="子条件全部满足（交集）"
            onClick={() => update({ op: "and" })}
          >
            AND
          </button>
          <button
            class={props.group.op === "or" ? "active" : ""}
            type="button"
            title="任一子条件满足（并集）"
            onClick={() => update({ op: "or" })}
          >
            OR
          </button>
        </div>

        <label class="expr-not">
          <input
            type="checkbox"
            checked={props.group.not ?? false}
            onChange={(event) => update({ not: event.currentTarget.checked })}
          />
          NOT
        </label>

        <div class="expr-actions">
          <button type="button" onClick={addCondition}>
            + 条件
          </button>
          <Show when={props.depth < 4}>
            <button type="button" onClick={addGroup}>
              + 分组
            </button>
          </Show>
          <Show when={props.onRemove}>
            <button
              class="expr-remove"
              type="button"
              title="删除分组"
              onClick={() => props.onRemove?.()}
            >
              ×
            </button>
          </Show>
        </div>
      </div>

      <div class="expr-children">
        <For each={props.group.children}>
          {(child, index) => (
            <Show
              when={child.type === "group"}
              fallback={
                <ConditionEditor
                  expr={child as ConditionExpr}
                  labels={props.labels}
                  options={props.options}
                  onChange={(next) => updateChild(index(), next)}
                  onRemove={() => removeChild(index())}
                />
              }
            >
              <ExpressionBuilder
                group={child as GroupExpr}
                labels={props.labels}
                options={props.options}
                depth={props.depth + 1}
                onChange={(next) => updateChild(index(), next)}
                onRemove={() => removeChild(index())}
              />
            </Show>
          )}
        </For>
        <Show when={props.group.children.length === 0}>
          <p class="expr-empty">空分组：AND 为真，OR 为假。点“+ 条件”开始。</p>
        </Show>
      </div>
    </div>
  );
}

type ConditionProps = {
  expr: ConditionExpr;
  labels: LabelMaps;
  options: Options;
  onChange: (next: ConditionExpr) => void;
  onRemove: () => void;
};

function ConditionEditor(props: ConditionProps) {
  function update(patch: Partial<ConditionExpr>) {
    props.onChange({ ...props.expr, ...patch } as ConditionExpr);
  }

  function changeType(type: ConditionExpr["type"]) {
    props.onChange({ ...defaultCondition(type), not: props.expr.not } as ConditionExpr);
  }

  return (
    <div class="expr-condition">
      <label class="expr-not">
        <input
          type="checkbox"
          checked={props.expr.not ?? false}
          onChange={(event) => update({ not: event.currentTarget.checked })}
        />
        NOT
      </label>

      <select
        class="expr-field"
        value={props.expr.type}
        onChange={(event) => changeType(event.currentTarget.value as ConditionExpr["type"])}
      >
        <For each={CONDITION_TYPES}>
          {(option) => <option value={option.value}>{option.label}</option>}
        </For>
      </select>

      <ValueEditor
        expr={props.expr}
        labels={props.labels}
        options={props.options}
        onChange={update}
      />

      <button class="expr-remove" type="button" title="删除条件" onClick={props.onRemove}>
        ×
      </button>
    </div>
  );
}

type ValueProps = {
  expr: ConditionExpr;
  labels: LabelMaps;
  options: Options;
  onChange: (patch: Partial<ConditionExpr>) => void;
};

function FacetSelect(props: {
  value: string;
  kind: "bases" | "scripts" | "ascii" | "tags";
  facets: Facet[];
  labels: LabelMaps;
  onChange: (value: string) => void;
}) {
  return (
    <select
      class="expr-value"
      value={props.value}
      onChange={(e) => props.onChange(e.currentTarget.value)}
    >
      <option value="" selected={!props.value}>
        请选择
      </option>
      <For each={props.facets}>
        {(facet) => (
          <option value={facet.value} title={facet.value} selected={facet.value === props.value}>
            {label(props.kind, facet.value, props.labels)} · {facet.count}
          </option>
        )}
      </For>
    </select>
  );
}

function ValueEditor(props: ValueProps) {
  switch (props.expr.type) {
    case "tag":
      return (
        <FacetSelect
          value={props.expr.value}
          kind="tags"
          facets={props.options.tags}
          labels={props.labels}
          onChange={(value) => props.onChange({ value })}
        />
      );
    case "base":
      return (
        <FacetSelect
          value={props.expr.value}
          kind="bases"
          facets={props.options.bases}
          labels={props.labels}
          onChange={(value) => props.onChange({ value })}
        />
      );
    case "script":
      return (
        <FacetSelect
          value={props.expr.value}
          kind="scripts"
          facets={props.options.scripts}
          labels={props.labels}
          onChange={(value) => props.onChange({ value })}
        />
      );
    case "ascii":
      return (
        <FacetSelect
          value={props.expr.value}
          kind="ascii"
          facets={props.options.ascii}
          labels={props.labels}
          onChange={(value) => props.onChange({ value })}
        />
      );
    case "text":
      return (
        <>
          <select
            class="expr-op"
            value={props.expr.op}
            onChange={(e) =>
              props.onChange({ op: e.currentTarget.value as "contains" | "startsWith" | "equals" })
            }
          >
            <option value="contains">包含</option>
            <option value="startsWith">开头是</option>
            <option value="equals">等于</option>
          </select>
          <input
            class="expr-text"
            type="text"
            value={props.expr.value}
            placeholder="文本"
            onInput={(e) => props.onChange({ value: e.currentTarget.value })}
          />
        </>
      );
    case "rank":
      return (
        <>
          <select
            class="expr-op"
            value={props.expr.op}
            onChange={(e) =>
              props.onChange({ op: e.currentTarget.value as "eq" | "lt" | "lte" | "gt" | "gte" })
            }
          >
            <option value="eq">等于</option>
            <option value="lt">小于</option>
            <option value="lte">小于等于</option>
            <option value="gt">大于</option>
            <option value="gte">大于等于</option>
          </select>
          <input
            class="expr-number"
            type="number"
            min="0"
            value={props.expr.value}
            onInput={(e) => props.onChange({ value: Number(e.currentTarget.value) || 0 })}
          />
        </>
      );
    case "semantic":
      return <span class="expr-static">有非派生标签</span>;
  }
}
