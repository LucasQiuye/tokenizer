-- Queue ambiguous WordNet entity tags for review.
-- Multi-subtype names and common-word place/person instances are not removed;
-- they are marked for manual resolution.

INSERT INTO token_reviews (token_id, scope, status, reason)
WITH multi_entity AS (
    SELECT token_id
    FROM token_tags
    WHERE tag_id IN (
        'entity.person', 'entity.place', 'entity.organization',
        'entity.organization.university',
        'entity.place.admin.province_level',
        'entity.place.admin.city_level',
        'entity.place.admin.county_level'
    )
    GROUP BY token_id
    HAVING count(DISTINCT tag_id) > 1
), common_ambiguous AS (
    SELECT token_id
    FROM tokens
    WHERE trim(token_text) IN (
        'West', 'North', 'South', 'East', 'Mobile', 'Reading', 'Bath',
        'Male', 'Split', 'Service', 'Page', 'Key', 'Post', 'More',
        'Down', 'Tree', 'Day', 'Land'
    )
)
SELECT token_id, 'entity', 'needs_review', 'ambiguous_entity_name'
FROM multi_entity
UNION
SELECT token_id, 'entity', 'needs_review', 'ambiguous_entity_name'
FROM common_ambiguous
ON CONFLICT DO NOTHING;
