-- Nested menu groups have no route. Existing routed entries and grants remain.
ALTER TABLE access_resource DROP CONSTRAINT access_menu_shape;
ALTER TABLE access_resource ADD CONSTRAINT access_menu_shape CHECK (
  (kind='TOP_MENU' AND parent_id IS NULL AND
    ((page_key IS NULL AND path IS NULL) OR (page_key IS NOT NULL AND path IS NOT NULL))) OR
  (kind='SIDE_MENU' AND parent_id IS NOT NULL AND
    ((page_key IS NULL AND path IS NULL) OR (page_key IS NOT NULL AND path IS NOT NULL))) OR
  kind='FUNCTION'
);
