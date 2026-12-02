-- A promoted page keeps its route and grants when it becomes a top-level entry.
ALTER TABLE access_resource DROP CONSTRAINT access_menu_shape;
ALTER TABLE access_resource ADD CONSTRAINT access_menu_shape CHECK (
  (kind='TOP_MENU' AND parent_id IS NULL AND ((page_key IS NULL AND path IS NULL) OR (page_key IS NOT NULL AND path IS NOT NULL))) OR
  (kind='SIDE_MENU' AND parent_id IS NOT NULL AND page_key IS NOT NULL AND path IS NOT NULL) OR
  kind='FUNCTION'
);
DROP INDEX access_live_page_idx;
DROP INDEX access_live_path_idx;
CREATE UNIQUE INDEX access_live_page_idx ON access_resource(page_key)
  WHERE kind IN ('TOP_MENU','SIDE_MENU') AND deleted_at IS NULL AND page_key<>'workspace';
CREATE UNIQUE INDEX access_live_path_idx ON access_resource(path)
  WHERE kind IN ('TOP_MENU','SIDE_MENU') AND deleted_at IS NULL;
