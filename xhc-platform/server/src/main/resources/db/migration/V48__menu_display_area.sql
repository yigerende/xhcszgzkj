-- Placement changes presentation only; the original menu grants remain mandatory.
ALTER TABLE access_resource ADD COLUMN display_area varchar(20) NOT NULL DEFAULT 'NAVIGATION'
 CHECK (display_area IN ('NAVIGATION','HEADER','HIDDEN'));
