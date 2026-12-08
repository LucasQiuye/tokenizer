-- Indexes for tag lookup and evidence/source audits.

CREATE INDEX token_tags_tag_id_idx ON token_tags(tag_id);
CREATE INDEX tag_evidence_tag_id_idx ON tag_evidence(tag_id);
CREATE INDEX tag_evidence_source_id_idx ON tag_evidence(source_id);
CREATE INDEX token_compounds_part_token_id_idx ON token_compounds(part_token_id);
