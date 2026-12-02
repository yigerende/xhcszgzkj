-- Existing categories remain roots. Releases and running workflows are untouched.
ALTER TABLE engine_category ADD COLUMN parent_id uuid;
ALTER TABLE engine_category ADD CONSTRAINT engine_category_parent_fk FOREIGN KEY(kind,parent_id) REFERENCES engine_category(kind,id);
ALTER TABLE engine_category ADD CONSTRAINT engine_category_not_self CHECK(parent_id IS DISTINCT FROM id);
CREATE INDEX engine_category_children ON engine_category(kind,parent_id,sort_order,name,id) WHERE deleted_at IS NULL;
