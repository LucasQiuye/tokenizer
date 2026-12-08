-- Propagate non-derived semantic tags from a whitespace variant's canonical
-- token. The variant keeps its own derived tags (base, script, ascii, form
-- boundary tags); only lexical/contextual labels and their evidence move.

INSERT OR IGNORE INTO token_tags (token_id, tag_id)
SELECT v.variant_token_id, ct.tag_id
FROM token_variants AS v
JOIN token_tags AS ct ON ct.token_id = v.canonical_token_id
JOIN tags AS t ON t.tag_id = ct.tag_id
WHERE t.evidence_class <> 'derived';

INSERT OR IGNORE INTO tag_evidence
    (token_id, tag_id, source_id, source, locator, method, scope, details)
SELECT v.variant_token_id, ct.tag_id, e.source_id, e.source, e.locator,
       e.method, e.scope, e.details
FROM token_variants AS v
JOIN token_tags AS ct ON ct.token_id = v.canonical_token_id
JOIN tags AS t ON t.tag_id = ct.tag_id
JOIN tag_evidence AS e
  ON e.token_id = v.canonical_token_id AND e.tag_id = ct.tag_id
WHERE t.evidence_class <> 'derived';
