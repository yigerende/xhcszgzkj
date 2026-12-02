-- Portal management reuses the existing category tree, with a separate kind.
ALTER TABLE engine_category DROP CONSTRAINT engine_category_kind_check;
ALTER TABLE engine_category ADD CONSTRAINT engine_category_kind_check CHECK(kind IN ('models','flows','portals'));
ALTER TABLE portal_template ADD COLUMN category_id uuid,
 ADD COLUMN category_kind varchar(10) NOT NULL DEFAULT 'portals' CHECK(category_kind='portals'),
 ADD COLUMN preset_key varchar(40), ADD COLUMN auto_assign boolean NOT NULL DEFAULT true;
INSERT INTO engine_category(id,kind,name,description,updated_by)
 SELECT '00000000-0000-4000-8000-000000000003','portals','历史门户','分类功能上线前的门户，可调整归属','migration:V29'
 WHERE EXISTS(SELECT 1 FROM portal_template);
UPDATE portal_template SET category_id='00000000-0000-4000-8000-000000000003';
ALTER TABLE portal_template ALTER COLUMN category_id SET NOT NULL;
ALTER TABLE portal_template ADD CONSTRAINT portal_category_fk FOREIGN KEY(category_kind,category_id) REFERENCES engine_category(kind,id);
CREATE INDEX portal_template_category ON portal_template(category_id,updated_at DESC,id) WHERE deleted_at IS NULL;
-- Includes tombstones: reinitialization never resurrects an intentionally deleted preset.
CREATE UNIQUE INDEX portal_template_preset ON portal_template(preset_key) WHERE preset_key IS NOT NULL;
