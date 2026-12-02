ALTER TABLE integration_job ADD COLUMN dispatch_sequence bigserial;
CREATE INDEX integration_job_dispatch_order_idx ON integration_job(available_at,dispatch_sequence) WHERE status IN ('PENDING','RETRY');
