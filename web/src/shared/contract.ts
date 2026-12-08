import { oc } from "@orpc/contract";
import { z } from "zod";

export const tokenSchema = z.object({
  rank: z.number().int().nullable(),
  id: z.number().int(),
  text: z.string(),
  display: z.string(),
  base: z.string(),
  scripts: z.array(z.string()),
  ascii: z.array(z.string()),
  tags: z.array(z.string()),
});

export const facetSchema = z.object({
  value: z.string(),
  count: z.number().int(),
});

const notSchema = z.boolean().optional();

export type GroupExpr = {
  type: "group";
  op: "and" | "or";
  not?: boolean;
  children: Expr[];
};

export type TagExpr = { type: "tag"; value: string; not?: boolean };
export type BaseExpr = { type: "base"; value: string; not?: boolean };
export type ScriptExpr = { type: "script"; value: string; not?: boolean };
export type AsciiExpr = { type: "ascii"; value: string; not?: boolean };
export type TextExpr = {
  type: "text";
  op: "contains" | "startsWith" | "equals";
  value: string;
  not?: boolean;
};
export type RankExpr = {
  type: "rank";
  op: "eq" | "lt" | "lte" | "gt" | "gte";
  value: number;
  not?: boolean;
};
export type SemanticExpr = { type: "semantic"; not?: boolean };

export type ConditionExpr =
  | TagExpr
  | BaseExpr
  | ScriptExpr
  | AsciiExpr
  | TextExpr
  | RankExpr
  | SemanticExpr;

export type Expr = GroupExpr | ConditionExpr;

export const exprSchema: z.ZodType<Expr> = z.lazy(() =>
  z.union([
    z.object({
      type: z.literal("group"),
      op: z.enum(["and", "or"]),
      not: notSchema,
      children: z.array(exprSchema).max(64),
    }),
    z.object({ type: z.literal("tag"), value: z.string(), not: notSchema }),
    z.object({ type: z.literal("base"), value: z.string(), not: notSchema }),
    z.object({ type: z.literal("script"), value: z.string(), not: notSchema }),
    z.object({ type: z.literal("ascii"), value: z.string(), not: notSchema }),
    z.object({
      type: z.literal("text"),
      op: z.enum(["contains", "startsWith", "equals"]),
      value: z.string(),
      not: notSchema,
    }),
    z.object({
      type: z.literal("rank"),
      op: z.enum(["eq", "lt", "lte", "gt", "gte"]),
      value: z.number(),
      not: notSchema,
    }),
    z.object({ type: z.literal("semantic"), not: notSchema }),
  ]),
);

export const tokenFilterSchema = z.object({
  search: z.string().optional(),
  expr: exprSchema.optional(),
  limit: z.number().int().min(1).max(200).optional(),
  offset: z.number().int().min(0).optional(),
  sort: z.enum(["rank", "rank-desc", "text", "tags"]).optional(),
});

export const tokenListSchema = z.object({
  items: z.array(tokenSchema),
  filtered: z.number().int(),
  total: z.number().int(),
  limit: z.number().int(),
  offset: z.number().int(),
  facets: z.object({
    bases: z.array(facetSchema),
    scripts: z.array(facetSchema),
    ascii: z.array(facetSchema),
    tags: z.array(facetSchema),
  }),
  meta: z.object({
    scope: z.string(),
    source: z.string(),
    generatedAt: z.string(),
    semanticTokens: z.number().int(),
    labels: z.object({
      bases: z.record(z.string(), z.string()),
      scripts: z.record(z.string(), z.string()),
      ascii: z.record(z.string(), z.string()),
      tags: z.record(z.string(), z.string()),
    }),
  }),
});

export const contract = {
  tokens: {
    list: oc.input(tokenFilterSchema).output(tokenListSchema),
  },
};

export type TokenFilter = z.infer<typeof tokenFilterSchema>;
export type TokenList = z.infer<typeof tokenListSchema>;
export type TokenRow = z.infer<typeof tokenSchema>;
