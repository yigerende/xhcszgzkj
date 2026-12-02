CREATE TABLE platform_search_configuration (
 id boolean PRIMARY KEY DEFAULT true CHECK(id),
 version integer NOT NULL DEFAULT 1,
 configuration jsonb NOT NULL DEFAULT '{"disabled":[],"aliases":{}}',
 updated_by varchar(64), updated_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO platform_search_configuration(id) VALUES(true);
