CREATE TABLE business_export_job (
 id uuid PRIMARY KEY, actor varchar(100) NOT NULL, request_id uuid NOT NULL,
 specification jsonb NOT NULL, status varchar(20) NOT NULL DEFAULT 'PENDING',
 processed integer NOT NULL DEFAULT 0,total integer NOT NULL DEFAULT 0,
 result bytea,error varchar(300),created_at timestamptz NOT NULL DEFAULT now(),finished_at timestamptz,
 UNIQUE(actor,request_id),CHECK(status IN ('PENDING','RUNNING','READY','FAILED','CANCELLED','EXPIRED'))
);
CREATE INDEX business_export_owner ON business_export_job(actor,created_at DESC);
